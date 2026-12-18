import {Suspense} from 'react';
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
  return <RouterProvider><AuthProvider><Screen/></AuthProvider></RouterProvider>;
}
