import {Main} from '../components/Main';
import {Link} from '../lib/router';

const icon = (d: string) => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" aria-hidden="true" focusable="false"><path d={d}/></svg>;
const items: [string, string, string][] = [
  ['M12 3l9 5-9 5-9-5 9-5zm-6 7v6l6 3 6-3v-6', 'Our mission', 'Make traditional Islamic learning accessible through structured online education.'],
  ['M12 3v18M3 12h18M5 5l14 14M19 5L5 19', 'Our vision', 'Support learners in developing sound knowledge, understanding and consistent study.'],
  ['M3 5h7l2 2 2-2h7v14h-7l-2 2-2-2H3zM12 7v14', 'Academic approach', 'Classical Arabic source texts and graduated academic stages where applicable.'],
  ['M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 4v5l3 2', 'Flexible learning', 'Live classes, recorded cohorts and private instruction where available.'],
];

export default function About() {
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/">Home / About</Link>
      <h1 className="page-title">About Daarus Salaam</h1>
      <p className="page-intro">An online Islamic institute bringing structured Qur’an, Arabic and Islamic studies to learners across diverse backgrounds.</p>
      <div className="editorial-grid">{items.map(([d, title, text]) => <article className="editorial-item" key={title}>{icon(d)}<h2>{title}</h2><p>{text}</p></article>)}</div>
      <div className="actions"><Link className="button" href="/programmes">Explore programmes</Link></div>
    </Main>
  );
}
