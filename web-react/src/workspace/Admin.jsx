import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, ExportLinks, Field, FormError, Modal } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { ListView, useList } from '../lib/useList.jsx';
import { Price } from './Lots.jsx';
import { PageHead, useMember } from './Workspace.jsx';

/** Confirms one decision. `needsReason` adds a text that the person concerned will read. */
function DecisionModal({ title, text, needsReason, danger, send, onClose, onDone }) {
  const { t } = usePrefs();
  const form = useForm(async data => { await send(data); onDone(); });
  return (
    <Modal title={title} onClose={onClose}>
      <p>{text}</p>
      <form className="form-stack" onSubmit={form.onSubmit}>
        {needsReason && <Field form={form} name="reason" label={t('reason')} hint={t('reasonSeen')} as="textarea" minLength={3} maxLength={1000} />}
        <FormError form={form} />
        <Button type="submit" primary={!danger} danger={danger} disabled={form.busy}>{title}</Button>
      </form>
    </Modal>
  );
}

function Search({ list, label, children }) {
  const { t } = usePrefs();
  return (
    <div className="toolbar listing-toolbar">
      <input className="search-field" type="search" maxLength={100} aria-label={label} placeholder={label} value={list.filter.q} onChange={e => list.setFilter({ q: e.target.value })} />
      {children}
      <Button onClick={list.reload}>{t('refresh')}</Button>
    </div>
  );
}

function Choice({ list, name, label, options }) {
  const { t } = usePrefs();
  return <select aria-label={label} value={list.filter[name]} onChange={e => list.setFilter({ [name]: e.target.value })}>{options.map(o => <option key={o} value={o}>{t(o)}</option>)}</select>;
}

export function Users() {
  const { t, dateTime } = usePrefs();
  const { call } = useAuth();
  const me = useMember();
  const list = useList('/admin/users', { q: '', role: 'all', status: 'all' });
  const [target, setTarget] = useState(null);
  const suspending = target?.state === 'active';
  return (
    <>
      <PageHead title="users"><ExportLinks name="users" /></PageHead>
      <Search list={list} label={t('searchPeople')}>
        <Choice list={list} name="role" label={t('role')} options={['all', 'buyer', 'seller', 'inspector', 'admin']} />
        <Choice list={list} name="status" label={t('status')} options={['all', 'active', 'suspended', 'deleted']} />
      </Search>
      <ListView list={list}>{items => <div className="grid">{items.map(item => (
        <article className="card" key={item.user.id}>
          <span className="chip">{t(item.state)}</span> <span className="muted">{t(item.user.role)} · {t(item.verified ? item.user.approval : 'emailOpen')}</span>
          <h2 className="card-title">{item.user.company}</h2>
          {item.state !== 'deleted' && <p>{item.user.city}, {item.user.country}<br />{item.user.name}<br />{item.user.email}<br />{item.user.phone}</p>}
          <p className="muted">{t('registeredOn')}: {dateTime(item.created_at)}<br />{t('lastSignIn')}: {item.last_login_at ? dateTime(item.last_login_at) : '–'}</p>
          {item.open_bookings > 0 && <p>{t('openBookings')}: {item.open_bookings}</p>}
          {item.state !== 'deleted' && item.user.id !== me.id && <Button danger={item.state === 'active'} onClick={() => setTarget(item)}>{t(item.state === 'active' ? 'suspend' : 'reactivate')}</Button>}
        </article>
      ))}</div>}</ListView>
      {target && <DecisionModal title={t(suspending ? 'suspend' : 'reactivate')} danger={suspending} needsReason={suspending}
        text={<><strong>{target.user.company}</strong> · {target.user.email}<br />{t(suspending ? 'suspendText' : 'reactivateText')}{suspending && target.open_bookings > 0 && <><br />{t('suspendBookings')} <Link to="/app/bookings?status=open">{t('bookings')}</Link></>}</>}
        send={data => call(`/admin/users/${target.user.id}/status`, { method: 'POST', data: { ...data, status: suspending ? 'suspended' : 'active' } })}
        onClose={() => setTarget(null)} onDone={() => { setTarget(null); list.reload(); }} />}
    </>
  );
}

