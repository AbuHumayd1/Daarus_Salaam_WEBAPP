import {Link} from '../lib/router';
import {programmes, slugs} from '../programmes';

export function ProgrammeCard({entry}: {entry: string[]}) {
  const [tag, name, sub, desc, mode] = entry;
  const slug = slugs[programmes.findIndex(p => p[1] === name)];
  return (
    <article className="programme panel">
      <p className="eyebrow">{tag}</p>
      <h3>{name}</h3>
      <strong>{sub}</strong>
      <p>{desc}</p>
      <div className="mode">{mode}</div>
      <Link href={'/programmes/' + slug}>Explore programme →</Link>
    </article>
  );
}
