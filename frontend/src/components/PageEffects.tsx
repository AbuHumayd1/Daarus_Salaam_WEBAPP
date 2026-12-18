import {useEffect} from 'react';
import {useLocation} from '../lib/router';

let firstView = true;

/**
 * Mounted once per route (keyed by pathname) after the page content has resolved.
 * Scrolls to a #hash target or the top, and moves focus to <main> on client-side navigation
 * so keyboard and screen-reader users land at the new content.
 */
export function PageEffects() {
  const {pathname, hash} = useLocation();
  useEffect(() => {
    const initial = firstView;
    firstView = false;
    if (hash.length > 1) {
      const target = document.getElementById(decodeURIComponent(hash.slice(1)));
      if (target) { target.scrollIntoView(); return; }
    }
    if (initial) return;
    window.scrollTo(0, 0);
    document.getElementById('main')?.focus({preventScroll: true});
  }, [pathname, hash]);
  return null;
}
