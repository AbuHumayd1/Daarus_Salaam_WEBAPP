import {Heading} from '../components/Heading';
import {Main} from '../components/Main';
import {ProgrammeCard} from '../components/ProgrammeCard';
import {Link} from '../lib/router';
import {programmes} from '../programmes';

export default function Programmes() {
  return (
    <Main className="section shell">
      <Heading as="h1" eyebrow="Academic pathways" title="All Programmes">Explore our available programmes.</Heading>
      <h2 className="sr-only">Available programmes</h2>
      {programmes.length === 0
        ? <p className="notice">Programmes will be listed here when they are published. Contact admissions for current availability.</p>
        : <div className="grid programme-grid">{programmes.map(entry => <ProgrammeCard key={entry[1]} entry={entry}/>)}</div>}
      <div className="actions"><Link className="button" href="/#admissions">Contact Admissions</Link></div>
    </Main>
  );
}
