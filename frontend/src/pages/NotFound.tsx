import {Main} from '../components/Main';
import {Link, useLocation} from '../lib/router';

export default function NotFound({heading = 'Page not found', message}: {heading?: string; message?: string}) {
  const {pathname} = useLocation();
  return (
    <Main className="shell section support-page not-found">
      <p className="eyebrow">Error 404</p>
      <h1 className="page-title">{heading}</h1>
      <p className="page-intro">{message ?? 'The page you are looking for does not exist or may have moved.'}</p>
      <p className="not-found-path"><code>{pathname}</code></p>
      <div className="actions"><Link className="button" href="/">Return home</Link><Link className="button outline-dark" href="/programmes">View programmes</Link><Link className="button outline-dark" href="/contact">Contact the institute</Link></div>
    </Main>
  );
}
