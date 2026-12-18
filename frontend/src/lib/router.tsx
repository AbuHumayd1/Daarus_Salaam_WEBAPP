import {createContext, useCallback, useContext, useEffect, useMemo, useState, type AnchorHTMLAttributes, type MouseEvent, type ReactNode} from 'react';

/** Minimal History API router. No dependency; later screens register routes in src/app/routes.tsx. */
export type Location = {pathname: string; search: string; hash: string};
export type Params = Record<string, string>;

export const normalisePath = (path: string) => path.replace(/\/+$/, '') || '/';
const read = (): Location => ({pathname: normalisePath(window.location.pathname), search: window.location.search, hash: window.location.hash});
const same = (a: Location, b: Location) => a.pathname === b.pathname && a.search === b.search && a.hash === b.hash;

type RouterContextValue = {location: Location; navigate: (to: string, options?: {replace?: boolean}) => void};
const RouterContext = createContext<RouterContextValue | null>(null);

export function RouterProvider({children}: {children: ReactNode}) {
  const [location, setLocation] = useState<Location>(read);
  useEffect(() => {
    const sync = () => setLocation(previous => {
      const next = read();
      return same(previous, next) ? previous : next;
    });
    window.addEventListener('popstate', sync);
    window.addEventListener('hashchange', sync);
    return () => {
      window.removeEventListener('popstate', sync);
      window.removeEventListener('hashchange', sync);
    };
  }, []);
  const navigate = useCallback((to: string, options?: {replace?: boolean}) => {
    const url = new URL(to, window.location.origin);
    window.history[options?.replace ? 'replaceState' : 'pushState'](null, '', url.pathname + url.search + url.hash);
    setLocation(read());
  }, []);
  const value = useMemo(() => ({location, navigate}), [location, navigate]);
  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>;
}

export function useRouter() {
  const context = useContext(RouterContext);
  if (!context) throw new Error('useRouter must be used inside <RouterProvider>');
  return context;
}

export const useLocation = () => useRouter().location;

/** Match '/programmes/:slug' style patterns. Returns captured params or null. */
export function matchPath(pattern: string, pathname: string): Params | null {
  const a = pattern.split('/').filter(Boolean);
  const b = pathname.split('/').filter(Boolean);
  if (a.length !== b.length) return null;
  const params: Params = {};
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith(':')) {
      try { params[a[i].slice(1)] = decodeURIComponent(b[i]); } catch { return null; }
    } else if (a[i] !== b[i]) return null;
  }
  return params;
}

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, 'href'> & {href: string};

/** Internal links navigate client-side; modified clicks, new tabs, downloads and other origins use the browser. */
export function Link({href, onClick, ...rest}: LinkProps) {
  const {location, navigate} = useRouter();
  const handle = (event: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(event);
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if ((rest.target && rest.target !== '_self') || rest.download !== undefined) return;
    const url = new URL(href, window.location.href);
    if (url.origin !== window.location.origin) return;
    const target: Location = {pathname: normalisePath(url.pathname), search: url.search, hash: url.hash};
    if (target.hash && target.pathname === location.pathname && target.search === location.search) return; // in-page anchor: browser handles it
    event.preventDefault();
    if (same(target, location)) window.scrollTo(0, 0);
    else navigate(url.pathname + url.search + url.hash);
  };
  return <a href={href} onClick={handle} {...rest} />;
}
