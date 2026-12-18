import {useEffect, useRef, useState} from 'react';
import {apiConfigured} from '../lib/api';
import {useAuth} from '../lib/auth';
import {Link, useLocation, useRouter} from '../lib/router';
import {Brand} from './Brand';
import {ThemeToggle} from './ThemeToggle';

export const navLinks: [label: string, href: string][] = [
  ['Home', '/'], ['About', '/about'], ['Programmes', '/programmes'], ['Learning Modes', '/#delivery-modes'],
  ['Academic Structure', '/#academic-structure'], ['Contact', '/contact'],
];

export function Navbar() {
  const [open, setOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const {pathname, hash} = useLocation();
  const {user, signOut} = useAuth();
  const {navigate} = useRouter();
  useEffect(() => setOpen(false), [pathname, hash]);
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { setOpen(false); menuButton.current?.focus(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);
  const current = (href: string) => (!href.includes('#') && href === pathname ? 'page' : undefined);
  return (
    <header>
      <div className="nav shell">
        <Link className="brand" href="/"><Brand/></Link>
        <div className="nav-tools">
          <ThemeToggle/>
          <button ref={menuButton} type="button" className="menu" aria-label={open ? 'Close' : 'Menu'} aria-expanded={open} aria-controls="navigation" onClick={() => setOpen(!open)}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true" focusable="false"><path d={open ? 'M6 6l12 12M18 6L6 18' : 'M3 6h18M3 12h18M3 18h18'}/></svg>
          </button>
        </div>
        <nav id="navigation" className={open ? 'open' : ''} aria-label="Main navigation">
          {navLinks.map(([label, href]) => <Link key={href} href={href} aria-current={current(href)}>{label}</Link>)}
          {apiConfigured && (user
            ? <>
                <Link href={user.dashboard} aria-current={current(user.dashboard)}>My portal</Link>
                <button type="button" className="nav-button" onClick={() => { void signOut().then(() => navigate('/')); }}>Sign out</button>
              </>
            : <Link href="/login" aria-current={current('/login')}>Sign in</Link>)}
          <Link className="button" href="/admissions" aria-current={current('/admissions')}>Admissions</Link>
        </nav>
      </div>
    </header>
  );
}
