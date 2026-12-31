import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Field, FormError, Modal, PrefSelect } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { ListView, useList } from '../lib/useList.jsx';
import { CompanyFields, PasswordFields } from '../pages/Account.jsx';
import { Availability } from './Inspectors.jsx';
import { PageHead, useMember } from './Workspace.jsx';
import { YourData } from './YourData.jsx';

const DESK = { buyer: 'buyerDesk', seller: 'sellerDesk', inspector: 'inspectorDesk', admin: 'adminDesk' };

// [label and API key, page]
const STATS = {
  buyer: [['publishedLots', 'lots'], ['saved', 'saved'], ['waitingRequests', 'contacts'], ['yourTurn', 'bookings?status=waiting'], ['openBookings', 'bookings?status=open'], ['reports', 'reports']],
  seller: [['publishedLots', 'lots'], ['drafts', 'lots'], ['waitingRequests', 'contacts'], ['openBookings', 'bookings?status=open'], ['reports', 'reports']],
  inspector: [['yourTurn', 'bookings?status=waiting'], ['reports', 'reports']],
  admin: [['pendingApplications', 'applications'], ['privacy', 'privacy'], ['yourTurn', 'bookings?status=waiting'], ['openBookings', 'bookings?status=open'], ['reports', 'reports']]
};

export function Overview() {
  const user = useMember();
  return <><PageHead title={DESK[user.role]} />{user.approval === 'approved' ? <Summary user={user} /> : <ApplicationStatus user={user} />}</>;
}

function Summary({ user }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const [state, setState] = useState({ data: {} });
  const load = () => call('/overview').then(data => setState({ data }), e => setState({ data: {}, error: e.key }));
  useEffect(() => { load(); }, []);
  return (
    <>
      {state.error && <div className="form-error" role="alert">{t(state.error)} <Button onClick={load}>{t('tryAgain')}</Button></div>}
      <div className="stats">{STATS[user.role].map(([key, path]) => <div className="stat" key={key}><span>{t(key)}</span><b>{state.data[key] ?? '–'}</b><Link to={`/app/${path}`}>{t('view')}</Link></div>)}</div>
      {user.role !== 'admin' && <div className="panel">
        <h2>{t('applicationApprovedTitle')}</h2>
        {user.role === 'seller' && <p><Link className="button primary" to="/app/lots/new">{t('create')}</Link></p>}
        {user.role === 'buyer' && <p><Link className="button primary" to="/app/lots">{t('startSourcing')}</Link></p>}
      </div>}
    </>
  );
}

function ApplicationStatus({ user }) {
  const { t } = usePrefs();
  const { call, setUser } = useAuth();
  const form = useForm(async data => setUser(await call('/account/application', { method: 'PUT', data })));
  if (user.approval === 'pending') return <div className="panel"><h2>{t('applicationPendingTitle')}</h2><p>{t('applicationPendingText')}</p></div>;
  return (
    <>
      <div className="warning"><h2>{t('applicationRejectedTitle')}</h2><p className="preline"><strong>{t('reason')}:</strong> {user.reason}</p></div>
      <div className="panel"><form className="form-grid" onSubmit={form.onSubmit}>
        <CompanyFields form={form} user={user} />
        <FormError form={form} />
        <div className="wide"><Button type="submit" primary disabled={form.busy}>{t('resubmit')}</Button></div>
      </form></div>
    </>
  );
}

export function Applications() {
  const { t, dateTime } = usePrefs();
  const list = useList('/admin/applications', { status: 'pending', q: '' });
  const { filter, setFilter, reload } = list;
  const [review, setReview] = useState(null);

  return (
    <>
      <PageHead title="applications" />
      <div className="toolbar listing-toolbar">
        <input className="search-field" type="search" maxLength={100} aria-label={t('searchPeople')} placeholder={t('searchPeople')} value={filter.q} onChange={e => setFilter({ q: e.target.value })} />
        <select aria-label={t('status')} value={filter.status} onChange={e => setFilter({ status: e.target.value })}>
          {['pending', 'approved', 'rejected', 'all'].map(s => <option key={s} value={s}>{t(s)}</option>)}
        </select>
        <Button onClick={reload}>{t('refresh')}</Button>
      </div>
      <ListView list={list}>{items =>
        <div className="grid">{items.map(item => (
          <article className="card" key={item.id}>
            <span className="chip">{t(item.status)}</span> <span className="muted">{t(item.user.role)}</span>
            <h2 className="card-title">{item.user.company}</h2>
            <p>{item.user.city}, {item.user.country}<br />{item.user.name}<br />{item.user.email}<br />{item.user.phone}</p>
            <p><strong>{t('registration')}:</strong> {item.user.registration}</p>
            <p className="preline">{item.user.details}</p>
            {item.reason && <p className="preline"><strong>{t('reason')}:</strong> {item.reason}</p>}
            <p className="muted">{t('submittedOn')}: {dateTime(item.submitted_at)}</p>
            {item.status === 'pending' && <div className="row"><Button primary onClick={() => setReview({ item, status: 'approved' })}>{t('approve')}</Button><Button onClick={() => setReview({ item, status: 'rejected' })}>{t('reject')}</Button></div>}
          </article>
        ))}</div>}
      </ListView>
      {review && <Decision {...review} onClose={() => setReview(null)} onDone={() => { setReview(null); reload(); }} />}
    </>
  );
}

