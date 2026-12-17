/**
 * Appearance handling. public/theme-init.js runs before first paint and MUST stay in sync
 * with readInitialTheme(): stored 'dark' wins; with nothing stored the system preference decides.
 */
export type Theme = 'light' | 'dark';
export const THEME_KEY = 'appearance';
export const THEME_COLOURS: Record<Theme, string> = {light: '#FFFFFF', dark: '#1B221F'};

export function readInitialTheme(): Theme {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    return stored === 'dark' || (!stored && matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', THEME_COLOURS[theme]);
}

export function persistTheme(theme: Theme) {
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* storage unavailable (private mode); preference lasts for this page view only */
  }
}
