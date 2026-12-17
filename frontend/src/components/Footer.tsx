import {Link} from '../lib/router';
import {PHONES} from '../lib/site';
import {MOTTO_ARABIC, MOTTO_ENGLISH, MOTTO_REFERENCE} from '../lib/motto';
import {Brand} from './Brand';

const legal: [string, string][] = [['Contact', '/contact'], ['FAQ', '/faq'], ['Policies', '/policies'], ['Privacy', '/privacy'], ['Terms', '/terms']];
const institute: [string, string][] = [['About', '/about'], ['Programmes', '/programmes'], ['Learning Modes', '/#delivery-modes'], ['Academic Structure', '/#academic-structure'], ['Admissions', '/admissions']];

/** Compact footer used on every page except the homepage. */
export function PageFooter() {
  return (
    <footer className="dark page-footer">
      <div className="shell">
        <Link className="brand" href="/"><Brand/></Link>
        <nav className="footer-nav" aria-label="Footer">
          {[['Contact', '/contact'], ['Programmes', '/programmes'], ['Admissions', '/admissions'], ['FAQ', '/faq'], ['Policies', '/policies'], ['Privacy', '/privacy'], ['Terms', '/terms']].map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}
        </nav>
      </div>
    </footer>
  );
}

/** Full footer with the institutional motto, used on the homepage. */
export function HomeFooter() {
  return (
    <footer id="contact" className="dark section">
      <div className="shell">
        <div className="motto">
          <p lang="ar" dir="rtl">{MOTTO_ARABIC}</p>
          <p lang="ar" dir="rtl" className="verse-ref">{MOTTO_REFERENCE}</p>
          <p>{MOTTO_ENGLISH}</p>
        </div>
        <div className="grid three">
          <div className="brand"><Brand/></div>
          <div>
            <h3>The Institute</h3>
            {institute.map(([label, href]) => <p key={href}><Link href={href}>{label}</Link></p>)}
          </div>
          <div>
            <h3>Contact &amp; Admissions</h3>
            {PHONES.map(p => <p key={p.tel}><a href={`tel:${p.tel}`}>{p.compact}</a></p>)}
          </div>
        </div>
        <nav className="footer-links" aria-label="Footer">
          {legal.map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}
        </nav>
        <p className="copyright">© {new Date().getFullYear()} Daarus Salaam Online Islamic Institute.</p>
      </div>
    </footer>
  );
}
