import { useEffect, useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../lib/api.js';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { Button } from '../components/ui.jsx';

export const METALS = ['Copper', 'Aluminium', 'Zinc'];

export function useDiscovery(path) {
  const [result, setResult] = useState({ loading: true });
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    setResult({ loading: true });
    api(path).then(data => active && setResult({ data }), e => active && setResult({ error: e.key || 'serverError' }));
    return () => { active = false; };
  }, [path, attempt]);
  return { ...result, retry: () => retry(n => n + 1) };
}

export function Result({ state, children, empty = 'publicEmpty' }) {
  const { t } = usePrefs();
  if (state.loading) return <p role="status">{t('loading')}</p>;
  if (state.error) return <p role="alert">{t(state.error)} <Button onClick={state.retry}>{t('tryAgain')}</Button></p>;
  if (state.data?.items?.length === 0) return <div className="panel"><p>{t(empty)}</p></div>;
  return children(state.data);
}

function LotCard({ lot, linked = true }) {
  const { metal, t, money, number, day } = usePrefs();
  return <article className="card">
    {lot.has_photo ? <img src={`/api/public/lots/${lot.id}/photo`} loading="lazy" alt={`${metal(lot.metal)}: ${lot.grade}`} /> : <div className="no-photo">{t('noPhoto')}</div>}
    <h2 className="card-title">{linked ? <Link to={`/marketplace/${lot.id}`}>{lot.grade}</Link> : lot.grade}</h2>
    <p><span className="chip">{metal(lot.metal)}</span> HS {lot.hs}</p>
    <p>{lot.company} · {lot.city}</p>
    <p className="metric">{money(lot.price_cents)} <small>{t('perTonne')}</small></p>
    <p>{number(lot.quantity_kg / 1000)} t · {t('lastConfirmed')} {day(lot.confirmed_at)}</p>
    <p className="muted">{t('listingDeclaration')}</p>
    {linked && <Link className="button" to={`/marketplace/${lot.id}`}>{t('view')}</Link>}
  </article>;
}

export function RequirementCard({ item, actions }) {
  const { t, metal, number, money, day } = usePrefs();
  return <article className="card">
    <h2 className="card-title">{metal(item.metal)} · {item.grade}</h2>
    <p>{number(item.quantity_kg / 1000)} t · {item.destination}</p>
    <p>{t('neededBy')}: {day(item.needed_by)}</p>
    {item.contamination && <p>{t('acceptableContamination')}: {item.contamination}</p>}
    {item.target_cents && <p>{t('targetPrice')}: {money(item.target_cents)} / t</p>}
    {item.status && <p><span className="chip">{t(item.status === 'open' ? 'reqOpen' : item.status === 'paused' ? 'reqPaused' : 'reqClosed')}</span></p>}
    {actions}
  </article>;
}

export function LatestDiscovery() {
  const { t } = usePrefs();
  const lots = useDiscovery('/public/lots');
  const requirements = useDiscovery('/public/requirements');
  return <section className="section"><div className="wrap">
    <div className="headrow"><h2>{t('latestLots')}</h2><Link to="/marketplace" className="button">{t('browseMarketplace')}</Link></div>
    <Result state={lots.error === 'notFound' ? {...lots,error:'publicDiscoveryUnavailable'} : lots}>{data => <div className="listing-grid">{data.items.slice(0, 3).map(lot => <LotCard lot={lot} key={lot.id} />)}</div>}</Result>
    <div className="headrow discovery-next"><h2>{t('buyerRequirements')}</h2><Link className="button" to="/requirements">{t('view')}</Link></div>
    <Result state={requirements.error === 'notFound' ? {...requirements,error:'publicDiscoveryUnavailable'} : requirements} empty="requirementsEmpty">{data => <div className="listing-grid">{data.items.slice(0, 3).map(item => <RequirementCard key={item.id} item={item} />)}</div>}</Result>
  </div></section>;
}

