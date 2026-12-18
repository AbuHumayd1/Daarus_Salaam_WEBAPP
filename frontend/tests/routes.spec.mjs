import {test, expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {ORIGIN, ROUTES, useTheme} from './helpers.mjs';

const meta = (page, selector, attr = 'content') => page.locator(selector).first().getAttribute(attr);

test.describe('invalid routes', () => {
  for (const path of ['/does-not-exist', '/programmes/unknown-slug', '/programmes/arabic/extra', '/about/nope', '/admissions/x/y']) {
    test('404 page for ' + path, async ({page}) => {
      await page.goto(path);
      const heading = page.getByRole('heading', {level: 1});
      await expect(heading).toHaveText(path.startsWith('/programmes/unknown') ? 'Programme not found' : 'Page not found');
      await expect(page).toHaveTitle(/not found \| Daarus Salaam/i);
      expect(await meta(page, 'meta[name="robots"]')).toBe('noindex, nofollow');
      await expect(page.locator('link[rel="canonical"]')).toHaveCount(0);
      await expect(page.getByRole('link', {name: 'Return home'})).toBeVisible();
      await expect(page.getByRole('navigation', {name: 'Main navigation'})).toHaveCount(1);
      await expect(page.locator('footer')).toHaveCount(1);
    });
  }
  test('404 recovery navigates client-side and restores indexable meta', async ({page}) => {
    await page.goto('/nowhere');
    await page.evaluate(() => { window.__marker = 'same-document'; });
    await page.getByRole('link', {name: 'View programmes'}).click();
    await expect(page).toHaveURL(/\/programmes$/);
    expect(await page.evaluate(() => window.__marker)).toBe('same-document');
    expect(await meta(page, 'meta[name="robots"]')).toBe('index, follow');
    expect(await meta(page, 'link[rel="canonical"]', 'href')).toBe(ORIGIN + '/programmes');
  });
  test('trailing slash resolves to the page', async ({page}) => {
    await page.goto('/about/');
    await expect(page.getByRole('heading', {level: 1})).toHaveText('About Daarus Salaam');
  });
});

test.describe('metadata', () => {
  test('every route has unique, complete head tags and no fabricated image', async ({page}) => {
    const titles = new Set();
    const descriptions = new Set();
    for (const path of ROUTES) {
      await page.goto(path);
      // Head tags are written by an effect after render, and index.html ships home-page defaults, so wait for this route's canonical URL
      // and a title that matches og:title before reading (WebKit can read the defaults early).
      await expect.poll(() => page.evaluate(() => [document.querySelector('link[rel="canonical"]')?.getAttribute('href'), document.title === document.querySelector('meta[property="og:title"]')?.getAttribute('content')]), {message: path}).toEqual([ORIGIN + path, true]);
      const title = await page.title();
      const description = await meta(page, 'meta[name="description"]');
      expect(title.length, path).toBeGreaterThan(8);
      expect(description.length, path).toBeGreaterThan(40);
      expect(description.length, path).toBeLessThan(200);
      titles.add(title); descriptions.add(description);
      const url = ORIGIN + path;
      expect(await meta(page, 'link[rel="canonical"]', 'href'), path).toBe(url);
      expect(await meta(page, 'meta[property="og:url"]'), path).toBe(url);
      expect(await meta(page, 'meta[property="og:title"]'), path).toBe(title);
      expect(await meta(page, 'meta[property="og:description"]'), path).toBe(description);
      expect(await meta(page, 'meta[property="og:type"]'), path).toBe('website');
      expect(await meta(page, 'meta[name="twitter:card"]'), path).toBe('summary');
      expect(await meta(page, 'meta[name="twitter:title"]'), path).toBe(title);
      expect(await meta(page, 'meta[name="robots"]'), path).toBe('index, follow');
      await expect(page.locator('meta[property="og:image"], meta[name="twitter:image"]'), path).toHaveCount(0);
      await expect(page.locator('meta[name="description"]'), path).toHaveCount(1);
      await expect(page.locator('link[rel="canonical"]'), path).toHaveCount(1);
    }
    expect(titles.size).toBe(ROUTES.length);
    expect(descriptions.size).toBe(ROUTES.length);
  });
  test('client-side navigation updates title and canonical; query strings stay out of the canonical', async ({page}) => {
    await page.goto('/');
    await page.getByRole('link', {name: 'View All Programmes'}).click();
    await expect(page).toHaveTitle('Programmes | Daarus Salaam');
    await page.goto('/admissions?programme=arabic');
    expect(await meta(page, 'link[rel="canonical"]', 'href')).toBe(ORIGIN + '/admissions');
  });
  test('sitemap lists only real routes and robots.txt points to it', async ({page, request}) => {
    const robots = await (await request.get('/robots.txt')).text();
    expect(robots).toContain('Sitemap: ' + ORIGIN + '/sitemap.xml');
    const xml = await (await request.get('/sitemap.xml')).text();
    const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
    expect(locs.sort()).toEqual(ROUTES.map(p => ORIGIN + p).sort());
    for (const loc of locs) {
      await page.goto(loc.replace(ORIGIN, ''));
      await expect(page.getByRole('heading', {level: 1}), loc).not.toHaveText(/not found/i);
    }
  });
});

test.describe('links and resources', () => {
  test('no broken internal links or hash targets', async ({page}) => {
    const seen = new Set();
    const hashes = [];
    for (const path of ROUTES) {
      await page.goto(path);
      const hrefs = await page.$$eval('a[href]', as => as.map(a => a.getAttribute('href')));
      for (const href of hrefs) {
        if (!href.startsWith('/') || href.startsWith('//')) continue;
        const url = new URL(href, 'http://x');
        seen.add(url.pathname);
        if (url.hash) hashes.push([url.pathname, url.hash.slice(1)]);
      }
    }
    for (const path of seen) {
      await page.goto(path);
      await expect(page.getByRole('heading', {level: 1}), path).not.toHaveText(/not found/i);
    }
    for (const [path, id] of hashes) {
      await page.goto(path);
      await expect(page.getByRole('heading', {level: 1}).first(), path).toBeVisible();
      await expect(page.locator('#' + id), path + '#' + id).toHaveCount(1);
    }
  });
  test('external links are well-formed and fonts are self-hosted', async ({page}) => {
    const hosts = new Set();
    page.on('request', r => hosts.add(new URL(r.url()).host));
    for (const path of ['/', '/contact']) {
      await page.goto(path);
      for (const href of await page.$$eval('a[href^="http"]', as => as.map(a => a.href))) expect(() => new URL(href), href).not.toThrow();
    }
    await page.waitForLoadState('networkidle');
    expect([...hosts].filter(h => h !== '127.0.0.1:4173')).toEqual([]);
    const fonts = await page.evaluate(() => document.fonts.check('16px Manrope'));
    expect(fonts).toBe(true);
  });
});

test.describe('appearance', () => {
  test('stored appearance is applied before the application script runs', async ({page}) => {
    await useTheme(page, 'dark');
    await page.route(/\/src\/main\.tsx/, route => route.abort());
    await page.goto('/about');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute('content', '#1B221F');
  });
  test('follows the system preference when nothing is stored, and toggling updates theme-color', async ({page}) => {
    await page.emulateMedia({colorScheme: 'dark'});
    await page.goto('/about');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.getByRole('button', {name: 'Switch to light appearance'}).click();
    await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute('content', '#FFFFFF');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  });
});

test('motto is preserved exactly in the homepage footer', async ({page}) => {
  await page.goto('/');
  const motto = page.locator('footer .motto');
  const source = readFileSync(new URL('../src/lib/motto.ts', import.meta.url), 'utf8');
  const [arabic, reference, english] = [...source.matchAll(/='([^']+)';/g)].map(m => m[1]);
  expect(english).toBe('“And Allah invites to the Home of Peace and guides whom He wills to a straight path.”');
  expect(reference).toBe('[يونس: 25]');
  await expect(motto.locator('p').nth(0)).toHaveText(arabic);
  await expect(motto.locator('p').nth(1)).toHaveText(reference);
  await expect(motto.locator('p').nth(2)).toHaveText(english);
  await expect(motto.locator('p[lang=ar]').first()).toHaveAttribute('dir', 'rtl');
});
