/**
 * Demonstration mode switch. Two independent conditions must both hold:
 *  1. the bundle was built as a preview/demo build (compile-time constant; false in production builds, so all demo code is tree-shaken out), and
 *  2. the page is served from localhost or a *.pages.dev preview host that is NOT the production hostname.
 */
const PRODUCTION_HOSTS = ['daarus-salaam-webapp.pages.dev'];

function hostAllowed(): boolean {
  if (typeof location === 'undefined') return false;
  const host = location.hostname;
  if (host === 'localhost' || host === '127.0.0.1') return true;
  return host.endsWith('.pages.dev') && !PRODUCTION_HOSTS.includes(host);
}

export const DEMO: boolean = __DEMO_BUILD__ && hostAllowed();
