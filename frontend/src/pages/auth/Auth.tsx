import {useEffect, useState, type FormEvent} from 'react';
import {ErrorNote, Field} from '../../components/Form';
import {Main} from '../../components/Main';
import {ApiError, apiConfigured, post} from '../../lib/api';
import {useAuth} from '../../lib/auth';
import {DEMO} from '../../demo/flag';
import {Link, useLocation, useRouter} from '../../lib/router';

export type AuthKind = 'login' | 'register' | 'forgot' | 'reset' | 'activate' | 'verify';

function Shell({title, intro, children}: {title: string; intro?: string; children: React.ReactNode}) {
  return (
    <Main className="shell section auth-shell">
      <div className="panel auth-card">
        <h1 className="page-title auth-title">{title}</h1>
        {intro && <p className="page-intro">{intro}</p>}
        {!apiConfigured && <p className="notice" role="status">Online accounts are not available in this preview. The public pages are fully browsable.</p>}
        {children}
      </div>
    </Main>
  );
}

/** Where a signed-in user should land: a safe in-app `next` path, otherwise their role dashboard. */
const safeNext = (search: string) => {
  const next = new URLSearchParams(search).get('next');
  return next && next.startsWith('/') && !next.startsWith('//') ? next : null;
};

function useSubmit<T>(action: () => Promise<T>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const run = async (event?: FormEvent) => {
    event?.preventDefault();
    if (busy) return undefined;
    setBusy(true); setError(null);
    try { return await action(); } catch (e) { setError(e); return undefined; } finally { setBusy(false); }
  };
  return {busy, error, run};
}

function Login() {
  const {signIn, user} = useAuth();
  const {navigate} = useRouter();
  const {search} = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const form = useSubmit(async () => {
    const signed = await signIn(email.trim(), password, remember);
    navigate(safeNext(search) ?? signed.dashboard, {replace: true});
  });
  useEffect(() => { if (user) navigate(safeNext(search) ?? user.dashboard, {replace: true}); }, [user, search, navigate]);
  return (
    <Shell title="Sign in" intro="Sign in to continue your application or open your portal.">
      {__DEMO_BUILD__ && DEMO && <p className="notice" role="note">Demonstration: sign in with <code>applicant@demo.test</code>, <code>admissions@demo.test</code>, <code>finance@demo.test</code> or <code>admin@demo.test</code>, password <code>demo-password</code>. Or use the role switcher below.</p>}
      <form onSubmit={form.run} noValidate>
        <Field label="Email address">{p => <input {...p} type="email" autoComplete="username" required value={email} onChange={e => setEmail(e.target.value)}/>}</Field>
        <Field label="Password">{p => <input {...p} type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)}/>}</Field>
        <label className="check"><input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)}/> Keep me signed in on this device</label>
        <ErrorNote error={form.error}/>
        <button className="button" type="submit" disabled={form.busy || !apiConfigured}>{form.busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <p className="auth-links"><Link href="/forgot-password">Forgot your password?</Link> · <Link href="/register">Create an account</Link></p>
    </Shell>
  );
}

function Register() {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [done, setDone] = useState(false);
  const form = useSubmit(async () => { await post('/auth/register', {full_name: fullName.trim(), email: email.trim(), password}, {auth: false}); setDone(true); });
  const fields = form.error instanceof ApiError ? form.error.fields : {};
  if (done) return <Shell title="Check your email"><p role="status">If this address can be registered, we have sent a link to confirm it. Follow the link, then sign in. If nothing arrives within a few minutes, check your spam folder or try again.</p></Shell>;
  return (
    <Shell title="Create an account" intro="An account lets you prepare an application and follow its progress. Applications are reviewed by admissions staff.">
      <form onSubmit={form.run} noValidate>
        <Field label="Full name" error={fields.full_name}>{p => <input {...p} autoComplete="name" required value={fullName} onChange={e => setFullName(e.target.value)}/>}</Field>
        <Field label="Email address" error={fields.email}>{p => <input {...p} type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)}/>}</Field>
        <Field label="Password" hint="At least 12 characters. A long phrase works well." error={fields.password}>{p => <input {...p} type="password" autoComplete="new-password" minLength={12} required value={password} onChange={e => setPassword(e.target.value)}/>}</Field>
        <ErrorNote error={form.error && !Object.keys(fields).length ? form.error : null}/>
        <button className="button" type="submit" disabled={form.busy || !apiConfigured}>{form.busy ? 'Creating…' : 'Create account'}</button>
      </form>
      <p className="auth-links">Already registered? <Link href="/login">Sign in</Link></p>
    </Shell>
  );
}

