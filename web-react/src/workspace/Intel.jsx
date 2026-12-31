import { useState } from 'react';
import { Button, Field, FormError } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { ListView, useAction, useList } from '../lib/useList.jsx';
import { LoadState, useResource } from './Inspectors.jsx';
import { Price } from './Lots.jsx';
import { PageHead } from './Workspace.jsx';

/** Buyer: the subscription and, while it is paid, the market data. */
export function Intel() {
  const { t } = usePrefs();
  const plan = useResource('/subscription');
  const usable = ['active', 'ending'].includes(plan.data?.status);
  return (
    <>
      <PageHead title="intel" />
      <LoadState resource={plan} />
      {usable && <MarketData />}
      {plan.data && <Plan plan={plan.data} onChange={plan.set} onFailure={plan.load} />}
      <p className="muted">{t('marketFixture')}</p>
    </>
  );
}

function Plan({ plan, onChange, onFailure }) {
  const { t, money, day } = usePrefs();
  const { call } = useAuth();
  const [failed, setFailed] = useState(false);
  const action = useAction();
  const send = (path, method, data) => action.run(async () => {
    setFailed(false);
    try {
      onChange(await call(path, { method, data }));
    } catch (error) {
      if (['stateConflict', 'priceChanged'].includes(error.key)) onFailure();
      throw error;
    }
    setFailed(data.outcome === 'failure');
  });
  const pay = outcome => send('/subscription/payment', 'POST', { outcome, price_cents: plan.price_cents });
  const { status } = plan;
  const due = status === 'none' || status === 'expired';
  return (
    <div className="panel"><h2>{t('subscription')}</h2>
      <p>{t(`plan_${status}`)}{plan.until && <> <strong>{day(plan.until)}</strong></>}</p>
      {due && <div className="callout"><div className="metric">{money(plan.price_cents)} <small>/ {t('thirtyDays')}</small></div><p>{t('planText')}</p><p>{t('payNote')}</p>
        <div className="row"><Button primary disabled={action.busy} onClick={() => pay('success')}>{t('pay')}</Button><Button disabled={action.busy} onClick={() => pay('failure')}>{t('failPay')}</Button></div>
      </div>}
      {failed && <div className="form-error" role="alert">{t('planPaymentFailed')}</div>}
      {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
      {(status === 'active' || status === 'expired') && <p><Button danger disabled={action.busy} onClick={() => window.confirm(t('planCancelConfirm')) && send('/subscription/renewal', 'PUT', { renews: false })}>{t('cancelSubscription')}</Button></p>}
      {status === 'ending' && <p><Button disabled={action.busy} onClick={() => send('/subscription/renewal', 'PUT', { renews: true })}>{t('planResume')}</Button></p>}
    </div>
  );
}

function MarketData() {
  const intel = useResource('/intel');
  return <><LoadState resource={intel} /><div className="grid">{intel.data?.map(item => <Metal key={item.metal} item={item} />)}</div></>;
}

function Metal({ item }) {
  const { t, metal, money, day, number } = usePrefs();
  const [latest, previous] = item.history;
  const change = previous && (latest.price_cents / previous.price_cents - 1) * 100;
  return (
    <article className="card"><span className="chip">HS {item.hs}</span><h2 className="card-title">{metal(item.metal)}</h2>
      <strong>{t('referencePrice')}</strong>
      {latest ? <>
        <Price cents={latest.price_cents} />
        {previous && <p>{change > 0 ? '+' : ''}{number(Math.round(change * 10) / 10)} % {t('sinceDate')} {day(previous.observed_on)}</p>}
        <p className="muted">{day(latest.observed_on)} · {latest.source}</p>
        {previous && <details><summary>{t('earlierPrices')}</summary><table><tbody>{item.history.slice(1).map(p => <tr key={p.id}><td>{day(p.observed_on)}</td><td>{money(p.price_cents)}<br /><small className="muted">{p.source}</small></td></tr>)}</tbody></table></details>}
      </> : <p>{t('noReference')}</p>}
      <p><strong>{t('askingNow')}</strong></p>
      {item.asking ? <dl className="facts">{[['lowest', item.asking.low], ['middle', item.asking.median], ['highest', item.asking.high]].map(([k, cents]) => <div key={k}><dt>{t(k)}</dt><dd>{money(cents)}</dd></div>)}<div><dt>{t('publishedLots')}</dt><dd>{item.asking.lots}</dd></div></dl> : <p>{t('noLotsNow')}</p>}
    </article>
  );
}

/** Administrator: the reference prices behind the page above. */
export function MarketPrices() {
  const { t, day, metal, metals, number } = usePrefs();
  const { call } = useAuth();
  const list = useList('/admin/market-prices', {});
  const action = useAction(list.reload);
  const [saved, setSaved] = useState(false);
  const form = useForm(async (data, element) => {
    setSaved(false);
    await call('/admin/market-prices', { method: 'POST', data: { ...data, price_cents: Math.round(Number(data.price_cents) * 100) } });
    element.elements.price_cents.value = ''; // Date and source usually stay the same for the next metal.
    setSaved(true);
    list.reload();
  });
  return (
    <>
      <PageHead title="marketPrices" />
      <div className="panel"><h2>{t('addPrice')}</h2><p className="muted">{t('addPriceText')}</p>
        <form className="form-grid" onSubmit={form.onSubmit}>
          <Field form={form} name="metal" label={t('metal')} as="select">{metals.map(m => <option key={m.code} value={m.code}>{metal(m.code)}</option>)}</Field>
          <Field form={form} name="price_cents" label={t('priceEur')} type="number" min="0.01" max="1000000" step="0.01" />
          <Field form={form} name="observed_on" label={t('onDate')} type="date" />
          <Field form={form} name="source" label={t('source')} hint={t('sourceHint')} minLength={3} maxLength={200} />
          <FormError form={form} />
          <div className="wide row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button><span role="status">{saved && t('success')}</span></div>
        </form>
      </div>
      {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
      <ListView list={list}>{items => (
        <div className="table-wrap"><table>
          <thead><tr>{['onDate', 'metal', 'priceEur', 'source', 'actions'].map(k => <th key={k}>{t(k)}</th>)}</tr></thead>
          <tbody>{items.map(p => <tr key={p.id}><td>{day(p.observed_on)}</td><td>{metal(p.metal)}</td><td>{number(p.price_cents / 100)}</td><td>{p.source}</td>
            <td><Button danger disabled={action.busy} onClick={() => window.confirm(t('removePriceConfirm')) && action.run(() => call(`/admin/market-prices/${p.id}`, { method: 'DELETE' }))}>{t('remove')}</Button></td></tr>)}</tbody>
        </table></div>
      )}</ListView>
    </>
  );
}
