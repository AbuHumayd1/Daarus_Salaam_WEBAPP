import {defineConfig} from 'vite';

/**
 * Preview-only demonstration mode (synthetic data, mocked API). It is compiled in ONLY for:
 *   - a Cloudflare Pages build of a branch other than the production branch (CF_PAGES=1, CF_PAGES_BRANCH != main), or
 *   - a build with VITE_DEMO_MODE=true (local/CI demo tests).
 * A build for the production branch can never include it: VITE_DEMO_MODE=true there fails the build.
 * Even when compiled in, the app refuses to run it on the production hostname (see src/demo/flag.ts).
 */
const PRODUCTION_BRANCH = process.env.DS_PRODUCTION_BRANCH || 'main';
const onCloudflare = process.env.CF_PAGES === '1';
const branch = process.env.CF_PAGES_BRANCH || '';
const requested = process.env.VITE_DEMO_MODE === 'true';

if (requested && onCloudflare && branch === PRODUCTION_BRANCH) {
  throw new Error(`Refusing to build demonstration mode for the production branch "${PRODUCTION_BRANCH}".`);
}
const demo = requested || (onCloudflare && branch !== '' && branch !== PRODUCTION_BRANCH);

export default defineConfig({
  define: {__DEMO_BUILD__: JSON.stringify(demo)},
});
