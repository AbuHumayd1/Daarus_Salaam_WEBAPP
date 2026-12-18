import {getToken, setToken} from '../lib/api';
import {Link} from '../lib/router';
import {dashboardFor} from './boot';
import {ROLE_LABELS, resetState, type RoleKey} from './store';

/** Fixed bottom bar present on every page in demo mode: states plainly that everything is synthetic and lets the reviewer switch role. */
export default function DemoBar() {
  const token = getToken();
  const current = token?.startsWith('demo:') ? token.slice(5) : 'visitor';
  const change = (value: string) => {
    if (value === 'visitor') { setToken(null); location.assign('/demo'); return; }
    setToken(`demo:${value}`);
    location.assign(dashboardFor(value as RoleKey));
  };
  return (
    <div className="demo-bar" role="region" aria-label="Demonstration controls">
      <strong className="demo-badge">DEMO</strong>
      <span className="demo-text">Synthetic data · nothing is real</span>
      <label className="demo-role">View as
        <select value={current} onChange={e => change(e.target.value)}>
          <option value="visitor">Visitor (signed out)</option>
          {(Object.keys(ROLE_LABELS) as RoleKey[]).map(k => <option key={k} value={k}>{ROLE_LABELS[k]}</option>)}
        </select>
      </label>
      <Link href="/demo">Guide</Link>
      <button type="button" onClick={() => { resetState(); location.reload(); }}>Reset data</button>
    </div>
  );
}
