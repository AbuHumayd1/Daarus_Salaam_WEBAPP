import {Main} from '../components/Main';
import {useLocation, useRouter} from '../lib/router';
import {formatMoney} from '../lib/format';
import {completeDemoPayment} from './server';
import {getState} from './store';

/** Stands in for the Paystack hosted page. It collects nothing and moves no money. */
export default function DemoCheckout() {
  const reference = new URLSearchParams(useLocation().search).get('reference') ?? '';
  const {navigate} = useRouter();
  const payment = getState().payments.find(p => p.reference === reference);
  const finish = (outcome: 'success' | 'abandoned') => { completeDemoPayment(reference, outcome); navigate(`/portal/payments/return?reference=${encodeURIComponent(reference)}`); };
  return (
    <Main className="shell section auth-shell">
      <div className="panel auth-card">
        <p className="demo-badge">DEMO CHECKOUT</p>
        <h1 className="page-title auth-title">Demo payment page</h1>
        <p className="notice">This stands in for the Paystack hosted checkout. No card details are requested and no money moves.</p>
        {payment ? <>
          <p>Invoice {payment.invoice} · {formatMoney(payment.amount_minor, payment.currency)}</p>
          <div className="actions-row">
            <button className="button" type="button" onClick={() => finish('success')}>Simulate successful payment</button>
            <button className="button outline-button" type="button" onClick={() => finish('abandoned')}>Simulate abandoned payment</button>
          </div>
        </> : <p role="alert">Unknown demo payment reference.</p>}
      </div>
    </Main>
  );
}
