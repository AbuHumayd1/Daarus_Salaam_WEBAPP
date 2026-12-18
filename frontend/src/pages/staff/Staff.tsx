import {useCallback, useEffect, useState, type FormEvent} from 'react';
import {ErrorNote, Field} from '../../components/Form';
import {Main} from '../../components/Main';
import {ApiError, get, post, type Application, type Invoice, type Page} from '../../lib/api';
import {useAuth} from '../../lib/auth';
import {formatDate, formatMoney, label} from '../../lib/format';
import {Link} from '../../lib/router';
import {StatusBadge} from '../portal/Applicant';

type Row = {reference: string; status: string; programme: string; applicant: string; email: string; submitted_at: string | null; created_at: string};
type StaffApplication = Application & {
  applicant: {full_name: string; email: string; phone: string; country: string; is_minor: boolean; guardian_name: string; guardian_relationship: string; guardian_phone: string; guardian_email: string};
  notes: {author: string | null; body: string; at: string}[]; information_requests: {message: string; response: string; requested_at: string; responded_at: string | null}[];
};
const STATUSES = ['submitted', 'under_review', 'info_requested', 'placement_pending', 'approved', 'rejected', 'withdrawn', 'enrolled'];

export function StaffHome() {
  const {user, can} = useAuth();
  const links: [string, string, string][] = [
    ['admissions.view_all', '/portal/admissions', 'Admissions queue'], ['finance.view', '/portal/finance', 'Finance'],
  ];
  return (
    <Main className="shell section">
      <h1 className="page-title">Staff portal</h1>
      <p className="page-intro">Signed in as {user?.full_name}. Roles: {user?.roles.map(label).join(', ')}.</p>
      <ul className="plain-list">{links.filter(([perm]) => can(perm)).map(([, href, text]) => <li key={href}><Link href={href}>{text}</Link></li>)}</ul>
      <p className="muted">Other management screens (programmes, users, roles) are available through the API and will gain screens in a later batch.</p>
    </Main>
  );
}

/** Student, instructor and guardian dashboards belong to later phases; say so plainly rather than show empty shells. */
export function ComingLater({title}: {title: string}) {
  return <Main className="shell section"><h1 className="page-title">{title}</h1><p className="page-intro">This portal is built in a later phase. Your account and role are active.</p><p><Link href="/">Return home</Link></p></Main>;
}

export function AdmissionsQueue() {
  const [status, setStatus] = useState('');
  const [q, setQ] = useState('');
  const [page, setPage] = useState<Page<Row> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => {
    const params = new URLSearchParams(); if (status) params.set('status', status); if (q.trim()) params.set('q', q.trim());
    get<Page<Row>>(`/admissions/staff/applications?${params}`).then(setPage).catch(setError);
  }, [status, q]);
  useEffect(() => { load(); }, [load]);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/portal">Staff / Admissions</Link>
      <h1 className="page-title">Admissions queue</h1>
      <div className="filters">
        <Field label="Status">{p => <select {...p} value={status} onChange={e => setStatus(e.target.value)}><option value="">All</option>{STATUSES.map(s => <option key={s} value={s}>{label(s)}</option>)}</select>}</Field>
        <Field label="Search">{p => <input {...p} type="search" placeholder="Name, email or reference" value={q} onChange={e => setQ(e.target.value)}/>}</Field>
      </div>
      <ErrorNote error={error}/>
      {page && page.results.length === 0 && <p>No applications match.</p>}
      {page && page.results.length > 0 && (
        <div className="table-wrap"><table className="data-table">
          <caption className="sr-only">Applications</caption>
          <thead><tr><th scope="col">Reference</th><th scope="col">Applicant</th><th scope="col">Programme</th><th scope="col">Status</th><th scope="col">Submitted</th></tr></thead>
          <tbody>{page.results.map(r => <tr key={r.reference}><th scope="row"><Link href={`/portal/admissions/${r.reference}`}>{r.reference}</Link></th><td>{r.applicant}<br/><span className="muted">{r.email}</span></td><td>{r.programme}</td><td>{label(r.status)}</td><td>{formatDate(r.submitted_at)}</td></tr>)}</tbody>
        </table></div>
      )}
      {page && <p className="muted">{page.count} application{page.count === 1 ? '' : 's'}</p>}
    </Main>
  );
}

