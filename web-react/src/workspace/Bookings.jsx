import { useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Button, ExportLinks, Field, FormError } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { ListView, useAction, useList } from '../lib/useList.jsx';
import { LoadState, useResource } from './Inspectors.jsx';
import { ReportForm, ReportView } from './Report.jsx';
import { PageHead } from './Workspace.jsx';

const FILTERS = ['all', 'waiting', 'open', 'submitted', 'cancelled'];
const FILTER_LABEL = { waiting: 'yourTurn', open: 'openOnes' };
const localDate = days => {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return new Intl.DateTimeFormat('sv-SE').format(date); // YYYY-MM-DD in local time
};

export function Bookings({ reports = false }) {
  const { t, metal, day, number } = usePrefs();
  const [params] = useSearchParams();
  const wanted = params.get('status');
  const list = useList('/bookings', { status: reports ? 'submitted' : FILTERS.includes(wanted) ? wanted : 'all' });
  return (
    <>
      <PageHead title={reports ? 'reports' : 'bookings'}><ExportLinks name="inspections" /></PageHead>
      <div className="toolbar listing-toolbar">
        {!reports && <select aria-label={t('status')} value={list.filter.status} onChange={e => list.setFilter({ status: e.target.value })}>
          {FILTERS.map(f => <option key={f} value={f}>{t(FILTER_LABEL[f] || f)}</option>)}
        </select>}
        <Button onClick={list.reload}>{t('refresh')}</Button>
      </div>
      <ListView list={list}>{items => <div className="grid">{items.map(b => (
        <article className="card" key={b.id}>
          <span className="chip">{t(b.status)}</span>
          <h2 className="card-title">{b.lot.grade}</h2>
          <p>{metal(b.lot.metal)} · {number(b.lot.quantity_kg / 1000)} t</p>
          <p><strong>{t('visitDate')}:</strong> {day(b.visit_date)}<br /><strong>{t('site')}:</strong> {b.site}</p>
          <p>{t('buyer')}: {b.buyer}<br />{t('seller')}: {b.seller}{b.inspector && <><br />{t('inspector')}: {b.inspector}</>}</p>
          <div className="row"><Link className="button" to={`/app/bookings/${b.id}`}>{t('view')}</Link></div>
        </article>
      ))}</div>}</ListView>
    </>
  );
}

export function BookInspection() {
  const { lotId } = useParams();
  const { t, fees, metal, money, number } = usePrefs();
  const { call } = useAuth();
  const navigate = useNavigate();
  const lot = useResource(`/lots/${lotId}`);
  const form = useForm(async data => {
    const booking = await call(`/lots/${lotId}/bookings`, { method: 'POST', data });
    navigate(`/app/bookings/${booking.id}`, { replace: true });
  });
  return (
    <>
      <PageHead title="book"><Link className="button" to="/app/bookings">{t('bookings')}</Link></PageHead>
      <LoadState resource={lot} />
      {lot.data && (
        <div className="panel">
          <h2>{lot.data.grade}</h2>
          <p>{metal(lot.data.metal)} · HS {lot.data.hs} · {number(lot.data.quantity_kg / 1000)} t · {lot.data.city}</p>
          <div className="callout"><strong>{money(fees?.inspection_fee_cents)} / {t('visit')}</strong><p>{t('bookingNote')}</p></div>
          <form className="form-grid" onSubmit={form.onSubmit}>
            <Field form={form} name="site" label={t('site')} maxLength={200} defaultValue={lot.data.city} />
            <Field form={form} name="visit_date" label={t('visitDate')} type="date" min={localDate(0)} max={localDate(365)} />
            <Field form={form} name="scope" label={t('scope')} hint={t('scopeHint')} as="textarea" wide rows={4} maxLength={1500} defaultValue={lot.data.spec} />
            <FormError form={form}>{form.error === 'bookingUnpaid' && <> <Link to="/app/bookings?status=waiting">{t('view')}</Link></>}</FormError>
            <div className="wide"><Button type="submit" primary disabled={form.busy}>{t('book')}</Button></div>
          </form>
        </div>
      )}
    </>
  );
}

export function BookingDetail() {
  const { id } = useParams();
  const { t } = usePrefs();
  const booking = useResource(`/bookings/${id}`);
  return (
    <>
      <PageHead title="inspection"><Button onClick={booking.load}>{t('refresh')}</Button><Link className="button" to="/app/bookings">{t('bookings')}</Link></PageHead>
      <LoadState resource={booking} />
      {booking.data && <Detail booking={booking.data} onChange={booking.set} reload={booking.load} />}
    </>
  );
}

