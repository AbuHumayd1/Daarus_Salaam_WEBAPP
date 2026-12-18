import {Heading} from '../components/Heading';
import {Main} from '../components/Main';
import {ProgrammeCard} from '../components/ProgrammeCard';
import {Link} from '../lib/router';
import {whatsappLink} from '../lib/site';
import {programmes} from '../programmes';

const facts = [['Saudi Curriculum Tracks', 'Traditional academic pathway'], ['Live & Recorded Cohorts', 'Flexible learning arrangements'], ['3 Semesters / Year', 'Structured academic calendar'], ['Integrated CBT Exams', 'Planned assessment and progression']];
const pillars = [['Saudi Curriculum', 'Classical Arabic and Islamic sciences.'], ['Graduated Classical Stages', 'Ibtidā’iyyah → Iʿdādiyyah → Thānawiyyah.'], ['Accessibility for Working Life', 'Flexible cohort arrangements for learners with other commitments.']];
const calendar = [['3', 'Semesters every year'], ['2', 'Cohort intakes every year'], ['CBT', 'Integrated examinations planned']];
const steps = ['Choose your programme and track', 'Select your class arrangement', 'Register and complete placement where applicable', 'Begin cohort studies'];

export default function Home() {
  return (
    <Main>
      <section className="hero">
        <div className="shell hero-inner">
          <p className="eyebrow">Daarus Salaam — An online Islamic institute</p>
          <h1>Learn. Understand. <em>Grow.</em></h1>
          <p>Structured online learning in Qur’an, Arabic, and Islamic Studies, bridging traditional scholarship with flexible modern delivery.</p>
          <div className="actions"><a className="button" href="#programmes">Explore Programmes</a><a className="button outline" href="#admissions">Admission Enquiries</a></div>
        </div>
      </section>
      <div className="facts"><div className="shell grid four">{facts.map(([a, b]) => <div key={a}><strong>{a}</strong><small>{b}</small></div>)}</div></div>
      <section id="about" className="shell section about-layout">
        <div>
          <Heading eyebrow="Educational philosophy & Saudi curriculum" title="Traditional Learning. Accessible to More People.">Our mission is to bring traditional Arabic and Islamic education to learners across diverse backgrounds through a structured online madrasah.</Heading>
          <div className="grid three">{pillars.map(([a, b]) => <article className="panel" key={a}><h3>{a}</h3><p>{b}</p></article>)}</div>
        </div>
      </section>
      <section id="programmes" className="section tinted">
        <div className="shell">
          <Heading eyebrow="Academic pathways" title="Our Programmes">Distinct pathways for beginners and learners pursuing formal classical scholarship.</Heading>
          <div className="language">Instruction: English (primary) · Yoruba support where applicable · Classical Arabic source texts</div>
          <div className="grid programme-grid">{programmes.slice(0, 3).map(entry => <ProgrammeCard key={entry[1]} entry={entry}/>)}</div>
          <div className="actions catalogue-action"><Link className="button" href="/programmes">View All Programmes</Link></div>
        </div>
      </section>
      <section id="delivery-modes" className="section dark">
        <div className="shell">
          <Heading eyebrow="Class arrangements & delivery" title="Structured Education. Flexible Access."/>
          <p className="language">Beginner Arabic is conducted exclusively through live classes.</p>
          <div className="grid two">
            <article className="panel"><h3>Live Classes</h3><p>Scheduled interactive classes, direct teacher feedback and structured cohort progression. </p></article>
            <article className="panel"><h3>Recorded Cohorts</h3><p>Flexible study with recorded lessons where available. Beginner Arabic is live only.</p></article>
            <article className="panel"><h3>Private 1-on-1 Instruction</h3><p>Individual teaching and flexible scheduling where available for the selected programme.</p></article>
          </div>
        </div>
      </section>
      <section id="academic-structure" className="section">
        <div className="shell">
          <Heading eyebrow="How the academic year works" title="Academic Calendar & Examination Structure"/>
          <div className="grid three">{calendar.map(([a, b]) => <article className="panel" key={a}><span className="number">{a}</span><h3>{b}</h3></article>)}</div>
        </div>
      </section>
      <section id="admissions" className="section tinted">
        <div className="shell">
          <Heading eyebrow="Admissions & onboarding" title="How It Works"/>
          <div className="grid four">{steps.map((a, i) => <article className="panel" key={a}><p className="eyebrow">Step 0{i + 1}</p><h3>{a}</h3></article>)}</div>
          <p className="notice">Online registration and student login are not yet available. Contact the institute for admission enquiries.</p>
        </div>
      </section>
      <section className="section dark">
        <div className="shell">
          <div className="final-cta">
            <Heading eyebrow="Admissions & future cohorts" title="Begin Your Journey of Islamic Learning">Contact the institute to discuss your programme and class arrangements.</Heading>
            <a className="button" href={whatsappLink()}>Contact Admissions</a>
          </div>
        </div>
      </section>
    </Main>
  );
}
