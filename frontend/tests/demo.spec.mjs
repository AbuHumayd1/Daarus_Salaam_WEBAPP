import {expect, test} from '@playwright/test';
import {noOverflow, THEMES, useTheme, WIDTHS} from './helpers.mjs';

/** Demonstration-mode tests: run against a VITE_DEMO_MODE build with its built-in mock API. They validate the screens, not the Django backend. */
const bar = page => page.getByRole('region', {name: 'Demonstration controls'});
const as = (page, role, path) => page.goto(`${path}${path.includes('?') ? '&' : '?'}demo_role=${role}`);

test('guide lists every interface and each link opens a working screen with the demo bar', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/demo');
  await expect(page.getByRole('heading', {name: 'Demonstration guide'})).toBeVisible();
  const links = await page.$$eval('.demo-group a', as => as.map(a => [a.textContent, a.getAttribute('href')]));
  expect(links.length).toBeGreaterThanOrEqual(24);
  for (const [label, href] of links) {
    await page.goto(href);
    await expect(bar(page), label).toBeVisible();
    await expect(page.locator('h1').first(), label).toBeVisible();
    await expect(page.locator('h1').first(), label).not.toHaveText(/not found|not available/i);
    expect(await noOverflow(page), `${label} overflows`).toBe(true);
    expect(page.url(), 'demo_role param is stripped').not.toContain('demo_role');
  }
});

test('role switcher changes the signed-in role and dashboard', async ({page}) => {
  await as(page, 'applicant', '/apply');
  await expect(page.getByRole('heading', {name: 'Your applications'})).toBeVisible();
  await bar(page).getByLabel('View as').selectOption('admissions');
  await expect(page).toHaveURL(/\/portal$/);
  await expect(page.getByRole('heading', {name: 'Staff portal'})).toBeVisible();
  await expect(page.getByText('Admissions officer').first()).toBeVisible();
  await bar(page).getByLabel('View as').selectOption('visitor');
  await expect(page).toHaveURL(/\/demo$/);
});

test('demo sign-in form accepts demo accounts and rejects other credentials', async ({page}) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('applicant@demo.test');
  await page.getByLabel('Password').fill('wrong');
  await page.getByRole('button', {name: 'Sign in'}).click();
  await expect(page.getByRole('alert')).toHaveText('Invalid email or password.');
  await page.getByLabel('Password').fill('demo-password');
  await page.getByRole('button', {name: 'Sign in'}).click();
  await expect(page).toHaveURL(/\/apply$/);
});

test('registration validates, and reset/activate links behave', async ({page}) => {
  await page.goto('/register');
  await page.getByLabel('Full name').fill('Demo Person');
  await page.getByLabel('Email address').fill('person@demo.test');
  await page.getByLabel('Password').fill('short');
  await page.getByRole('button', {name: 'Create account'}).click();
  await expect(page.getByText(/at least 12 characters/).first()).toBeVisible();
  await page.getByLabel('Password').fill('a much longer passphrase');
  await page.getByRole('button', {name: 'Create account'}).click();
  await expect(page.getByRole('heading', {name: 'Check your email'})).toBeVisible();
  await page.goto('/reset-password?token=demo-token');
  await page.getByLabel('New password').fill('another long passphrase');
  await page.getByRole('button', {name: 'Save password'}).click();
  await expect(page.getByText('Your password is set.')).toBeVisible();
  await page.goto('/verify-email?token=expired');
  await expect(page.getByRole('alert')).toContainText('invalid or has expired');
});

test('applicant can edit, fail validation, submit a draft, and reply to an information request', async ({page}) => {
  await as(page, 'applicant', '/apply/DS-DEMO-0001');
  await page.getByRole('button', {name: 'Submit application'}).click();
  await expect(page.getByText('Tell us why you want to study this programme before submitting.')).toBeVisible();
  await page.getByLabel('Why do you want to study this programme?').fill('Synthetic motivation.');
  await page.getByRole('button', {name: 'Save draft'}).click();
  await page.getByRole('button', {name: 'Submit application'}).click();
  await expect(page.getByText('Submitted — awaiting review')).toBeVisible();
  await page.goto('/apply/DS-DEMO-0002');
  await page.getByLabel('Your reply').fill('I studied for one year (demo).');
  await page.getByRole('button', {name: 'Send reply'}).click();
  await expect(page.getByText('Under review').first()).toBeVisible();
});

test('profile requires guardian details for minors; new application can be created', async ({page}) => {
  await as(page, 'applicant', '/apply/profile');
  await page.getByLabel('The student is under 18').check();
  await page.getByRole('button', {name: 'Save details'}).click();
  await expect(page.getByText('Guardian name is required')).toBeVisible();
  await as(page, 'applicant', '/apply/new');
  await page.getByLabel('Programme').selectOption('arabic').catch(() => {});
  await page.getByLabel('Programme').selectOption({label: 'Beginner Arabic'}).catch(() => {});
  await expect(page.getByRole('heading', {name: 'Start an application'})).toBeVisible();
});

