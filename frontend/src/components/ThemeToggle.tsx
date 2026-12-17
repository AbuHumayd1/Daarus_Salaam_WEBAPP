import {useEffect, useState} from 'react';
import {applyTheme, persistTheme, readInitialTheme, type Theme} from '../lib/theme';

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(readInitialTheme);
  useEffect(() => applyTheme(theme), [theme]);
  const dark = theme === 'dark';
  return (
    <button className="theme-toggle" type="button" aria-label={dark ? 'Switch to light appearance' : 'Switch to dark appearance'}
      onClick={() => { const next: Theme = dark ? 'light' : 'dark'; persistTheme(next); setTheme(next); }}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true" focusable="false">
        {dark
          ? <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></>
          : <path d="M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z"/>}
      </svg>
    </button>
  );
}
