import {useCallback, useEffect, useState, type FormEvent} from 'react';
import {ErrorNote, Field} from '../../components/Form';
import {Main} from '../../components/Main';
import {ApiError, get, patch, post, put, type Application, type Profile, type PublicProgramme} from '../../lib/api';
import {formatDate, label} from '../../lib/format';
import {Link, useRouter} from '../../lib/router';
import {programmes as staticProgrammes} from '../../programmes';

function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const reload = useCallback(() => { get<T>(path).then(setData).catch(setError); }, [path]);
  useEffect(() => { reload(); }, [reload]);
  return {data, error, reload, setData};
}

const STATUS_TEXT: Record<string, string> = {
  draft: 'Draft — not yet submitted', submitted: 'Submitted — awaiting review', under_review: 'Under review', info_requested: 'We need more information from you',
  placement_pending: 'Placement assessment pending', approved: 'Approved', rejected: 'Not approved', withdrawn: 'Withdrawn', enrolled: 'Enrolled',
};
export const StatusBadge = ({status}: {status: string}) => <span className={`badge badge-${status}`}>{STATUS_TEXT[status] ?? label(status)}</span>;

export function ApplicantHome() {
  const {data, error} = useLoad<Application[]>('/admissions/applications');
  return (
    <Main className="shell section">
      <h1 className="page-title">Your applications</h1>
      <p className="page-intro">Prepare, submit and follow your applications here. <Link href="/apply/profile">Your details</Link></p>
      <ErrorNote error={error}/>
      {data && data.length === 0 && <p>You have not started an application yet.</p>}
      <div className="grid two">
        {data?.map(a => (
          <article key={a.reference} className="panel">
            <h2 className="card-title">{a.programme.name}</h2>
            <p><StatusBadge status={a.status}/></p>
            <p className="muted">Reference {a.reference}{a.submitted_at ? ` · submitted ${formatDate(a.submitted_at)}` : ''}</p>
            <Link className="button" href={`/apply/${a.reference}`}>Open</Link>
          </article>
        ))}
      </div>
      <p><Link className="button" href="/apply/new">Start an application</Link> <Link href="/portal/invoices">Invoices and payments</Link></p>
    </Main>
  );
}

export function ProfilePage() {
  const {data, error, setData} = useLoad<Profile>('/admissions/profile');
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<unknown>(null);
  if (!data) return <Main className="shell section"><ErrorNote error={error}/><p className="loading">Loading…</p></Main>;
  const fields = saveError instanceof ApiError ? saveError.fields : {};
  const set = (key: keyof Profile, value: string | boolean) => { setData({...data, [key]: value}); setSaved(false); };
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setSaveError(null);
    try { setData(await put<Profile>('/admissions/profile', data)); setSaved(true); } catch (e) { setSaveError(e); }
  };
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/apply">Applications / Your details</Link>
      <h1 className="page-title">Your details</h1>
      <p className="page-intro">We collect only what admissions needs. Do not enter identity-document numbers.</p>
      <form className="panel form-narrow" onSubmit={submit} noValidate>
        <Field label="Phone or WhatsApp number" error={fields.phone}>{p => <input {...p} type="tel" autoComplete="tel" value={data.phone} onChange={e => set('phone', e.target.value)}/>}</Field>
        <Field label="Country" error={fields.country}>{p => <input {...p} autoComplete="country-name" value={data.country} onChange={e => set('country', e.target.value)}/>}</Field>
        <Field label="City" error={fields.city}>{p => <input {...p} autoComplete="address-level2" value={data.city} onChange={e => set('city', e.target.value)}/>}</Field>
        <label className="check"><input type="checkbox" checked={data.is_minor} onChange={e => set('is_minor', e.target.checked)}/> The student is under 18</label>
        {data.is_minor && <>
          <p className="muted">Guardian details are required for students under 18.</p>
          <Field label="Guardian name" error={fields.guardian_name}>{p => <input {...p} value={data.guardian_name} onChange={e => set('guardian_name', e.target.value)}/>}</Field>
          <Field label="Relationship to student" error={fields.guardian_relationship}>{p => <input {...p} value={data.guardian_relationship} onChange={e => set('guardian_relationship', e.target.value)}/>}</Field>
          <Field label="Guardian phone" error={fields.guardian_phone}>{p => <input {...p} type="tel" value={data.guardian_phone} onChange={e => set('guardian_phone', e.target.value)}/>}</Field>
          <Field label="Guardian email" error={fields.guardian_email}>{p => <input {...p} type="email" value={data.guardian_email} onChange={e => set('guardian_email', e.target.value)}/>}</Field>
        </>}
        <ErrorNote error={saveError && !Object.keys(fields).length ? saveError : null}/>
        {saved && <p role="status" className="form-ok">Saved.</p>}
        <button className="button" type="submit">Save details</button>
      </form>
    </Main>
  );
}

