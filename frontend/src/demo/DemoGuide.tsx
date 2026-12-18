import {Main} from '../components/Main';
import {DEMO_PASSWORD, DEMO_USERS, ROLE_LABELS, type RoleKey} from './store';

type Item = [label: string, path: string, role: RoleKey | 'visitor', note?: string];
const GROUPS: [string, Item[]][] = [
  ['Accounts (signed out)', [
    ['Sign in', '/login', 'visitor'], ['Create an account', '/register', 'visitor'], ['Forgot password', '/forgot-password', 'visitor'],
    ['Reset password (valid demo link)', '/reset-password?token=demo-token', 'visitor'], ['Activate account (valid demo link)', '/activate?token=demo-token', 'visitor'],
    ['Confirm email (valid demo link)', '/verify-email?token=demo-token', 'visitor'], ['Confirm email (expired link)', '/verify-email?token=expired', 'visitor'],
  ]],
  ['Applicant', [
    ['Applicant dashboard', '/apply', 'applicant'], ['Your details (profile and guardian)', '/apply/profile', 'applicant'], ['Start an application', '/apply/new', 'applicant'],
    ['Draft application — edit and submit', '/apply/DS-DEMO-0001', 'applicant', 'Submitting without motivation shows validation.'],
    ['Information requested — reply', '/apply/DS-DEMO-0002', 'applicant'], ['Approved — awaiting payment', '/apply/DS-DEMO-0003', 'applicant'], ['Enrolled', '/apply/DS-DEMO-0004', 'applicant'],
  ]],
  ['Invoices and payments', [
    ['Invoice list', '/portal/invoices', 'applicant'], ['Invoice awaiting payment (use Pay → demo checkout)', '/portal/invoices/INV-DEMO-0001', 'applicant'],
    ['Paid invoice', '/portal/invoices/INV-DEMO-0002', 'applicant'], ['Receipt', '/portal/receipts/DEMO-PAY-0001', 'applicant'],
  ]],
  ['Staff', [
    ['Staff home (admissions officer)', '/portal', 'admissions'], ['Admissions queue', '/portal/admissions', 'admissions'], ['Application review — submitted', '/portal/admissions/DS-DEMO-0005', 'admissions', 'Try review, request information, approve, reject.'],
    ['Application review — approved', '/portal/admissions/DS-DEMO-0010', 'admissions'], ['Finance dashboard', '/portal/finance', 'finance'], ['Administrator home', '/portal/admin', 'admin'], ['Academics home', '/portal/academics', 'admin'],
  ]],
  ['Later-phase portals (placeholders)', [
    ['Student portal', '/portal/student', 'student'], ['Instructor portal', '/portal/instructor', 'instructor'], ['Guardian portal', '/portal/guardian', 'guardian'],
  ]],
];
const href = (path: string, role: RoleKey | 'visitor') => `${path}${path.includes('?') ? '&' : '?'}demo_role=${role}`;

export default function DemoGuide() {
  return (
    <Main className="shell section">
      <h1 className="page-title">Demonstration guide</h1>
      <p className="notice" role="note">This is a preview-only demonstration. Everything shown is synthetic and held in your browser tab: no real accounts, payments, emails or backend are involved. Use “Reset data” in the bar below to start again. This mode does not exist in the production site.</p>
      <p>Each link opens the screen as the role it needs. You can also switch role at any time from the bar at the bottom of the page.</p>
      {GROUPS.map(([title, items]) => (
        <section key={title} className="panel demo-group">
          <h2 className="card-title">{title}</h2>
          <ul className="plain-list">{items.map(([label, path, role, note]) => (
            <li key={path}><a href={href(path, role)}>{label}</a> <span className="muted">· {role === 'visitor' ? 'signed out' : ROLE_LABELS[role]}{note ? ` · ${note}` : ''}</span></li>
          ))}</ul>
        </section>
      ))}
      <section className="panel">
        <h2 className="card-title">Demo sign-in accounts</h2>
        <p className="muted">The sign-in form also works with these. Password for all: <code>{DEMO_PASSWORD}</code></p>
        <ul className="plain-list">{(Object.keys(DEMO_USERS) as RoleKey[]).map(k => <li key={k}><code>{DEMO_USERS[k].email}</code> — {ROLE_LABELS[k]}</li>)}</ul>
      </section>
    </Main>
  );
}