export function Marketplace() {
  const { t, metal } = usePrefs();
  const [params, setParams] = useSearchParams();
  const change = (key, value) => {
    const next = new URLSearchParams(params);
    value ? next.set(key, value) : next.delete(key);
    if (key !== 'page') next.delete('page');
    setParams(next, { replace: true });
  };
  const query = new URLSearchParams({
    q: params.get('q') || '', metal: METALS.includes(params.get('metal')) ? params.get('metal') : 'all',
    sort: ['low','high','newest'].includes(params.get('sort')) ? params.get('sort') : 'newest',
    min_kg: String(Math.max(0, Math.min(1e9, Math.round((Number(params.get('tonnes')) || 0) * 1000)))),
    page: String(Math.max(1, Math.min(100000, Math.floor(Number(params.get('page')) || 1))))
  });
  const state = useDiscovery('/public/lots?' + query);
  return <section className="section"><div className="wrap">
    <h1>{t('marketplace')}</h1><p>{t('publicIntro')}</p>
    <div className="toolbar listing-toolbar">
      <input type="search" className="search-field" maxLength={100} aria-label={t('search')} placeholder={t('search')} value={params.get('q') || ''} onChange={e => change('q',e.target.value)} />
      <select aria-label={t('metal')} value={query.get('metal')} onChange={e => change('metal',e.target.value)}><option value="all">{t('all')}</option>{METALS.map(m => <option key={m} value={m}>{metal(m)}</option>)}</select>
      <input type="number" min="0" max="1000000" step="1" aria-label={t('minimumTonnes')} placeholder={t('minimumTonnes')} value={params.get('tonnes') || ''} onChange={e => change('tonnes',e.target.value)} />
      <select aria-label={t('sort')} value={query.get('sort')} onChange={e => change('sort',e.target.value)}>{['newest','low','high'].map(s => <option key={s} value={s}>{s === 'newest' ? t('newest') : t(s)}</option>)}</select>
      <Button onClick={state.retry}>{t('refresh')}</Button>
    </div>
    <Result state={state.error === 'notFound' ? {...state,error:'publicDiscoveryUnavailable'} : state}>{data => <><div className="listing-grid">{data.items.map(lot => <LotCard lot={lot} key={lot.id} />)}</div><Pagination data={data} change={p => change('page',String(p))} /></>}</Result>
    <p><Link className="button primary" to="/register?role=seller">{t('listYourScrap')}</Link></p>
  </div></section>;
}

export function Pagination({ data, change }) {
  const { t } = usePrefs();
  return <div className="row"><Button disabled={data.page <= 1} onClick={() => change(data.page - 1)}>{t('pagePrevious')}</Button><span>{data.page} / {data.pages}</span><Button disabled={data.page >= data.pages} onClick={() => change(data.page + 1)}>{t('pageNext')}</Button></div>;
}

export function PublicRequirements() {
  const { t } = usePrefs();
  const [params,setParams] = useSearchParams();
  const page = Math.max(1,Math.min(100000,Math.floor(Number(params.get('page')) || 1)));
  const state = useDiscovery(`/public/requirements?page=${page}`);
  return <section className="section"><div className="wrap"><h1>{t('buyerRequirements')}</h1>
    <p><Link className="button primary" to="/app/requirements">{t('postRequirement')}</Link></p>
    <Result state={state.error === 'notFound' ? {...state,error:'publicDiscoveryUnavailable'} : state} empty="requirementsEmpty">{data => <><div className="listing-grid">{data.items.map(item => <RequirementCard key={item.id} item={item} />)}</div><Pagination data={data} change={p => setParams({page:String(p)})} /></>}</Result>
  </div></section>;
}

export function PublicLotDetail() {
  const { id } = useParams();
  const { t } = usePrefs();
  const { user, call } = useAuth();
  const location = useLocation();
  const state = useDiscovery(`/public/lots/${encodeURIComponent(id)}`);
  const [notice,setNotice] = useState('');
  const [busy,setBusy] = useState(false);
  async function send(path,method) {
    setBusy(true); setNotice('');
    try { await call(path,{method}); setNotice('savedSuccessfully'); } catch(e) { setNotice(e.key || 'serverError'); } finally {setBusy(false);}
  }
  return <section className="section"><div className="wrap"><h1>{t('lotDetail')}</h1>
    <Link to="/marketplace">{t('browseMarketplace')}</Link>
    <Result state={state}>{lot => <><LotCard lot={lot} linked={false} />
      {user?.role === 'buyer' && user.approval === 'approved' ? <div className="row">
        <Button disabled={busy} onClick={() => send(`/lots/${id}/saved`,'PUT')}>{t('savedAction')}</Button>
        <Button primary disabled={busy} onClick={() => send(`/lots/${id}/contact`,'POST')}>{t('request')}</Button>
        <Link className="button" to="/app/contacts">{t('contacts')}</Link>
      </div> : !user ? <Link className="button primary" to="/login" state={{from:location.pathname}}>{t('signIn')}</Link> : <p>{t('approvedBuyerNeeded')}</p>}
      {notice && <p role="status">{t(notice)}</p>}
      <p>{t('inspectionAfterContact')}</p>
    </>}</Result>
  </div></section>;
}
