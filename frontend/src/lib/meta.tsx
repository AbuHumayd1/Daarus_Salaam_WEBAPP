import {useEffect} from 'react';
import {SITE_NAME, SITE_ORIGIN} from './site';
import {useLocation} from './router';

export type MetaInfo = {title: string; description: string; noindex?: boolean};

export const pageTitle = (title: string) => `${title} | ${SITE_NAME}`;

function upsert(selector: string, create: () => HTMLElement, attribute: string, value: string) {
  let element = document.head.querySelector<HTMLElement>(selector);
  if (!element) {
    element = create();
    document.head.appendChild(element);
  }
  element.setAttribute(attribute, value);
}
const meta = (key: 'name' | 'property', name: string, content: string) =>
  upsert(`meta[${key}="${name}"]`, () => {
    const el = document.createElement('meta');
    el.setAttribute(key, name);
    return el;
  }, 'content', content);

/**
 * Per-route head tags. No og:image/twitter:image is emitted until an approved institutional image exists.
 * Note: these are set at runtime; crawlers that do not run JavaScript see the defaults in index.html.
 */
export function Meta({title, description, noindex}: MetaInfo) {
  const {pathname} = useLocation();
  useEffect(() => {
    const url = SITE_ORIGIN + (pathname === '/' ? '/' : pathname);
    document.title = title;
    meta('name', 'description', description);
    meta('name', 'robots', noindex ? 'noindex, nofollow' : 'index, follow');
    meta('property', 'og:type', 'website');
    meta('property', 'og:site_name', SITE_NAME);
    meta('property', 'og:locale', 'en');
    meta('property', 'og:title', title);
    meta('property', 'og:description', description);
    meta('name', 'twitter:card', 'summary');
    meta('name', 'twitter:title', title);
    meta('name', 'twitter:description', description);
    const canonical = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (noindex) {
      canonical?.remove();
      document.head.querySelector('meta[property="og:url"]')?.remove();
    } else {
      upsert('link[rel="canonical"]', () => {
        const el = document.createElement('link');
        el.setAttribute('rel', 'canonical');
        return el;
      }, 'href', url);
      meta('property', 'og:url', url);
    }
  }, [title, description, noindex, pathname]);
  return null;
}
