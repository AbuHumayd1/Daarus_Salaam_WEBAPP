import {Main} from '../components/Main';
import {Link} from '../lib/router';
import {PHONES, whatsappLink} from '../lib/site';

export type SupportKind = 'contact' | 'faq' | 'policies' | 'privacy' | 'terms';
export const supportTitles: Record<SupportKind, string> = {contact: 'Contact Daarus Salaam', faq: 'Frequently asked questions', policies: 'Academic & admissions policies', privacy: 'Privacy information', terms: 'Website terms of use'};

const faqEntries = [
  ['How do I apply?', 'Choose a programme and prepare an enquiry on the admissions page. Formal online registration is not yet available.'],
  ['Can I study as a complete beginner?', 'Beginner Arabic is designed for learners starting Arabic and is delivered live.'],
  ['Are recorded lessons available?', 'Recorded cohorts may be available for selected programmes. Beginner Arabic is live only.'],
  ['Can I request private lessons?', 'Group and private arrangements depend on programme availability. Confirm your preference with admissions.'],
  ['What language is used?', 'English is the primary language of instruction, with Yoruba support where applicable and classical Arabic source texts.'],
  ['How is the academic year organised?', 'The planned structure is three semesters and two cohort intakes per year. Confirm specific dates and duration with admissions.'],
  ['Where can I find the syllabus and fees?', 'Programme pages provide syllabus downloads when published. Confirm current tuition and placement with admissions.'],
  ['Can I pay or access a student account now?', 'Online payments and student accounts are not yet enabled.'],
];

function Contact() {
  return <>
    <p className="page-intro">Speak with the institute about programmes, placement and learning arrangements.</p>
    <div className="editorial-grid">
      <article className="editorial-item"><h2>Admissions enquiries</h2><p>Discuss your preferred programme and class arrangement.</p><div className="actions"><Link className="button" href="/admissions">Prepare an enquiry</Link><a href={whatsappLink()}>WhatsApp admissions</a></div></article>
      <article className="editorial-item"><h2>Telephone</h2>{PHONES.map(p => <p key={p.tel}><a href={`tel:${p.tel}`}>{p.display}</a></p>)}</article>
    </div>
    <p><Link href="/faq">Read frequently asked questions</Link></p>
  </>;
}

function Faq() {
  return <>
    <p className="page-intro">Find answers before beginning your learning journey.</p>
    <div className="faq-list">{faqEntries.map(([q, a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}</div>
    <div className="actions"><Link className="button" href="/contact">Ask another question</Link></div>
  </>;
}

function Policy({kind}: {kind: 'policies' | 'privacy' | 'terms'}) {
  return <>
    <p className="notice">Pre-launch information. Full institutional policies are pending approval before formal enrolment opens.</p>
    <div className="policy-copy">
      {kind === 'policies' ? <><h2>Admissions and placement</h2><p>Programme availability, placement, tuition and schedules must be confirmed with admissions before enrolment.</p><h2>Learning arrangements</h2><p>Beginner Arabic is live only. Other arrangements depend on the programme and cohort.</p><h2>Academic assessment</h2><p>Integrated examinations are planned. Detailed attendance, assessment, progression and refund policies have not yet been published.</p></>
        : kind === 'privacy' ? <><h2>Public website</h2><p>The admissions enquiry interface does not submit personal details to an institute registration system. Appearance preferences are stored locally in your browser.</p><h2>External services</h2><p>Hosting providers may process technical request information. If you choose WhatsApp or telephone contact, those services have their own privacy practices. Avoid sharing sensitive information in initial enquiries.</p><h2>Future enrolment</h2><p>A complete privacy notice covering student records, retention and rights will be required before registration opens.</p></>
        : <><h2>Information and availability</h2><p>This website provides programme information and admission enquiries. It does not currently confirm enrolment or accept payment.</p><h2>Programme resources</h2><p>Videos and syllabuses are available only when published. Confirm programme details with admissions before making commitments.</p><h2>Further terms</h2><p>Formal enrolment, payment and cancellation terms are pending institutional approval.</p></>}
    </div>
    <p><Link href="/contact">Contact the institute for clarification</Link></p>
  </>;
}

export default function Support({kind}: {kind: SupportKind}) {
  return (
    <Main className="shell section support-page">
      <Link className="breadcrumb" href="/">Home / {supportTitles[kind]}</Link>
      <h1 className="page-title">{supportTitles[kind]}</h1>
      {kind === 'contact' ? <Contact/> : kind === 'faq' ? <Faq/> : <Policy kind={kind}/>}
    </Main>
  );
}