export function AdminLots() {
  const { t, metal, number } = usePrefs();
  const { call } = useAuth();
  const list = useList('/admin/lots', { q: '', status: 'published' });
  const [target, setTarget] = useState(null);
  return (
    <>
      <PageHead title="lots"><ExportLinks name="lots" /></PageHead>
      <Search list={list} label={t('search')}><Choice list={list} name="status" label={t('status')} options={['published', 'withdrawn']} /></Search>
      <ListView list={list}>{items => <div className="grid">{items.map(lot => (
        <article className="card" key={lot.id}>
          {lot.photo_id ? <img src={`/api/photos/${lot.photo_id}`} alt={`${metal(lot.metal)}: ${lot.grade}`} loading="lazy" /> : <div className="no-photo">{t('noPhoto')}</div>}
          <h2 className="card-title">{lot.grade}</h2><p>{lot.company} · {lot.city}</p><p>{metal(lot.metal)} · HS {lot.hs} · {number(lot.quantity_kg / 1000)} t</p>
          <Price cents={lot.price_cents} /><p className="preline clamp">{lot.spec}</p>
          {lot.status === 'published' && <Button danger onClick={() => setTarget(lot)}>{t('removeLot')}</Button>}
        </article>
      ))}</div>}</ListView>
      {target && <DecisionModal title={t('removeLot')} danger needsReason text={<><strong>{target.grade}</strong> · {target.company}<br />{t('removeLotText')}</>}
        send={data => call(`/admin/lots/${target.id}/remove`, { method: 'POST', data })}
        onClose={() => setTarget(null)} onDone={() => { setTarget(null); list.reload(); }} />}
    </>
  );
}

export function Audit() {
  const { t, dateTime } = usePrefs();
  const list = useList('/admin/audit', { q: '' });
  return (
    <>
      <PageHead title="audit"><ExportLinks name="audit" /></PageHead>
      <Search list={list} label={t('searchAudit')} />
      <ListView list={list}>{items => (
        <div className="table-wrap"><table>
          <thead><tr>{['onDate', 'person', 'action', 'record', 'details'].map(k => <th key={k}>{t(k)}</th>)}</tr></thead>
          <tbody>{items.map(e => <tr key={e.id}><td>{dateTime(e.created_at)}</td><td>{e.actor || t('system')}<br /><small className="muted">{e.email}</small></td><td><code>{e.action}</code></td><td><small>{e.target_id}</small></td>
            <td>{Object.entries(e.data || {}).map(([k, v]) => <div key={k}>{k}: {String(v)}</div>)}</td></tr>)}</tbody>
        </table></div>
      )}</ListView>
    </>
  );
}

export function Privacy() {
  const { t, dateTime } = usePrefs();
  const { call } = useAuth();
  const list = useList('/admin/privacy', { status: 'pending' });
  const [target, setTarget] = useState(null); // { item, status }
  const deleting = target?.status === 'completed';
  return (
    <>
      <PageHead title="privacy" />
      <div className="toolbar listing-toolbar">
        <Choice list={list} name="status" label={t('status')} options={['pending', 'completed', 'rejected', 'withdrawn', 'all']} />
        <Button onClick={list.reload}>{t('refresh')}</Button>
      </div>
      <ListView list={list}>{items => <div className="grid">{items.map(item => (
        <article className="card" key={item.id}>
          <span className="chip">{t(item.status)}</span> <span className="muted">{t(item.role)}</span>
          <h2 className="card-title">{item.company}</h2><p>{item.name}<br />{item.email}</p>
          {item.reason && <p className="preline"><strong>{t('reason')}:</strong> {item.reason}</p>}
          <p className="muted">{t('submittedOn')}: {dateTime(item.created_at)}</p>
          {item.status === 'pending' && <div className="row"><Button danger onClick={() => setTarget({ item, status: 'completed' })}>{t('deleteAccount')}</Button><Button onClick={() => setTarget({ item, status: 'rejected' })}>{t('reject')}</Button></div>}
        </article>
      ))}</div>}</ListView>
      {target && <DecisionModal title={t(deleting ? 'deleteAccount' : 'reject')} danger={deleting} needsReason={!deleting}
        text={<><strong>{target.item.company}</strong> · {target.item.email}{deleting && <><br />{t('eraseText')}</>}</>}
        send={data => call(`/admin/privacy/${target.item.id}/decision`, { method: 'POST', data: { ...data, status: target.status } })}
        onClose={() => setTarget(null)} onDone={() => { setTarget(null); list.reload(); }} />}
    </>
  );
}
