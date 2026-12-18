import {useEffect, useState} from 'react';
import {ErrorNote} from '../../components/Form';
import {Main} from '../../components/Main';
import {get, post, type Invoice, type Payment, type Receipt} from '../../lib/api';
import {formatDate, formatMoney, label} from '../../lib/format';
import {Link, useLocation} from '../../lib/router';

export function InvoiceList() {
  const [rows, setRows] = useState<Invoice[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { get<Invoice[]>('/finance/my/invoices').then(setRows).catch(setError); }, []);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/apply">Applications / Invoices</Link>
      <h1 className="page-title">Invoices and payments</h1>
      <ErrorNote error={error}/>
      {rows && rows.length === 0 && <p>You have no invoices. An invoice appears here when admissions approves an application that requires a fee.</p>}
      <div className="table-wrap">
        {rows && rows.length > 0 && (
          <table className="data-table">
            <caption className="sr-only">Your invoices</caption>
            <thead><tr><th scope="col">Invoice</th><th scope="col">Status</th><th scope="col">Total</th><th scope="col">Outstanding</th><th scope="col"><span className="sr-only">Open</span></th></tr></thead>
            <tbody>{rows.map(i => <tr key={i.number}><th scope="row">{i.number}</th><td>{label(i.status)}</td><td>{formatMoney(i.total_minor, i.currency)}</td><td>{formatMoney(i.outstanding_minor, i.currency)}</td><td><Link href={`/portal/invoices/${i.number}`}>View</Link></td></tr>)}</tbody>
          </table>
        )}
      </div>
    </Main>
  );
}

export function InvoicePage({number}: {number: string}) {
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { get<Invoice>(`/finance/my/invoices/${encodeURIComponent(number)}`).then(setInvoice).catch(setError); }, [number]);
  if (!invoice) return <Main className="shell section"><Link className="breadcrumb" href="/portal/invoices">Invoices</Link>{error ? <ErrorNote error={error}/> : <p className="loading">Loading…</p>}</Main>;
  const pay = async () => {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      const {authorization_url} = await post<{reference: string; authorization_url: string}>(`/finance/my/invoices/${encodeURIComponent(number)}/pay`);
      // Hand-off to the provider's hosted page; card details never touch this site.
      window.location.assign(authorization_url);
    } catch (e) { setError(e); setBusy(false); }
  };
  const payable = ['issued', 'partially_paid'].includes(invoice.status) && invoice.outstanding_minor > 0;
  const money = (n: number) => formatMoney(n, invoice.currency);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/portal/invoices">Invoices / {invoice.number}</Link>
      <h1 className="page-title">Invoice {invoice.number}</h1>
      <p className="muted">Status: {label(invoice.status)}{invoice.due_date ? ` · due ${formatDate(invoice.due_date)}` : ''}</p>
      <div className="panel table-wrap">
        <table className="data-table">
          <caption className="sr-only">Invoice lines</caption>
          <thead><tr><th scope="col">Description</th><th scope="col" className="num">Amount</th></tr></thead>
          <tbody>
            {invoice.lines?.map((l, i) => <tr key={i}><th scope="row">{l.description}</th><td className="num">{money(l.amount_minor)}</td></tr>)}
            {invoice.adjustments?.map((a, i) => <tr key={`a${i}`}><th scope="row">{label(a.kind)}{a.reason ? ` — ${a.reason}` : ''}</th><td className="num">−{money(a.amount_minor)}</td></tr>)}
          </tbody>
          <tfoot>
            <tr><th scope="row">Total</th><td className="num">{money(invoice.total_minor)}</td></tr>
            <tr><th scope="row">Paid</th><td className="num">{money(invoice.paid_minor)}</td></tr>
            <tr><th scope="row">Outstanding</th><td className="num">{money(invoice.outstanding_minor)}</td></tr>
          </tfoot>
        </table>
      </div>
      <ErrorNote error={error}/>
      {payable && <p><button className="button" type="button" disabled={busy} onClick={pay}>{busy ? 'Opening payment page…' : `Pay ${money(invoice.outstanding_minor)}`}</button></p>}
      {payable && <p className="muted">Payments are processed by Paystack. This site never sees or stores your card details.</p>}
      {invoice.payments && invoice.payments.length > 0 && (
        <section><h2 className="card-title">Payments</h2>
          <ul className="plain-list">{invoice.payments.map(p => <li key={p.reference}>{label(p.status)} · {formatMoney(p.amount_minor, p.currency)} · {p.reference}{p.status === 'success' && <> · <Link href={`/portal/receipts/${p.reference}`}>Receipt</Link></>}</li>)}</ul>
        </section>
      )}
    </Main>
  );
}

/** Paystack returns the browser here with ?reference=. The result shown comes from the server's own verification, never from the URL. */
export function PaymentReturn() {
  const {search} = useLocation();
  const params = new URLSearchParams(search);
  const reference = params.get('reference') || params.get('trxref') || '';
  const [payment, setPayment] = useState<Payment | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    if (!reference) return;
    let cancelled = false;
    post<Payment>(`/finance/my/payments/${encodeURIComponent(reference)}/verify`).then(p => { if (!cancelled) setPayment(p); }).catch(e => { if (!cancelled) setError(e); });
    return () => { cancelled = true; };
  }, [reference]);
  return (
    <Main className="shell section">
      <h1 className="page-title">Payment status</h1>
      {!reference && <p role="alert">No payment reference was supplied. <Link href="/portal/invoices">Return to invoices</Link>.</p>}
      {reference && !payment && !error && <p className="loading" role="status">Confirming your payment with the provider…</p>}
      <ErrorNote error={error}/>
      {payment?.status === 'success' && <p className="notice" role="status">Payment received. <Link href={`/portal/receipts/${payment.reference}`}>View receipt</Link>.</p>}
      {payment && payment.status !== 'success' && <p className="notice" role="status">This payment is currently “{label(payment.status)}”. If you were charged, it will be applied automatically once the provider confirms it; you do not need to pay again.</p>}
      {payment && <p><Link className="button" href={`/portal/invoices/${payment.invoice}`}>Back to invoice</Link></p>}
    </Main>
  );
}

export function ReceiptPage({reference}: {reference: string}) {
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { get<Receipt>(`/finance/my/payments/${encodeURIComponent(reference)}/receipt`).then(setReceipt).catch(setError); }, [reference]);
  return (
    <Main className="shell section">
      <Link className="breadcrumb" href="/portal/invoices">Invoices / Receipt</Link>
      <h1 className="page-title">Receipt</h1>
      <ErrorNote error={error}/>
      {receipt && (
        <div className="panel">
          <dl className="facts-list">
            <dt>Receipt number</dt><dd>{receipt.receipt_number}</dd>
            <dt>Paid by</dt><dd>{receipt.sponsor_name || receipt.payer}</dd>
            <dt>Amount</dt><dd>{formatMoney(receipt.amount_minor, receipt.currency)}</dd>
            <dt>Date</dt><dd>{formatDate(receipt.paid_at)}</dd>
            <dt>Invoice</dt><dd>{receipt.invoice}</dd>
            <dt>Reference</dt><dd>{receipt.reference}</dd>
          </dl>
          <button className="button outline-button no-print" type="button" onClick={() => window.print()}>Print</button>
        </div>
      )}
    </Main>
  );
}
