import {lazy, Suspense} from 'react';
import {DEMO} from '../demo/flag';
import {ErrorBoundary} from '../components/ErrorBoundary';
import {HomeFooter, PageFooter} from '../components/Footer';
import {Main} from '../components/Main';
import {Navbar} from '../components/Navbar';
import {PageEffects} from '../components/PageEffects';
import {SkipLink} from '../components/SkipLink';
import {Meta} from '../lib/meta';
import {AuthProvider} from '../lib/auth';
import {RouterProvider, useLocation} from '../lib/router';
import NotFound from '../pages/NotFound';
import {notFoundMeta, resolveRoute} from './routes';

/** Demo-only chrome; the literal build flag lets bundlers remove it entirely from production builds. */
const DemoBar = __DEMO_BUILD__ ? lazy(() => import('../demo/DemoBar')) : null;

function Loading() {
  return <Main className="shell section" ><p className="loading" aria-live="polite">Loading…</p></Main>;
}

function Screen() {
  const {pathname} = useLocation();
  const match = resolveRoute(pathname);
  const meta = match ? match.route.meta(match.params) : notFoundMeta;
  return (
    <>
      <Meta {...meta}/>
      <SkipLink/>
      <Navbar/>
      <ErrorBoundary key={pathname}>
        <Suspense key={pathname} fallback={<Loading/>}>
          <PageEffects/>
          {match ? match.route.element(match.params) : <NotFound/>}
        </Suspense>
      </ErrorBoundary>
      {match?.route.footer === 'full' ? <HomeFooter/> : <PageFooter/>}
    </>
  );
}

export function App() {
  return <RouterProvider><AuthProvider><Screen/>{__DEMO_BUILD__ && DEMO && DemoBar && <Suspense fallback={null}><DemoBar/></Suspense>}</AuthProvider></RouterProvider>;
}