export function AdmissionsDetail({reference}: {reference: string}) {
  const {can} = useAuth();
  const [app, setApp] = useState<StaffApplication | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const base = `/admissions/staff/applications/${encodeURIComponent(reference)}`;
  useEffect(() => { get<StaffApplication>(base).then(setApp).catch(setError); }, [base]);
  if (!app) return <Main className="shell section"><Link className="breadcrumb" href="/portal/admissions">Admissions</Link>{error ? <ErrorNote error={error}/> : <p className="loading">Loading…</p>}</Main>;
  const act = async (path: string, body: object = {}) => {
    if (busy) return;
    setBusy(true); setError(null);
    try { setApp(await post<StaffApplication>(`${base}/${path}`, body)); setText(''); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const need = (e: FormEvent, path: string, key: string) => { e.preventDefault(); void act(path, {[key]: text}); };
  const review = can('admissions.review'), decide = can('admissions.decide');
  const open = ['submitted', 'under_review', 'info_requested', 'placement_pending'].includes(app.status);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/portal/admissions">Admissions / {app.reference}</Link>
      <h1 className="page-title">{app.applicant.full_name}</h1>
      <p><StatusBadge status={app.status}/> · {app.programme.name}</p>
      <div className="detail-layout">
        <section className="panel">
          <h2 className="card-title">Application</h2>
          <dl className="facts-list">
            <dt>Email</dt><dd>{app.applicant.email}</dd><dt>Phone</dt><dd>{app.applicant.phone || '—'}</dd><dt>Country</dt><dd>{app.applicant.country || '—'}</dd>
            {app.applicant.is_minor && <><dt>Guardian</dt><dd>{app.applicant.guardian_name} ({app.applicant.guardian_relationship}) · {app.applicant.guardian_phone} · {app.applicant.guardian_email}</dd></>}
            <dt>Motivation</dt><dd>{app.motivation || '—'}</dd><dt>Previous learning</dt><dd>{app.prior_learning || '—'}</dd>
          </dl>
          <h2 className="card-title">Staff notes</h2>
          <ul className="plain-list">{app.notes.map((n, i) => <li key={i}>{n.body} <span className="muted">— {n.author ?? 'staff'}, {formatDate(n.at)}</span></li>)}</ul>
          <form onSubmit={e => need(e, 'notes', 'body')}>
            <Field label="Text for note, information request, or decision reason">{p => <textarea {...p} rows={3} maxLength={1000} value={text} onChange={e => setText(e.target.value)}/>}</Field>
            <ErrorNote error={error}/>
            <div className="actions-row">
              {can('admissions.notes') && <button className="button outline-button" type="submit" disabled={busy || !text.trim()}>Add internal note</button>}
              {review && app.status === 'submitted' && <button className="button outline-button" type="button" disabled={busy} onClick={() => void act('review')}>Start review</button>}
              {review && open && <button className="button outline-button" type="button" disabled={busy || !text.trim()} onClick={() => void act('request-info', {message: text})}>Request information</button>}
              {decide && open && <button className="button" type="button" disabled={busy} onClick={() => void act('approve', {reason: text})}>Approve</button>}
              {decide && open && <button className="button outline-button" type="button" disabled={busy || !text.trim()} onClick={() => void act('reject', {reason: text})}>Reject</button>}
            </div>
          </form>
          {app.status === 'approved' && can('admissions.enrol') && <p className="muted">Enrolment completes automatically when required invoices are settled; staff can also enrol manually via the API once policy is approved.</p>}
        </section>
        <aside className="panel" aria-label="History"><h2 className="card-title">History</h2>
          <ol className="history">{app.history.map((h, i) => <li key={i}><strong>{label(h.kind)}</strong><br/><span className="muted">{formatDate(h.at)}</span>{h.message && <p>{h.message}</p>}</li>)}</ol>
        </aside>
      </div>
    </Main>
  );
}

type Revenue = {from: string; to: string; gross_minor: number; refunds_minor: number; net_minor: number};
type Problem = {type: string; invoice?: string; payment?: string; note?: string};
export function FinanceHome() {
  const {can} = useAuth();
  const [invoices, setInvoices] = useState<Page<Invoice> | null>(null);
  const [revenue, setRevenue] = useState<Revenue | null>(null);
  const [problems, setProblems] = useState<Problem[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    get<Page<Invoice>>('/finance/invoices').then(setInvoices).catch(setError);
    if (can('finance.reports')) {
      get<Revenue>('/finance/reports/revenue').then(setRevenue).catch(setError);
      get<Problem[]>('/finance/reports/reconciliation').then(setProblems).catch(setError);
    }
  }, [can]);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/portal">Staff / Finance</Link>
      <h1 className="page-title">Finance</h1>
      <p className="notice">Test mode: payments are processed with Paystack test credentials only.</p>
      <ErrorNote error={error instanceof ApiError && error.status === 403 ? null : error}/>
      {revenue && <section className="panel"><h2 className="card-title">Revenue, last 30 days</h2><p>Gross {formatMoney(revenue.gross_minor)} · refunds {formatMoney(revenue.refunds_minor)} · net {formatMoney(revenue.net_minor)}</p></section>}
      {problems && <section><h2 className="card-title">Reconciliation</h2>{problems.length === 0 ? <p>No discrepancies found.</p> : <ul className="plain-list">{problems.map((p, i) => <li key={i}>{label(p.type)} — {p.invoice ?? p.payment}{p.note ? ` (${p.note})` : ''}</li>)}</ul>}</section>}
      <h2 className="card-title">Invoices</h2>
      {invoices && invoices.results.length === 0 && <p>No invoices yet.</p>}
      {invoices && invoices.results.length > 0 && (
        <div className="table-wrap"><table className="data-table">
          <caption className="sr-only">Invoices</caption>
          <thead><tr><th scope="col">Invoice</th><th scope="col">Status</th><th scope="col" className="num">Total</th><th scope="col" className="num">Outstanding</th></tr></thead>
          <tbody>{invoices.results.map(i => <tr key={i.number}><th scope="row">{i.number}</th><td>{label(i.status)}</td><td className="num">{formatMoney(i.total_minor, i.currency)}</td><td className="num">{formatMoney(i.outstanding_minor, i.currency)}</td></tr>)}</tbody>
        </table></div>
      )}
    </Main>
  );
}