function Forgot() {
  const [email, setEmail] = useState('');
  const [done, setDone] = useState(false);
  const form = useSubmit(async () => { await post('/auth/password/reset', {email: email.trim()}, {auth: false}); setDone(true); });
  if (done) return <Shell title="Check your email"><p role="status">If an account exists for that address, a password reset link has been sent. The link expires after a short time.</p></Shell>;
  return (
    <Shell title="Reset your password" intro="Enter your email address and we will send a reset link.">
      <form onSubmit={form.run} noValidate>
        <Field label="Email address">{p => <input {...p} type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)}/>}</Field>
        <ErrorNote error={form.error}/>
        <button className="button" type="submit" disabled={form.busy || !apiConfigured}>{form.busy ? 'Sending…' : 'Send reset link'}</button>
      </form>
    </Shell>
  );
}

/** Reset and activation share one form: a one-time token from the emailed link plus a new password. */
function SetPassword({kind}: {kind: 'reset' | 'activate'}) {
  const {search} = useLocation();
  const token = new URLSearchParams(search).get('token') ?? '';
  const [password, setPassword] = useState('');
  const [done, setDone] = useState(false);
  const form = useSubmit(async () => { await post(kind === 'reset' ? '/auth/password/reset/confirm' : '/auth/activate', {token, password}, {auth: false}); setDone(true); });
  const fields = form.error instanceof ApiError ? form.error.fields : {};
  const title = kind === 'reset' ? 'Choose a new password' : 'Activate your account';
  if (done) return <Shell title={title}><p role="status">Your password is set. <Link href="/login">Sign in</Link>.</p></Shell>;
  if (!token) return <Shell title={title}><p role="alert">This link is incomplete. Request a new one from the sign-in page.</p></Shell>;
  return (
    <Shell title={title}>
      <form onSubmit={form.run} noValidate>
        <Field label="New password" hint="At least 12 characters." error={fields.password}>{p => <input {...p} type="password" autoComplete="new-password" minLength={12} required value={password} onChange={e => setPassword(e.target.value)}/>}</Field>
        <ErrorNote error={form.error && !Object.keys(fields).length ? form.error : null}/>
        <button className="button" type="submit" disabled={form.busy || !apiConfigured}>{form.busy ? 'Saving…' : 'Save password'}</button>
      </form>
    </Shell>
  );
}

function VerifyEmail() {
  const {search} = useLocation();
  const token = new URLSearchParams(search).get('token') ?? '';
  const [state, setState] = useState<'working' | 'ok' | 'failed'>(token && apiConfigured ? 'working' : 'failed');
  useEffect(() => {
    if (!token || !apiConfigured) return;
    let cancelled = false;
    post('/auth/verify-email', {token}, {auth: false}).then(() => { if (!cancelled) setState('ok'); }).catch(() => { if (!cancelled) setState('failed'); });
    return () => { cancelled = true; };
  }, [token]);
  return (
    <Shell title="Confirm your email">
      {state === 'working' && <p role="status">Confirming…</p>}
      {state === 'ok' && <p role="status">Your email address is confirmed. <Link href="/login">Sign in</Link>.</p>}
      {state === 'failed' && <p role="alert">This link is invalid or has expired. Sign in to request a new confirmation link.</p>}
    </Shell>
  );
}

export default function Auth({kind}: {kind: AuthKind}) {
  switch (kind) {
    case 'login': return <Login/>;
    case 'register': return <Register/>;
    case 'forgot': return <Forgot/>;
    case 'reset': return <SetPassword kind="reset"/>;
    case 'activate': return <SetPassword kind="activate"/>;
    case 'verify': return <VerifyEmail/>;
  }
}
