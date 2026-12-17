export const ROUTES = ['/', '/about', '/programmes', '/programmes/beginner-arabic', '/programmes/arabic', '/programmes/quran', '/programmes/islamic-studies', '/admissions', '/contact', '/faq', '/policies', '/privacy', '/terms'];
export const WIDTHS = [320, 390, 430, 768, 1024, 1440, 1920];
export const THEMES = ['light', 'dark'];
export const ORIGIN = 'https://daarus-salaam-webapp.pages.dev';

/** Store the appearance preference before any page script runs (same key as the app). */
export async function useTheme(page, theme) {
  await page.addInitScript(t => { try { localStorage.setItem('appearance', t); } catch {} }, theme);
}

export const noOverflow = page => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
