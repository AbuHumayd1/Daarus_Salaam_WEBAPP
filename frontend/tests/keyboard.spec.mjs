import {test, expect} from '@playwright/test';
import {ROUTES} from './helpers.mjs';

test('skip link is first in tab order and moves focus to main content', async ({page}) => {
  await page.goto('/about');
  await page.getByRole('heading', {level: 1}).waitFor();
  await page.keyboard.press('Tab');
  const skip = page.getByRole('link', {name: 'Skip to main content'});
  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#main$/);
  await expect(page.locator('main')).toBeFocused();
});

test('mobile menu opens, closes with Escape and returns focus to its button', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  const menu = page.getByRole('button', {name: 'Menu', exact: true});
  const nav = page.getByRole('navigation', {name: 'Main navigation'});
  await expect(nav).toBeHidden();
  await expect(nav.getByRole('link', {name: 'About', exact: true})).toBeHidden(); // not reachable by keyboard while closed
  await menu.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', {name: 'Close', exact: true})).toHaveAttribute('aria-expanded', 'true');
  await expect(nav).toBeVisible();
  await page.keyboard.press('Tab');
  await expect(nav.getByRole('link').first()).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(nav).toBeHidden();
  await expect(page.getByRole('button', {name: 'Menu', exact: true})).toBeFocused();
});

test('client-side navigation keeps the document, scrolls to top and focuses main', async ({page}) => {
  await page.setViewportSize({width: 1440, height: 900});
  await page.goto('/');
  await page.evaluate(() => { window.__marker = 'same-document'; window.scrollTo(0, 600); });
  await page.getByRole('navigation', {name: 'Main navigation'}).getByRole('link', {name: 'About', exact: true}).click();
  await expect(page).toHaveURL(/\/about$/);
  await expect(page.getByRole('navigation', {name: 'Main navigation'}).getByRole('link', {name: 'About', exact: true})).toHaveAttribute('aria-current', 'page');
  expect(await page.evaluate(() => window.__marker)).toBe('same-document');
  await expect(page.locator('main')).toBeFocused();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await page.goBack();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', {level: 1})).toContainText('Learn. Understand.');
});

test('focus indicators are visible on interactive elements in both appearances', async ({page}) => {
  for (const theme of ['light', 'dark']) {
    await page.goto('/contact');
    await page.evaluate(t => { document.documentElement.dataset.theme = t; }, theme);
    for (const name of ['Prepare an enquiry']) {
      const el = page.getByRole('link', {name});
      await el.focus();
      await page.keyboard.press('Shift+Tab');
      await page.keyboard.press('Tab');
      const style = await el.evaluate(e => { const s = getComputedStyle(e); return {w: parseFloat(s.outlineWidth), st: s.outlineStyle}; });
      expect(style.st).not.toBe('none');
      expect(style.w).toBeGreaterThanOrEqual(2);
    }
  }
});

test('landmarks and heading order on every route', async ({page}) => {
  for (const path of [...ROUTES, '/missing']) {
    await page.goto(path);
    await page.getByRole('heading', {level: 1}).waitFor();
    await expect(page.locator('header'), path).toHaveCount(1);
    await expect(page.locator('main'), path).toHaveCount(1);
    await expect(page.locator('footer'), path).toHaveCount(1);
    await expect(page.getByRole('navigation', {name: 'Main navigation'}), path).toHaveCount(1);
    await expect(page.getByRole('navigation', {name: 'Footer'}), path).toHaveCount(1);
    const levels = await page.$$eval('h1,h2,h3,h4,h5,h6', hs => hs.filter(h => h.getClientRects().length).map(h => Number(h.tagName[1])));
    expect(levels.filter(l => l === 1), path + ' h1 count').toHaveLength(1);
    expect(levels[0], path).toBe(1);
    levels.forEach((l, i) => { if (i > 0) expect(l - levels[i - 1], `${path} heading jump at #${i}`).toBeLessThanOrEqual(1); });
  }
});

test('form controls have accessible names', async ({page}) => {
  await page.goto('/admissions');
  for (const label of ['Programme', 'Preferred class arrangement', 'Preferred delivery']) await expect(page.getByLabel(label, {exact: true})).toBeVisible();
  await expect(page.getByLabel('Preferred delivery')).toHaveAccessibleDescription('Beginner Arabic is delivered live only.');
});
