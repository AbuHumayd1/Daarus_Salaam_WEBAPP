import {test, expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {ROUTES, THEMES, WIDTHS, noOverflow, useTheme} from './helpers.mjs';

for (const theme of THEMES) {
  for (const width of [390, 1440]) {
    test(`axe: no WCAG A/AA violations (${theme}, ${width}px)`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await useTheme(page, theme);
      const found = [];
      for (const path of [...ROUTES, '/missing']) {
        await page.goto(path);
        await page.getByRole('heading', {level: 1}).waitFor();
        const results = await new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']).analyze();
        found.push(...results.violations.map(v => `${path}: ${v.id} — ${v.nodes.map(n => n.target.join(' ')).join(' | ')}`));
      }
      expect(found).toEqual([]);
    });
  }
}

for (const width of WIDTHS) {
  test(`no horizontal overflow at ${width}px on every route in both appearances`, async ({page}) => {
    await page.setViewportSize({width, height: 844});
    for (const theme of THEMES) {
      await useTheme(page, theme);
      for (const path of [...ROUTES, '/missing']) {
        await page.goto(path);
        await page.getByRole('heading', {level: 1}).waitFor();
        await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
        expect(await noOverflow(page), `${theme} ${path} @${width}`).toBe(true);
      }
    }
  });
}

test('touch targets are at least 44px on mobile', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  for (const path of ['/', '/programmes', '/programmes/arabic', '/admissions', '/contact', '/faq', '/about']) {
    await page.goto(path);
    await page.getByRole('heading', {level: 1}).waitFor();
    await page.getByRole('button', {name: 'Menu', exact: true}).click();
    // Standalone controls only; links inside running text are exempt (WCAG 2.5.8 inline exception).
    const small = await page.evaluate(() => [...document.querySelectorAll('a, button, summary, select')]
      .filter(e => e.getClientRects().length && !e.classList.contains('skip-link') && !(e.closest('p') && !e.closest('footer') && !e.matches('.editorial-item p a')))
      .map(e => { const r = e.getBoundingClientRect(); return {t: (e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 30), h: Math.round(r.height)}; })
      .filter(x => x.h < 43.5));
    expect(small, path).toEqual([]);
  }
});
