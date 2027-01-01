import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Button, ExportLinks, Field, FormError, Modal } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { ListView, useAction, useList } from '../lib/useList.jsx';
import { usePhotoUpload } from '../lib/usePhotoUpload.js';
import { PageHead, useMember } from './Workspace.jsx';

export function Price({ cents }) {
  const { t, day, fees, money, prefs } = usePrefs();
  // Other currencies use fixed example rates, so always show the seller's real EUR price too.
  const eur = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' }).format(cents / 100);
  return <div className="metric">{money(cents)} <small>{t('perTonne')}</small>{prefs.currency !== 'EUR' && fees && <small className="price-note">{t('approxFrom')} {eur} · {t('rateOf')} {day(fees.rates_date)}</small>}</div>;
}

function LotCard({ lot, children }) {
  const { t, metal, number } = usePrefs();
  return (
    <article className="card">
      {lot.photo_id ? <img src={`/api/photos/${lot.photo_id}`} alt={`${metal(lot.metal)}: ${lot.grade}`} loading="lazy" /> : <div className="no-photo">{t('noPhoto')}</div>}
      <h2 className="card-title">{lot.grade}</h2>
      <p><span className="chip">{metal(lot.metal)}</span> HS {lot.hs}{lot.status !== 'published' && <> <span className="chip">{t(lot.status)}</span></>}</p>
      <p>{lot.company && <><strong>{lot.company}</strong> · </>}{lot.city} · {number(lot.quantity_kg / 1000)} t</p>
      <Price cents={lot.price_cents} />
      <p className="preline clamp">{lot.spec}</p>
      <div className="row">{children}</div>
    </article>
  );
}

function LotFilters({ list, statuses }) {
  const { t, metal, metals } = usePrefs();
  const { filter, setFilter, reload } = list;
  const select = (name, label, options, text = t) => (
    <select aria-label={t(label)} value={filter[name]} onChange={e => setFilter({ [name]: e.target.value })}>
      {options.map(o => <option key={o} value={o}>{o === 'all' ? `${t(label)}: ${t('all')}` : text(o)}</option>)}
    </select>
  );
  return (
    <div className="toolbar listing-toolbar">
      <input className="search-field" type="search" maxLength={100} aria-label={t('search')} placeholder={t('search')} value={filter.q} onChange={e => setFilter({ q: e.target.value })} />
      {select('metal', 'metal', ['all', ...metals.map(m => m.code)], metal)}
      {statuses && select('status', 'status', ['all', 'draft', 'published', 'withdrawn'])}
      {select('sort', 'sort', ['newest', 'low', 'high'])}
      <Button onClick={reload}>{t('refresh')}</Button>
    </div>
  );
}

