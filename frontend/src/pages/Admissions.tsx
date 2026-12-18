import {useState} from 'react';
import {Main} from '../components/Main';
import {Link, useLocation} from '../lib/router';
import {whatsappLink} from '../lib/site';
import {programmes, slugs} from '../programmes';

export default function Admissions() {
  const {search} = useLocation();
  const initial = slugs.indexOf(new URLSearchParams(search).get('programme') || '');
  const [index, setIndex] = useState(initial >= 0 ? initial : 0);
  const [arrangement, setArrangement] = useState('Not decided');
  const [delivery, setDelivery] = useState('Not decided');
  const [ready, setReady] = useState(false);
  const name = programmes[index][1];
  const effectiveDelivery = index === 0 ? 'Live' : delivery;
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/">Home / Admissions</Link>
      <h1 className="page-title">Admissions</h1>
      <p className="page-intro">Choose your learning pathway and prepare an admission enquiry. Formal online registration will open when the enrolment system is available.</p>
      <div className="detail-layout">
        <form className="panel admission-form" onSubmit={e => { e.preventDefault(); setReady(true); }}>
          <h2>Choose your programme</h2>
          <label htmlFor="programme">Programme</label>
          <select id="programme" value={index} onChange={e => { setIndex(Number(e.target.value)); setArrangement('Not decided'); setDelivery('Not decided'); setReady(false); }}>{programmes.map((p, i) => <option key={p[1]} value={i}>{p[1]}</option>)}</select>
          <p>{programmes[index][3]}</p>
          <label htmlFor="arrangement">Preferred class arrangement</label>
          <select id="arrangement" value={arrangement} onChange={e => { setArrangement(e.target.value); setReady(false); }}><option>Not decided</option><option>Group</option><option>Private</option></select>
          <label htmlFor="delivery">Preferred delivery</label>
          <select id="delivery" value={effectiveDelivery} disabled={index === 0} aria-describedby={index === 0 ? 'delivery-note' : undefined} onChange={e => { setDelivery(e.target.value); setReady(false); }}>{(index === 0 ? ['Live'] : ['Not decided', 'Live', 'Recorded where available']).map(v => <option key={v}>{v}</option>)}</select>
          {index === 0 && <p id="delivery-note">Beginner Arabic is delivered live only.</p>}
          <p>Preferences are subject to programme availability and confirmation by admissions.</p>
          <button className="button" type="submit">Review enquiry</button>
          {ready && <div className="pathway" role="status"><h3>Your enquiry</h3><p>{name} · {arrangement} · {effectiveDelivery}</p><a className="button" href={whatsappLink('Assalamu alaykum. I would like to enquire about ' + name + '. Preferred arrangement: ' + arrangement + '. Delivery: ' + effectiveDelivery + '.')}>Send enquiry on WhatsApp</a></div>}
        </form>
        <aside className="panel" aria-label="What happens next">
          <h3>What happens next?</h3>
          <ol><li>Choose your programme.</li><li>Discuss availability, fees and placement with admissions.</li><li>Complete registration when instructed.</li></ol>
          <p>No payment or personal information is collected on this page.</p>
        </aside>
      </div>
    </Main>
  );
}
