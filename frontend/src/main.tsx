import {createRoot} from 'react-dom/client';
import './fonts';
import './styles.css';
import {App} from './app/App';
import {DEMO} from './demo/flag';

const start = () => createRoot(document.getElementById('root')!).render(<App/>);
if (__DEMO_BUILD__ && DEMO) void import('./demo/boot').then(m => { m.bootDemo(); start(); });
else start();
