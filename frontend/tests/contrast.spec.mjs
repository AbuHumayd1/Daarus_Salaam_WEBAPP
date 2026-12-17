import {test, expect} from '@playwright/test';
import {ROUTES, THEMES, useTheme} from './helpers.mjs';

/** Measures real rendered text colour against its effective background (gradients: worst stop). WCAG AA: 4.5, large text 3. */
async function measure(page) {
  return page.evaluate(() => {
    const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const [r, g, b, a = 1] = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r, g, b, a}; };
    const over = (top, bottom) => ({r: top.r * top.a + bottom.r * (1 - top.a), g: top.g * top.a + bottom.g * (1 - top.a), b: top.b * top.a + bottom.b * (1 - top.a), a: 1});
    const lum = ({r, g, b}) => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
    const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
    const backgrounds = el => {
      let layers = [];
      for (let n = el; n; n = n.parentElement) {
        const s = getComputedStyle(n);
        if (s.backgroundImage.includes('gradient')) { const stops = [...s.backgroundImage.matchAll(/rgba?\([^)]+\)/g)].map(m => parse(m[0])); return stops.map(st => layers.reduceRight((acc, l) => over(l, acc), st)); }
        const bg = parse(s.backgroundColor); if (bg && bg.a > 0) { layers.push(bg); if (bg.a === 1) break; }
      }
      const base = {r: 255, g: 255, b: 255, a: 1};
      return [layers.reduceRight((acc, l) => over(l, acc), base)];
    };
    const out = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      const el = t.parentElement;
      if (!t.textContent.trim() || seen.has(el) || !el.getClientRects().length || el.closest('noscript,script,style')) continue;
      seen.add(el);
      const s = getComputedStyle(el);
      if (s.visibility === 'hidden' || s.opacity === '0') continue;
      let fg = parse(s.color); const op = parseFloat(s.opacity);
      const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight, 10) >= 700;
      const large = size >= 24 || (size >= 18.66 && bold);
      for (const bg of backgrounds(el)) {
        const r = ratio(over(fg, bg), bg);
        if (r < (large ? 3 : 4.5)) out.push(`${el.tagName.toLowerCase()}.${el.className} "${t.textContent.trim().slice(0, 28)}" ${r.toFixed(2)} (${s.color} on rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)}))`);
      }
    }
    return out;
  });
}

for (const theme of THEMES) {
  for (const width of [390, 1440]) {
    test(`rendered text contrast meets WCAG AA (${theme}, ${width}px)`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await useTheme(page, theme);
      for (const path of [...ROUTES, '/missing']) {
        await page.goto(path);
        await page.getByRole('heading', {level: 1}).waitFor();
        await page.evaluate(() => document.fonts.ready);
        expect(await measure(page), `${theme} ${path}`).toEqual([]);
      }
    });
  }
}
