import {setToken} from '../lib/api';
import {DEMO_USERS, getState, ROLE_LABELS, save, type RoleKey} from './store';

/** Runs before the app renders (demo builds on preview hosts only). `?demo_role=<role>` selects a demo role; `visitor` signs out. */
export function bootDemo() {
  getState(); save();
  document.documentElement.classList.add('demo-mode');
  const robots = document.createElement('meta');
  robots.name = 'robots'; robots.content = 'noindex, nofollow';
  document.head.appendChild(robots);
  const url = new URL(location.href);
  const role = url.searchParams.get('demo_role');
  if (role) {
    if (role === 'visitor') setToken(null);
    else if (role in ROLE_LABELS) setToken(`demo:${role as RoleKey}`);
    url.searchParams.delete('demo_role');
    history.replaceState(null, '', url.pathname + url.search + url.hash);
  }
}
export const dashboardFor = (role: RoleKey) => DEMO_USERS[role].dashboard;