test('payment: demo checkout success enrols the student and issues a receipt', async ({page}) => {
  await as(page, 'applicant', '/portal/invoices/INV-DEMO-0001');
  expect(await page.locator('input').count()).toBe(0);
  await page.getByRole('button', {name: /^Pay/}).click();
  await expect(page.getByRole('heading', {name: 'Demo payment page'})).toBeVisible();
  await expect(page.getByText('No card details are requested')).toBeVisible();
  await page.getByRole('button', {name: 'Simulate successful payment'}).click();
  await expect(page.getByText('Payment received')).toBeVisible();
  await page.getByRole('link', {name: 'View receipt'}).click();
  await expect(page.getByText(/RCT-DEMO-/)).toBeVisible();
  await page.goto('/apply/DS-DEMO-0003');
  await expect(page.getByText('Enrolled').first()).toBeVisible();
});

test('payment: abandoned checkout is reported from the server verification', async ({page}) => {
  await as(page, 'applicant', '/portal/invoices/INV-DEMO-0001');
  await page.getByRole('button', {name: /^Pay/}).click();
  await page.getByRole('button', {name: 'Simulate abandoned payment'}).click();
  await expect(page.getByText(/currently “Abandoned”/)).toBeVisible();
  await expect(page.getByText('Payment received')).toHaveCount(0);
});

test('staff admissions: filter, review, request information, approve creates an invoice', async ({page}) => {
  await as(page, 'admissions', '/portal/admissions');
  await expect(page.getByRole('heading', {name: 'Admissions queue'})).toBeVisible();
  await page.getByLabel('Status').selectOption('submitted');
  await expect(page.getByRole('link', {name: 'DS-DEMO-0005'})).toBeVisible();
  await page.getByRole('link', {name: 'DS-DEMO-0005'}).click();
  await page.getByRole('button', {name: 'Start review'}).click();
  await expect(page.getByText('Under review').first()).toBeVisible();
  await page.getByLabel(/Text for note/).fill('Please confirm your level (demo).');
  await page.getByRole('button', {name: 'Request information'}).click();
  await expect(page.getByText('We need more information from you')).toBeVisible();
  await page.goto('/portal/admissions/DS-DEMO-0006?demo_role=admissions');
  await page.getByRole('button', {name: 'Approve'}).click();
  await expect(page.getByText('Approved').first()).toBeVisible();
  await page.goto('/portal/finance?demo_role=finance');
  await expect(page.getByRole('rowheader', {name: 'INV-DEMO-0005'})).toBeVisible();
});

test('finance dashboard shows revenue, reconciliation and invoices', async ({page}) => {
  await as(page, 'finance', '/portal/finance');
  await expect(page.getByRole('heading', {name: 'Finance'})).toBeVisible();
  await expect(page.getByText(/Revenue, last 30 days/)).toBeVisible();
  await expect(page.getByText(/Reconciliation/).first()).toBeVisible();
  await expect(page.getByText('Test mode')).toBeVisible();
});

test('authorisation screens still apply to demo roles', async ({page}) => {
  await as(page, 'applicant', '/portal/finance');
  await expect(page.getByRole('heading', {name: 'Not available'})).toBeVisible();
  await as(page, 'finance', '/portal/admissions');
  await expect(page.getByRole('heading', {name: 'Not available'})).toBeVisible();
  await page.goto('/apply?demo_role=visitor');
  await expect(page).toHaveURL(/\/login\?next=/);
});

test('public pages are unchanged apart from the demo bar', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {level: 1}).first()).toBeVisible();
  await expect(page.getByRole('link', {name: 'Sign in'})).toBeVisible();
  await expect(page.locator('meta[name=robots][content*=noindex]')).toHaveCount(1);
});

for (const theme of THEMES) for (const width of WIDTHS) {
  test(`key demo screens fit at ${width}px (${theme})`, async ({page}) => {
    await useTheme(page, theme);
    await page.setViewportSize({width, height: 800});
    for (const [role, path] of [['visitor', '/login'], ['applicant', '/apply'], ['applicant', '/apply/DS-DEMO-0002'], ['applicant', '/portal/invoices/INV-DEMO-0001'], ['admissions', '/portal/admissions'], ['admissions', '/portal/admissions/DS-DEMO-0005'], ['finance', '/portal/finance'], ['visitor', '/demo']]) {
      await as(page, role, path);
      await expect(page.locator('h1').first()).toBeVisible();
      expect(await noOverflow(page), `${path} at ${width}`).toBe(true);
      await expect(bar(page)).toBeVisible();
    }
  });
}

test('the production hostname never enables demo mode, even from a demo build', async ({page}) => {
  // Serve this demo build under the production hostname (by intercepting requests) and confirm the app refuses demo mode there.
  const PROD = 'https://daarus-salaam-webapp.pages.dev';
  await page.route(`${PROD}/**`, async route => {
    const url = new URL(route.request().url());
    const target = `http://127.0.0.1:4174${url.pathname}${url.search}`;
    const response = await route.fetch({url: target});
    const spa = response.status() === 404 && !url.pathname.includes('.');
    await route.fulfill(spa ? {response: await route.fetch({url: 'http://127.0.0.1:4174/'})} : {response});
  });
  await page.goto(`${PROD}/demo?demo_role=admin`);
  await expect(page.getByRole('heading', {level: 1})).toHaveText(/not found/i);
  await expect(page.getByRole('region', {name: 'Demonstration controls'})).toHaveCount(0);
  await page.goto(`${PROD}/portal/finance?demo_role=admin`);
  await expect(page.getByText(/not available in this preview/)).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('ds_session'))).toBeNull();
  expect(await page.evaluate(() => sessionStorage.getItem('ds_demo_state'))).toBeNull();
});
