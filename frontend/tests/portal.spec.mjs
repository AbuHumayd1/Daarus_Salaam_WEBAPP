import {expect, test} from '@playwright/test';
import {noOverflow, useTheme, WIDTHS, THEMES} from './helpers.mjs';

/**
 * These tests drive the real frontend against a mocked API (http://api.test), so they validate the screens and the client
 * contract, NOT the Django backend. Backend behaviour is covered by the Django test suite on PostgreSQL.
 */
const API = 'http://api.test/api/v1';
const json = (route, body, status = 200) => route.fulfill({status, contentType: 'application/json', headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(body)});
const user = {id: 1, email: 'applicant@example.test', full_name: 'Test Applicant', phone: '', preferred_language: 'en', email_verified: true, roles: ['applicant'], dashboard: '/apply', permissions: ['applicant.apply'], created_at: '2026-01-01T00:00:00Z'};
const app = {reference: 'DS-TEST-0001', status: 'draft', programme: {slug: 'arabic', name: 'Arabic Programme'}, track: null, preferred_cohort: null, delivery_mode: 'live', teaching_arrangement: 'group', motivation: '', prior_learning: '', submitted_at: null, decided_at: null, decision_reason: '', created_at: '2026-01-02T00:00:00Z', assigned_cohort: null, open_information_request: null, history: []};
const invoice = {number: 'INV-TEST-1', kind: 'tuition', status: 'issued', currency: 'NGN', subtotal_minor: 500000, discount_minor: 0, total_minor: 500000, paid_minor: 0, refunded_minor: 0, outstanding_minor: 500000, due_date: null, created_at: '2026-01-03T00:00:00Z', application: 'DS-TEST-0001', lines: [{description: 'Test fee', amount_minor: 500000}], adjustments: [], payments: []};

async function mockApi(page, extra = {}) {
  const calls = [];
  await page.route(`${API}/**`, async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/v1', '');
    calls.push(`${request.method()} ${path}`);
    if (request.method() === 'OPTIONS') return route.fulfill({status: 204, headers: {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'}});
    if (extra[`${request.method()} ${path}`]) return extra[`${request.method()} ${path}`](route, request);
    if (path === '/auth/login/') return json(route, request.postDataJSON().password === 'correct horse battery' ? {token: 'tok', expires_at: '2027-01-01T00:00:00Z', user} : {detail: 'Invalid email or password.'}, request.postDataJSON().password === 'correct horse battery' ? 200 : 401);
    if (path === '/auth/me/') return json(route, user);
    if (path === '/auth/logout/') return route.fulfill({status: 204, headers: {'access-control-allow-origin': '*'}});
    if (path === '/admissions/applications/') return json(route, [app]);
    if (path === '/admissions/applications/DS-TEST-0001/') return json(route, app);
    if (path === '/finance/my/invoices/INV-TEST-1/') return json(route, invoice);
    if (path === '/public/programmes/') return json(route, []);
    return json(route, {detail: 'Not mocked'}, 404);
  });
  return calls;
}

test('private routes redirect anonymous visitors to sign in and keep the destination', async ({page}) => {
  await mockApi(page);
  await page.goto('/apply');
  await expect(page).toHaveURL(/\/login\?next=%2Fapply/);
  await expect(page.getByRole('heading', {name: 'Sign in'})).toBeVisible();
});

test('a wrong password shows a generic error and stays on the form', async ({page}) => {
  await mockApi(page);
  await page.goto('/login');
  await page.getByLabel('Email address').fill('applicant@example.test');
  await page.getByLabel('Password').fill('not the password');
  await page.getByRole('button', {name: 'Sign in'}).click();
  await expect(page.getByRole('alert')).toHaveText('Invalid email or password.');
  await expect(page).toHaveURL(/\/login/);
});

test('sign in lands on the role dashboard, lists applications and signs out', async ({page}) => {
  const calls = await mockApi(page);
  await page.goto('/login?next=//evil.example');   // protocol-relative next must be ignored
  await page.getByLabel('Email address').fill('applicant@example.test');
  await page.getByLabel('Password').fill('correct horse battery');
  await page.getByRole('button', {name: 'Sign in'}).click();
  await expect(page).toHaveURL(/\/apply$/);
  await expect(page.getByRole('heading', {name: 'Your applications'})).toBeVisible();
  await expect(page.getByText('Arabic Programme')).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  if (await page.getByRole('button', {name: 'Menu'}).isVisible()) await page.getByRole('button', {name: 'Menu'}).click();
  await page.getByRole('button', {name: 'Sign out'}).click();
  await expect(page).toHaveURL(/\/$/);
  expect(calls).toContain('POST /auth/logout/');
});

test('a draft application can be opened, and applicants cannot see staff screens', async ({page}) => {
  await mockApi(page);
  await page.addInitScript(() => sessionStorage.setItem('ds_session', 'tok'));
  await page.goto('/apply/DS-TEST-0001');
  await expect(page.getByRole('heading', {name: 'Arabic Programme'})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Submit application'})).toBeVisible();
  await page.goto('/portal/admissions');
  await expect(page.getByRole('heading', {name: 'Not available'})).toBeVisible();
});

test('new application explains that admissions is not open when no programme accepts applications', async ({page}) => {
  await mockApi(page);
  await page.addInitScript(() => sessionStorage.setItem('ds_session', 'tok'));
  await page.goto('/apply/new');
  await expect(page.getByText('Online applications are not open yet')).toBeVisible();
});

test('invoice page hands off to the provider and shows no card fields', async ({page}) => {
  await mockApi(page, {'POST /finance/my/invoices/INV-TEST-1/pay/': route => json(route, {reference: 'DSP-1', authorization_url: 'http://api.test/hosted-checkout'}, 201)});
  await page.route('http://api.test/hosted-checkout', route => route.fulfill({status: 200, contentType: 'text/html', body: '<h1>Hosted checkout</h1>'}));
  await page.addInitScript(() => sessionStorage.setItem('ds_session', 'tok'));
  await page.goto('/portal/invoices/INV-TEST-1');
  await expect(page.getByText('Test fee')).toBeVisible();
  expect(await page.locator('input').count()).toBe(0);
  await page.getByRole('button', {name: /^Pay/}).click();
  await expect(page.getByRole('heading', {name: 'Hosted checkout'})).toBeVisible();
});

test('payment return trusts only the server verification, not the URL', async ({page}) => {
  await mockApi(page, {'POST /finance/my/payments/DSP-1/verify/': route => json(route, {reference: 'DSP-1', status: 'abandoned', invoice: 'INV-TEST-1', amount_minor: 500000, currency: 'NGN', provider: 'paystack', method: '', paid_at: null, receipt_number: '', sponsor_name: '', created_at: ''})});
  await page.addInitScript(() => sessionStorage.setItem('ds_session', 'tok'));
  await page.goto('/portal/payments/return?reference=DSP-1&status=success');
  await expect(page.getByText(/currently “Abandoned”/)).toBeVisible();
  await expect(page.getByText('Payment received')).toHaveCount(0);
});

for (const theme of THEMES) for (const width of WIDTHS) {
  test(`sign-in and register fit at ${width}px (${theme})`, async ({page}) => {
    await useTheme(page, theme);
    await mockApi(page);
    await page.setViewportSize({width, height: 800});
    for (const path of ['/login', '/register', '/forgot-password']) {
      await page.goto(path);
      await expect(page.locator('h1')).toBeVisible();
      expect(await noOverflow(page)).toBe(true);
    }
  });
}