function Decision({ item, status, onClose, onDone }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const form = useForm(async data => {
    await call(`/admin/applications/${item.id}/decision`, { method: 'POST', data: { ...data, status } });
    onDone();
  });
  const rejecting = status === 'rejected';
  return (
    <Modal title={t(rejecting ? 'reject' : 'approve')} onClose={onClose}>
      <p><strong>{item.user.company}</strong> · {t(item.user.role)}<br />{item.user.email}</p>
      <form className="form-stack" onSubmit={form.onSubmit}>
        {rejecting && <Field form={form} name="reason" label={t('reason')} hint={t('rejectHint')} as="textarea" maxLength={1000} />}
        <FormError form={form} />
        <Button type="submit" primary={!rejecting} danger={rejecting} disabled={form.busy}>{t(rejecting ? 'reject' : 'approve')}</Button>
      </form>
    </Modal>
  );
}

export function Profile() {
  const user = useMember();
  const { t } = usePrefs();
  const { call, setUser } = useAuth();
  const [saved, setSaved] = useState(false);
  const form = useForm(async data => {
    setSaved(false);
    setUser(await call('/account/profile', { method: 'PATCH', data }));
    setSaved(true);
  });
  return (
    <>
      <PageHead title="profile" />
      <div className="panel"><form className="form-grid" onSubmit={form.onSubmit}>
        <Field form={form} name="name" label={t('yourName')} maxLength={100} defaultValue={user.name} autoComplete="name" />
        <Field form={form} name="phone" label={t('phone')} type="tel" maxLength={40} defaultValue={user.phone} autoComplete="tel" />
        <FormError form={form} />
        <div className="wide row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button><span role="status">{saved && t('success')}</span></div>
      </form></div>
      {user.role === 'inspector' && user.approval === 'approved' && <Availability />}
      <div className="panel"><h2>{t('company')}</h2><p className="muted">{t('companyLocked')}</p>
        <dl className="facts">{[['email', user.email], ['company', user.company], ['city', `${user.city}, ${user.country}`], ['registration', user.registration]].map(([k, v]) => <div key={k}><dt>{t(k)}</dt><dd>{v}</dd></div>)}</dl>
      </div>
    </>
  );
}

export function Settings() {
  const { t } = usePrefs();
  const { call, accept } = useAuth();
  const [saved, setSaved] = useState(false);
  const form = useForm(async (data, element) => {
    setSaved(false);
    accept(await call('/auth/change-password', { method: 'POST', data }));
    element.reset();
    setSaved(true);
  });
  return (
    <>
      <PageHead title="settings" />
      <div className="panel"><div className="form-grid">{['lang', 'currency', 'theme'].map(k => <div className="field" key={k}><span>{t(k === 'lang' ? 'language' : k)}</span><PrefSelect name={k} /></div>)}</div></div>
      <div className="panel"><h2>{t('changePassword')}</h2><p className="muted">{t('changePasswordText')}</p>
        <form className="form-stack" onSubmit={form.onSubmit}>
          <Field form={form} name="current" label={t('currentPassword')} type="password" autoComplete="current-password" maxLength={128} />
          <PasswordFields form={form} label={t('newPassword')} />
          <FormError form={form} />
          <div className="row"><Button type="submit" primary disabled={form.busy}>{t('changePassword')}</Button><span role="status">{saved && t('success')}</span></div>
        </form>
      </div>
      <YourData />
    </>
  );
}
