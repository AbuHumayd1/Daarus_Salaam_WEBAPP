import {useEffect, type ReactNode} from 'react';
import {Main} from './Main';
import {apiConfigured} from '../lib/api';
import {useAuth} from '../lib/auth';
import {Link, useLocation, useRouter} from '../lib/router';

/** Gate for private screens. The server enforces every permission; this only decides what to show. */
export function Guard({permission, children}: {permission?: string; children: ReactNode}) {
  const {user, loading, can} = useAuth();
  const {navigate} = useRouter();
  const {pathname, search} = useLocation();
  useEffect(() => {
    if (!loading && !user && apiConfigured) navigate(`/login?next=${encodeURIComponent(pathname + search)}`, {replace: true});
  }, [loading, user, pathname, search, navigate]);
  if (!apiConfigured) return <Main className="shell section"><p className="notice" role="status">Online accounts are not available in this preview. <Link href="/">Return home</Link>.</p></Main>;
  if (loading || !user) return <Main className="shell section"><p className="loading" aria-live="polite">Loading…</p></Main>;
  if (permission && !can(permission)) {
    return <Main className="shell section"><h1 className="page-title">Not available</h1><p>Your account does not have access to this page.</p><Link className="button" href={user.dashboard}>Go to your dashboard</Link></Main>;
  }
  return <>{children}</>;
}
