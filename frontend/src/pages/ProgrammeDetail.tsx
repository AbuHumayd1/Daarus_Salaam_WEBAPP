import {Main} from '../components/Main';
import {Link} from '../lib/router';
import {programmeResources, programmeTopics, programmes, slugs} from '../programmes';

function ProgrammeMedia({slug, name}: {slug: string; name: string}) {
  const resource = programmeResources[slug] || {};
  return (
    <section className="programme-media" aria-label="Programme resources">
      <div className="intro-media">
        <h2>Programme introduction</h2>
        {resource.videoUrl
          ? <video controls playsInline preload="metadata" poster={resource.posterUrl} aria-label={name + ' introduction'} src={resource.videoUrl}>{resource.captionsUrl && <track kind="captions" src={resource.captionsUrl} srcLang="en" label="English"/>}Your browser does not support video playback.</video>
          : <div className="media-pending"><svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true" focusable="false"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/></svg><strong>Introduction video not yet available</strong><p>Meet your instructor and learn about the curriculum, duration and learning outcomes when the recording is published.</p></div>}
      </div>
      <div className="resource-row">
        <div><h3>Programme syllabus</h3><p>Curriculum, academic progression and learning outcomes.</p></div>
        {resource.syllabusUrl ? <a className="button" href={resource.syllabusUrl} download>Download syllabus (PDF)</a> : <span className="resource-status">Not yet published</span>}
      </div>
      <div className="resource-row"><div><h3>Programme duration</h3><p>{resource.duration || 'Confirm duration with admissions.'}</p></div></div>
    </section>
  );
}

export default function ProgrammeDetail({slug}: {slug: string}) {
  const index = slugs.indexOf(slug);
  const [tag, name, sub, desc, mode] = programmes[index];
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/programmes">All Programmes / {name}</Link>
      <p className="eyebrow">{tag}</p>
      <h1 className="page-title">{name}</h1>
      <p className="page-intro">{desc}</p>
      <ProgrammeMedia slug={slug} name={name}/>
      <div className="detail-layout">
        <article className="panel">
          <h2>What you will study</h2>
          <ul className="curriculum">{programmeTopics[index].map(t => <li key={t}>{t}</li>)}</ul>
          <h3>Academic pathway</h3>
          <p className="pathway">{sub}</p>
        </article>
        <aside className="panel" aria-label="Learning arrangements and enquiries">
          <h3>Learning arrangements</h3>
          <p>{mode}</p>
          <h3>Tuition & placement</h3>
          <p>Contact admissions to confirm current fees, availability and placement.</p>
          <Link className="button" href={'/admissions?programme=' + slug}>Enquire about this programme</Link>
          <p>Online registration is not yet available.</p>
        </aside>
      </div>
    </Main>
  );
}