function Detail({ booking, onChange, reload }) {
  const { t, metal, day, number, money } = usePrefs();
  const { call } = useAuth();
  const [revision, setRevision] = useState(0);
  const action = useAction();
  const can = name => booking.actions.includes(name);
  const send = (path, data) => call(`/bookings/${booking.id}/${path}`, { method: 'POST', data }).then(onChange);
  const { lot, report } = booking;
  const facts = [
    ['status', t(booking.status)], ['visitDate', day(booking.visit_date)], ['site', booking.site], ['scope', booking.scope],
    ['buyer', booking.buyer], ['seller', booking.seller], ['inspector', booking.inspector],
    ['fee', booking.fee_cents && money(booking.fee_cents)]
  ];
  return (
    <>
      <div className="panel">
        <dl className="facts">{facts.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{t(k)}</dt><dd className="preline">{v}</dd></div>)}</dl>
        {booking.decline_reason && <div className="warning"><p><strong>{t('declinedBecause')}:</strong> {booking.decline_reason}</p></div>}
        {action.error && <div className="form-error" role="alert">{t(action.error)} <Button onClick={reload}>{t('refresh')}</Button></div>}
        {can('pay') && (
          <div className="callout"><h2>{t('payTitle')}: {money(booking.fee_cents)}</h2><p>{t('payNote')}</p>
            <div className="row"><Button primary disabled={action.busy} onClick={() => action.run(() => send('payment', { outcome: 'success' }))}>{t('pay')}</Button><Button disabled={action.busy} onClick={() => action.run(() => send('payment', { outcome: 'failure' }))}>{t('failPay')}</Button></div>
          </div>
        )}
        {can('answer') && <Answer send={send} />}
        {can('assign') && <Assign key={booking.status} booking={booking} send={send} />}
        {can('cancel') && <p><Button danger disabled={action.busy} onClick={() => window.confirm(t('cancelConfirm')) && action.run(() => send('cancel'))}>{t('cancelBooking')}</Button></p>}
      </div>
      <div className="panel"><h2>{t('declaredLot')}</h2>
        {booking.lot.photo_id && <img className="photo-preview" src={`/api/photos/${booking.lot.photo_id}`} alt={lot.grade} />}
        <dl className="facts">{[['metal', `${metal(lot.metal)} (HS ${lot.hs})`], ['grade', lot.grade], ['quantity', number(lot.quantity_kg / 1000)], ['spec', lot.spec]].map(([k, v]) => <div key={k}><dt>{t(k)}</dt><dd className="preline">{v}</dd></div>)}</dl>
      </div>
      {can('report') ? <ReportForm key={revision} booking={booking} onChange={onChange} reload={async () => { await reload(); setRevision(r => r + 1); }} />
        : report && <ReportView booking={booking} />}
    </>
  );
}

function Assign({ booking, send }) {
  const { t } = usePrefs();
  const people = useResource(`/bookings/${booking.id}/inspectors`);
  const form = useForm(async data => {
    try {
      await send('assign', data);
    } catch (error) {
      if (error.key === 'inspectorUnavailable') await people.load();
      throw error;
    }
  });
  return (
    <div className="callout"><h2>{t('assign')}</h2>
      <LoadState resource={people} />
      {people.data?.length === 0 && <p>{t('noInspector')}</p>}
      <form className="form-stack" onSubmit={form.onSubmit}>
        {people.data?.length > 0 && <Field form={form} name="inspector_id" label={t('inspector')} as="select">{people.data.map(i => <option key={i.id} value={i.id}>{i.name} · {i.city} · {t('openJobs')}: {i.open_jobs}</option>)}</Field>}
        <FormError form={form} />
        {people.data?.length > 0 && <Button type="submit" primary disabled={form.busy}>{t('assign')}</Button>}
      </form>
    </div>
  );
}

function Answer({ send }) {
  const { t } = usePrefs();
  const form = useForm(data => send('answer', data));
  return (
    <div className="callout"><h2>{t('answerTitle')}</h2>
      <form className="form-stack" onSubmit={form.onSubmit}>
        <Field form={form} name="reason" label={t('declineReason')} required={false} maxLength={500} />
        <FormError form={form} />
        <div className="row"><Button type="submit" name="status" value="accepted" primary disabled={form.busy}>{t('accept')}</Button><Button type="submit" name="status" value="declined" disabled={form.busy}>{t('decline')}</Button></div>
      </form>
    </div>
  );
}
