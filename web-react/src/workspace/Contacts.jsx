import { Link } from 'react-router-dom';
import { Button, ExportLinks } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { ListView, useAction, useList } from '../lib/useList.jsx';
import { Price } from './Lots.jsx';
import { PageHead, useMember } from './Workspace.jsx';

export function Contacts() {
  const { t, metal, number, dateTime } = usePrefs();
  const { call } = useAuth();
  const selling = useMember().role === 'seller';
  const list = useList('/contacts', { status: 'all' });
  const action = useAction(list.reload);
  const answer = (contact, status) => action.run(() => call(`/contacts/${contact.id}/answer`, { method: 'POST', data: { status } }));
  return (
    <>
      <PageHead title="contacts"><ExportLinks name="contacts" /></PageHead>
      <div className="toolbar listing-toolbar">
        <select aria-label={t('status')} value={list.filter.status} onChange={e => list.setFilter({ status: e.target.value })}>
          {['all', 'requested', 'accepted', 'declined'].map(s => <option key={s} value={s}>{t(s)}</option>)}
        </select>
        <Button onClick={list.reload}>{t('refresh')}</Button>
      </div>
      {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
      <ListView list={list}>{items => <div className="grid">{items.map(contact => (
        <article className="card" key={contact.id}>
          <span className="chip">{t(contact.status)}</span>
          <h2 className="card-title">{contact.company}</h2>
          <p>{contact.city}, {contact.country}</p>
          <p><strong>{contact.lot.grade}</strong> · {metal(contact.lot.metal)} · {number(contact.lot.quantity_kg / 1000)} t{contact.lot.status !== 'published' && <> · {t(contact.lot.status)}</>}</p>
          <Price cents={contact.lot.price_cents} />
          {contact.person
            ? <div className="callout"><p><strong>{contact.person.name}</strong><br /><a href={`mailto:${contact.person.email}`}>{contact.person.email}</a><br /><a href={`tel:${contact.person.phone.replace(/[^+\d]/g, '')}`}>{contact.person.phone}</a></p></div>
            : contact.status !== 'declined' && <p>{t(contact.status === 'accepted' ? 'accountGone' : selling ? 'contactShare' : 'contactHidden')}</p>}
          <p className="muted">{dateTime(contact.responded_at || contact.created_at)}</p>
          {!selling && contact.status === 'accepted' && contact.lot.status === 'published' && <div className="row"><Link className="button primary" to={`/app/book/${contact.lot.id}`}>{t('book')}</Link></div>}
          {selling && contact.status === 'requested' && <div className="row"><Button primary disabled={action.busy} onClick={() => answer(contact, 'accepted')}>{t('accept')}</Button><Button disabled={action.busy} onClick={() => answer(contact, 'declined')}>{t('decline')}</Button></div>}
        </article>
      ))}</div>}</ListView>
    </>
  );
}