export function MarketLots({ saved = false }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const list = useList('/lots', { q: '', metal: 'all', sort: 'newest', saved });
  const action = useAction(list.reload);
  const send = (path, method) => action.run(() => call(path, { method }));
  return (
    <>
      <PageHead title={saved ? 'saved' : 'findTitle'}>{!saved && <ExportLinks name="lots" />}</PageHead>
      <LotFilters list={list} />
      {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
      <ListView list={list}>{items => <div className="listing-grid">{items.map(lot => (
        <LotCard lot={lot} key={lot.id}>
          <Button disabled={action.busy} aria-pressed={lot.saved} onClick={() => send(`/lots/${lot.id}/saved`, lot.saved ? 'DELETE' : 'PUT')}>{t(lot.saved ? 'unsave' : 'savedAction')}</Button>
          {lot.contact === 'accepted' ? <><Link className="button" to="/app/contacts">{t('viewContact')}</Link><Link className="button primary" to={`/app/book/${lot.id}`}>{t('book')}</Link></>
            : lot.contact === 'requested' ? <span className="chip">{t('requestSent')}</span>
              : <Button primary disabled={action.busy} onClick={() => send(`/lots/${lot.id}/contact`, 'POST')}>{t(lot.contact === 'declined' ? 'askAgain' : 'request')}</Button>}
        </LotCard>
      ))}</div>}</ListView>
    </>
  );
}

export function SellerLots() {
  const { t } = usePrefs();
  const list = useList('/my/lots', { q: '', metal: 'all', status: 'all', sort: 'newest' });
  return (
    <>
      <PageHead title="sellerLots"><ExportLinks name="lots" /><Link className="button primary" to="/app/lots/new">{t('create')}</Link></PageHead>
      <LotFilters list={list} statuses />
      <ListView list={list}>{items => <div className="listing-grid">{items.map(lot => (
        <LotCard lot={lot} key={lot.id}>{lot.status === 'published' && <Publication lot={lot} />}<Link className="button" to={`/app/lots/${lot.id}`}>{t(lot.status === 'withdrawn' ? 'view' : 'edit')}</Link></LotCard>
      ))}</div>}</ListView>
    </>
  );
}

export function LotEditor() {
  const { id } = useParams();
  const { t, metals } = usePrefs();
  const { call } = useAuth();
  const [state, setState] = useState({ lot: null, error: '' });
  const load = () => call(`/my/lots/${id}`).then(lot => setState({ lot, error: '' }), e => setState({ lot: null, error: e.key }));
  useEffect(() => { if (id) load(); }, [id]);
  const lot = id ? state.lot : null;
  return (
    <>
      <PageHead title={id ? 'edit' : 'create'}><Link className="button" to="/app/lots">{t('sellerLots')}</Link></PageHead>
      {state.error && <div className="form-error" role="alert">{t(state.error)} <Button onClick={load}>{t('tryAgain')}</Button></div>}
      {(id ? !lot : !metals.length) && !state.error && <p role="status">{t('loading')}</p>}
      {/* A new version rebuilds the form, so its fields show what is stored. */}
      {(id ? lot : metals.length > 0) && <LotForm key={lot ? `${lot.id}-${lot.version}` : 'new'} lot={lot} onChange={next => setState({ lot: next, error: '' })} reload={load} />}
      {lot && <History lot={lot} />}
    </>
  );
}

function LotForm({ lot, onChange, reload }) {
  const { t, allMetals, metal: metalName } = usePrefs();
  // A switched-off metal is only offered where it is already used.
  const choices = allMetals.filter(m => m.active || m.code === lot?.metal);
  const { call } = useAuth();
  const user = useMember();
  const navigate = useNavigate();
  const [metal, setMetal] = useState(lot?.metal || choices[0].code);
  const [photo, setPhoto] = useState(lot?.photo_id || null);
  const [uploading, setUploading] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const closed = lot?.status === 'withdrawn';

  const form = useForm(async data => {
    const body = {
      ...data,
      quantity_kg: Math.round(Number(data.quantity_kg) * 1000),
      price_cents: Math.round(Number(data.price_cents) * 100),
      photo_id: photo
    };
    if (!lot) {
      const created = await call('/my/lots', { method: 'POST', data: body });
      navigate(created.status === 'draft' ? `/app/lots/${created.id}` : '/app/lots', { replace: true });
      return;
    }
    const saved = await call(`/my/lots/${lot.id}`, { method: 'PUT', data: { ...body, version: lot.version } });
    if (saved.status === 'published') navigate('/app/lots');
    else onChange(saved);
  });
  const step = useAction();
  const move = name => step.run(async () => onChange(await call(`/my/lots/${lot.id}/${name}`, { method: 'POST', data: { version: lot.version } })));
  const busy = form.busy || step.busy || uploading;
  const problem = form.error || step.error;

  return (
    <div className="panel">
      <form onSubmit={form.onSubmit}>
        <fieldset className="form-grid" disabled={closed}>
          <Field form={form} name="metal" label={t('metal')} as="select" value={metal} onChange={e => setMetal(e.target.value)} hint={`HS ${choices.find(m => m.code === metal)?.hs ?? ''}`}>{choices.map(m => <option key={m.code} value={m.code}>{metalName(m.code)}</option>)}</Field>
          <Field form={form} name="grade" label={t('grade')} maxLength={100} defaultValue={lot?.grade} />
          <Field form={form} name="quantity_kg" label={t('quantity')} type="number" min="0.001" max="1000000" step="0.001" defaultValue={lot && lot.quantity_kg / 1000} />
          <Field form={form} name="price_cents" label={t('pricePerTonne')} type="number" min="0.01" max="1000000" step="0.01" defaultValue={lot && lot.price_cents / 100} />
          <Field form={form} name="city" label={t('city')} maxLength={100} defaultValue={lot?.city ?? user.city} />
          <Field form={form} name="spec" label={t('spec')} as="textarea" wide maxLength={1500} rows={4} defaultValue={lot?.spec} />
          <PhotoPicker photo={photo} setPhoto={setPhoto} setUploading={setUploading} uploading={uploading} serverError={form.fields.photo_id} />
          <div className="wide" role="alert">{problem && <div className="form-error">{t(problem)} {problem === 'versionConflict' && <Button onClick={reload}>{t('reload')}</Button>}</div>}</div>
          {!closed && (
            <div className="wide row">
              {lot?.status === 'published'
                ? <><Button type="submit" name="status" value="published" primary disabled={busy}>{t('saveChanges')}</Button><Button type="submit" name="status" value="draft" disabled={busy}>{t('unpublish')}</Button></>
                : <><Button type="submit" name="status" value="draft" disabled={busy}>{t('saveDraft')}</Button><Button type="submit" name="status" value="published" primary disabled={busy}>{t('publish')}</Button></>}
              {lot?.status === 'draft' && <><Button disabled={busy || !lot.can_undo} onClick={() => move('undo')}>{t('undo')}</Button><Button disabled={busy || !lot.can_redo} onClick={() => move('redo')}>{t('redo')}</Button></>}
              {lot && <Button danger disabled={busy} onClick={() => setWithdrawing(true)}>{t('withdraw')}</Button>}
            </div>
          )}
        </fieldset>
      </form>
      {withdrawing && <Withdraw lot={lot} onClose={() => setWithdrawing(false)} />}
    </div>
  );
}

function Withdraw({ lot, onClose }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const navigate = useNavigate();
  const form = useForm(async () => {
    await call(`/my/lots/${lot.id}/withdraw`, { method: 'POST', data: { version: lot.version } });
    navigate('/app/lots');
  });
  return (
    <Modal title={t('withdraw')} onClose={onClose}>
      <p><strong>{lot.grade}</strong></p><p>{t('withdrawConfirm')}</p>
      <form className="form-stack" onSubmit={form.onSubmit}><FormError form={form} /><Button type="submit" danger disabled={form.busy}>{t('withdraw')}</Button></form>
    </Modal>
  );
}

function PhotoPicker({ photo, setPhoto, uploading, setUploading, serverError }) {
  const { t } = usePrefs();
  const upload = usePhotoUpload(setPhoto, setUploading);
  const problem = upload.error || serverError;

  return (
    <div className="field wide">
      <label htmlFor="lot-photo">{t('photo')}</label>
      {photo && <img className="photo-preview" src={`/api/photos/${photo}`} alt={t('photo')} />}
      <input id="lot-photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={upload.choose} disabled={uploading} aria-describedby="lot-photo-note" />
      <small id="lot-photo-note" role="status" className={problem ? 'field-error' : 'muted'}>{uploading ? t('uploading') : problem ? t(problem) : t('photoHint')}</small>
      {photo && <div><Button onClick={() => setPhoto(null)}>{t('removePhoto')}</Button></div>}
    </div>
  );
}

function History({ lot }) {
  const { t, dateTime, number } = usePrefs();
  const { call } = useAuth();
  const [state, setState] = useState({ rows: null, error: '' });
  useEffect(() => {
    let current = true;
    call(`/my/lots/${lot.id}/history`).then(rows => current && setState({ rows, error: '' }), e => current && setState({ rows: null, error: e.key }));
    return () => { current = false; };
  }, [lot.id, lot.version]);
  return (
    <div className="panel"><h2>{t('history')}</h2>
      {state.error && <div className="form-error" role="alert">{t(state.error)}</div>}
      {state.rows && <div className="table-wrap"><table>
        <thead><tr>{['version', 'savedOn', 'status', 'grade', 'quantity', 'price'].map(k => <th key={k}>{t(k)}</th>)}</tr></thead>
        <tbody>{state.rows.map(r => <tr key={r.version}><td>{r.version}</td><td>{dateTime(r.created_at)}</td><td>{t(r.status)}</td><td>{r.grade}</td><td>{number(r.quantity_kg / 1000)}</td><td>{number(r.price_cents / 100)}</td></tr>)}</tbody>
      </table></div>}
    </div>
  );
}


function Publication({ lot }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const action = useAction();
  const [notice,setNotice] = useState('');
  function publish() {
    if (!window.confirm(t('publicConfirm'))) return;
    action.run(async () => {setNotice(''); await call(`/my/lots/${lot.id}/public`, {method:'POST'}); setNotice('publicConfirmed');});
  }
  function revoke() {
    action.run(async () => {setNotice(''); await call(`/my/lots/${lot.id}/public`, {method:'DELETE'}); setNotice('publicRevoked');});
  }
  return <div><Button disabled={action.busy} onClick={publish}>{t('publishPublic')}</Button> <Button disabled={action.busy} onClick={revoke}>{t('revokePublic')}</Button>
    {action.error && <p role="alert">{t(action.error)}</p>}{notice && <p role="status">{t(notice)}</p>}</div>;
}