export function NewApplication() {
  const {navigate} = useRouter();
  const {data: live, error: loadError} = useLoad<PublicProgramme[]>('/public/programmes');
  const [slug, setSlug] = useState('');
  const [mode, setMode] = useState('');
  const [arrangement, setArrangement] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const open = live?.filter(p => p.admissions_open) ?? [];
  const chosen = open.find(p => p.slug === slug);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!chosen || busy) return;
    setBusy(true); setError(null);
    try {
      const app = await post<Application>('/admissions/applications', {programme: chosen.slug, delivery_mode: mode || chosen.delivery_modes[0]?.slug, teaching_arrangement: arrangement || chosen.teaching_arrangements[0]?.slug});
      navigate(`/apply/${app.reference}`);
    } catch (e) { setError(e); setBusy(false); }
  };
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/apply">Applications / New</Link>
      <h1 className="page-title">Start an application</h1>
      <ErrorNote error={loadError}/>
      {live && open.length === 0 && (
        <div className="panel" role="status">
          <h2 className="card-title">Online applications are not open yet</h2>
          <p>Admissions has not opened online registration. To discuss availability, please <Link href="/contact">contact admissions</Link>.</p>
          {staticProgrammes.length > 0 && <p><Link href="/programmes">Browse programmes</Link></p>}
        </div>
      )}
      {open.length > 0 && (
        <form className="panel form-narrow" onSubmit={submit}>
          <Field label="Programme">{p => <select {...p} required value={slug} onChange={e => { setSlug(e.target.value); setMode(''); setArrangement(''); }}><option value="">Choose a programme</option>{open.map(x => <option key={x.slug} value={x.slug}>{x.name}</option>)}</select>}</Field>
          {chosen && <>
            <Field label="Delivery">{p => <select {...p} value={mode || chosen.delivery_modes[0]?.slug} onChange={e => setMode(e.target.value)}>{chosen.delivery_modes.map(m => <option key={m.slug} value={m.slug}>{m.name}</option>)}</select>}</Field>
            <Field label="Class arrangement">{p => <select {...p} value={arrangement || chosen.teaching_arrangements[0]?.slug} onChange={e => setArrangement(e.target.value)}>{chosen.teaching_arrangements.map(m => <option key={m.slug} value={m.slug}>{m.name}</option>)}</select>}</Field>
          </>}
          <ErrorNote error={error}/>
          <button className="button" type="submit" disabled={!chosen || busy}>{busy ? 'Creating…' : 'Create draft'}</button>
        </form>
      )}
    </Main>
  );
}

export function ApplicationPage({reference}: {reference: string}) {
  const {data, error, setData} = useLoad<Application>(`/admissions/applications/${encodeURIComponent(reference)}`);
  const [actionError, setActionError] = useState<unknown>(null);
  const [reply, setReply] = useState('');
  const [busy, setBusy] = useState(false);
  if (!data) return <Main className="shell section"><Link className="breadcrumb" href="/apply">Applications</Link>{error ? <><h1 className="page-title">Application not found</h1><ErrorNote error={error}/></> : <p className="loading">Loading…</p>}</Main>;
  const act = async (fn: () => Promise<Application>) => {
    if (busy) return;
    setBusy(true); setActionError(null);
    try { setData(await fn()); } catch (e) { setActionError(e); } finally { setBusy(false); }
  };
  const base = `/admissions/applications/${encodeURIComponent(reference)}`;
  const isDraft = data.status === 'draft';
  const fields = actionError instanceof ApiError ? actionError.fields : {};
  const canWithdraw = ['draft', 'submitted', 'under_review', 'info_requested', 'placement_pending', 'approved'].includes(data.status);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/apply">Applications / {data.reference}</Link>
      <h1 className="page-title">{data.programme.name}</h1>
      <p><StatusBadge status={data.status}/></p>
      {data.decision_reason && <p className="notice">{data.decision_reason}</p>}
      {data.status === 'approved' && <p className="notice" role="status">Your application is approved. Enrolment is completed once any required invoice is settled. <Link href="/portal/invoices">View invoices</Link></p>}
      {data.status === 'enrolled' && <p className="notice" role="status">You are enrolled{data.assigned_cohort ? ` in cohort ${data.assigned_cohort}` : ''}.</p>}
      <div className="detail-layout">
        <section className="panel">
          {isDraft ? (
            <form onSubmit={e => { e.preventDefault(); void act(() => patch<Application>(base, {motivation: data.motivation, prior_learning: data.prior_learning})); }}>
              <Field label="Why do you want to study this programme?" error={fields.motivation}>{p => <textarea {...p} rows={4} maxLength={2000} value={data.motivation} onChange={e => setData({...data, motivation: e.target.value})}/>}</Field>
              <Field label="Previous learning (optional)" error={fields.prior_learning}>{p => <textarea {...p} rows={4} maxLength={2000} value={data.prior_learning} onChange={e => setData({...data, prior_learning: e.target.value})}/>}</Field>
              <button className="button" type="submit" disabled={busy}>Save draft</button>
            </form>
          ) : (
            <dl className="facts-list"><dt>Motivation</dt><dd>{data.motivation || '—'}</dd><dt>Previous learning</dt><dd>{data.prior_learning || '—'}</dd></dl>
          )}
          {isDraft && <p><button className="button" type="button" disabled={busy} onClick={() => void act(() => post<Application>(`${base}/submit`))}>Submit application</button></p>}
          {data.status === 'info_requested' && data.open_information_request && (
            <form onSubmit={e => { e.preventDefault(); void act(() => post<Application>(`${base}/respond`, {response: reply})).then(() => setReply('')); }}>
              <h2 className="card-title">Information requested</h2>
              <p>{data.open_information_request.message}</p>
              <Field label="Your reply">{p => <textarea {...p} rows={4} maxLength={2000} required value={reply} onChange={e => setReply(e.target.value)}/>}</Field>
              <button className="button" type="submit" disabled={busy || !reply.trim()}>Send reply</button>
            </form>
          )}
          <ErrorNote error={actionError && !Object.keys(fields).length ? actionError : null}/>
          {canWithdraw && <p><button className="button outline-button" type="button" disabled={busy} onClick={() => { if (window.confirm('Withdraw this application?')) void act(() => post<Application>(`${base}/withdraw`)); }}>Withdraw application</button></p>}
        </section>
        <aside className="panel" aria-label="History">
          <h2 className="card-title">History</h2>
          <ol className="history">{data.history.map((h, i) => <li key={i}><strong>{label(h.kind)}</strong><br/><span className="muted">{formatDate(h.at)}</span>{h.message && <p>{h.message}</p>}</li>)}</ol>
        </aside>
      </div>
    </Main>
  );
}
