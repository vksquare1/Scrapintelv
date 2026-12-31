import { useEffect, useState } from 'react';
import { FEE, HS, PLAN, act, seed, view } from '../../src/domain.mjs';
import { formatMoney, translate } from '../../src/i18n.mjs';

const DATA_KEY = 'scrapintel-v14-fixture';
const PREF_KEY = 'scrapintel-v14-prefs';

function readJson(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function Button({ children, onClick, primary, danger, type = 'button', disabled, value }) {
  return (
    <button type={type} value={value} className={`${primary ? 'primary' : ''} ${danger ? 'danger' : ''}`} onClick={onClick} disabled={disabled}>
      {children}
    </button>
  );
}

function Modal({ title, onClose, children }) {
  useEffect(() => {
    const old = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = old; };
  }, []);
  return (
    <div className="react-modal-backdrop" role="presentation" onMouseDown={e => e.target === e.currentTarget && onClose()}>
      <section className="react-modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="row between">
          <h2>{title}</h2>
          <Button onClick={onClose}>Close</Button>
        </div>
        {children}
      </section>
    </div>
  );
}

export default function App() {
  const [prefs, setPrefs] = useState(() => readJson(PREF_KEY, { lang: 'en', currency: 'EUR', theme: 'light' }));
  const [offline] = useState(location.protocol === 'file:' || !!window.SCRAPINTEL_OFFLINE);
  const [mem, setMem] = useState(() => readJson(DATA_KEY, seed()));
  const [uid, setUid] = useState('buyer-a');
  const [token, setToken] = useState('');
  const [state, setState] = useState(null);
  const [inApp, setInApp] = useState(false);
  const [screen, setScreen] = useState('home');
  const [section, setSection] = useState('overview');
  const [modal, setModal] = useState(null);
  const [notice, setNotice] = useState('');
  const [filter, setFilter] = useState({ q: '', metal: 'all', sort: 'newest' });

  const t = key => translate(prefs.lang, key);
  const money = cents => formatMoney(cents, prefs.lang, prefs.currency);

  useEffect(() => {
    document.documentElement.lang = prefs.lang;
    document.documentElement.dataset.theme = prefs.theme;
    localStorage.setItem(PREF_KEY, JSON.stringify(prefs));
  }, [prefs]);

  useEffect(() => {
    if (!inApp) return;
    signIn(uid);
  }, [inApp]);

  async function api(path, method = 'GET', data) {
    const response = await fetch(`/api/${path}`, {
      method,
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(data ? { 'Content-Type': 'application/json' } : {})
      },
      ...(data ? { body: JSON.stringify(data) } : {})
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || 'serverError');
    return body;
  }

  async function signIn(nextUid = uid) {
    setUid(nextUid);
    if (offline) {
      setState(view(mem, nextUid));
      return;
    }
    if (token) {
      try { await api('logout', 'POST'); } catch {}
    }
    const result = await api('session', 'POST', { account: nextUid });
    setToken(result.token);
    setState(result.state);
  }

  async function perform(action, payload = {}) {
    try {
      if (offline) {
        const copy = structuredClone(mem);
        act(copy, uid, action, payload);
        localStorage.setItem(DATA_KEY, JSON.stringify(copy));
        setMem(copy);
        setState(view(copy, uid));
      } else {
        const result = await api('action', 'POST', { action, payload });
        setState(result.state);
        setToken(current => current);
      }
      setModal(null);
      setNotice(t('success'));
      setTimeout(() => setNotice(''), 4000);
    } catch (error) {
      setNotice(error.message);
    }
  }

  async function switchAccount(nextUid) {
    setUid(nextUid);
    setSection('overview');
    if (offline) setState(view(mem, nextUid));
    else {
      try {
        if (token) await api('logout', 'POST');
        const result = await api('session', 'POST', { account: nextUid });
        setToken(result.token);
        setState(result.state);
      } catch (error) { setNotice(error.message); }
    }
  }

  async function reset() {
    if (!window.confirm(t('resetConfirm'))) return;
    if (offline) {
      const next = seed();
      localStorage.setItem(DATA_KEY, JSON.stringify(next));
      setMem(next);
      setUid('buyer-a');
      setState(view(next, 'buyer-a'));
    } else {
      try {
        await api('reset', 'POST', { confirm: 'RESET SCRAPINTEL FIXTURE' });
        await signIn('buyer-a');
      } catch (error) { setNotice(error.message); return; }
    }
    setPrefs({ lang: 'en', currency: 'EUR', theme: 'light' });
    setInApp(false);
    setScreen('home');
  }

  function openRegistration(role) {
    setModal({ type: 'registration', role });
  }

  const asset = name => `/assets/${name || 'asset-04.jpg'}`;

  function Header() {
    return (
      <>
        <header className="top">
          <div className="logo"><i>♻</i><div>ScrapIntel<small>{inApp ? t('platformDemo') : t('corridor')}</small></div></div>
          <div className="controls">
            <span className="route">{t('route')}</span>
            <select aria-label="Language" value={prefs.lang} onChange={e => setPrefs(p => ({ ...p, lang: e.target.value }))}>
              <option value="en">English</option><option value="de">Deutsch</option><option value="hi">हिन्दी</option>
            </select>
            <select aria-label="Currency" value={prefs.currency} onChange={e => setPrefs(p => ({ ...p, currency: e.target.value }))}>
              <option>EUR</option><option>USD</option><option>INR</option>
            </select>
          </div>
        </header>
        <div className="commandbar">
          <span className="demo-indicator"><i /> Demo · V15</span>
          <div className="command-actions">
            <select aria-label="Theme" value={prefs.theme} onChange={e => setPrefs(p => ({ ...p, theme: e.target.value }))}>
              <option value="light">light</option><option value="dark">dark</option>
            </select>
            <Button onClick={() => setModal({ type: 'settings' })}>{t('settings')}</Button>
            <Button danger onClick={reset}>{t('reset')}</Button>
            {inApp && <><Button onClick={() => setModal({ type: 'help' })}>{t('help')}</Button><Button primary onClick={() => { setInApp(false); setScreen('home'); }}>{t('back')}</Button></>}
          </div>
        </div>
      </>
    );
  }

  function Website() {
    const tabs = ['home', 'how', 'guide', 'quality', 'intel', 'pricing', 'trade', 'videos', 'legal'];
    const Card = ({ title, children }) => <article className="card"><h3>{title}</h3>{children}</article>;
    const openSite = tab => { setScreen(tab); window.scrollTo?.(0, 0); };
    let body;
    if (screen === 'home') {
      body = (
        <>
          <section className="hero"><div className="hero-inner"><div>
            <div className="eyebrow">{t('corridor')}</div>
            <h1>{t('hero')}</h1><p>{t('subtitle')}</p>
            <div className="pillrow">{['sellerDiscovery', 'optionalIntel', 'beforeDispatch'].map(k => <span className="pill" key={k}>✓ {t(k)}</span>)}</div>
            <div className="hero-actions"><Button primary onClick={() => openRegistration('buyer')}>{t('buyerRegister')}</Button><Button onClick={() => openRegistration('seller')}>{t('sellerRegister')}</Button></div>
          </div><div className="heroimg"><img src={asset('asset-00.jpg')} alt={t('corridor')} /></div></div></section>
          <div className="trustbar"><div className="wrap trustgrid">
            {[['⇄', 'connectShort', 'registeredParties'], ['✓', 'inspectShort', `${money(FEE)} / ${t('visit')}`], ['▥', 'informShort', t('intel')], ['↔', 'negotiate', t('directOutside')], ['◇', 'transparent', t('noScrapPayment')]].map(([icon, label, detail]) =>
              <div className="trustitem" key={label}><span className="iconbox">{icon}</span><div><strong>{t(label)}</strong><span>{detail}</span></div></div>)}
          </div></div>
          <section className="section"><div className="wrap split">
            <div><div className="crumb">{t('whyCorridor')}</div><h2>{t('goal')}</h2><p className="lead">{t('goalText')}</p><div className="callout"><strong>{t('threeMetals')}</strong><p>{t('focusedText')}</p></div></div>
            <div><div className="crumb">{t('threeMetals')}</div><h2>{t('focusedStart')}</h2><div className="grid3 metal-mini">
              {[['Zinc', 'asset-01.jpg', 'zincShort'], ['Aluminium', 'asset-02.jpg', 'alShort'], ['Copper', 'asset-03.jpg', 'cuShort']].map(([metal, photo, key]) =>
                <Card title={t(metal)} key={metal}><img src={asset(photo)} alt={metal} /><p>{t(key)}</p></Card>)}
            </div></div>
          </div></section>
          <section className="section alt"><div className="wrap"><div className="crumb">{t('operatingModel')}</div><h2>{t('dealTrust')}</h2><div className="grid3">
            {[['find', 'discoverText'], ['connect', 'contactText'], ['inspect', 'inspectionText']].map(([title, detail]) => <Card title={t(title)} key={title}><p>{t(detail)}</p></Card>)}
          </div><div className="boundary"><h2>{t('clearBoundaries')}</h2><p>{t('boundary')}</p></div></div></section>
        </>
      );
    } else {
      body = (
        <>
          <section className="pagehero"><div className="wrap"><div className="crumb">{t(screen)}</div><h1>{t(`${screen}Title`) === `${screen}Title` ? t(screen) : t(`${screen}Title`)}</h1></div></section>
          <section className="section"><div className="wrap"><div className="grid3">
            {[1, 2, 3].map(n => <Card title={n === 1 ? t('sellerPublishes') : n === 2 ? t('buyerSearches') : t('reportUploaded')} key={n}><p>{n === 1 ? t('sellerDesc') : n === 2 ? t('discoverText') : t('reportDesc')}</p></Card>)}
          </div><div className="boundary"><h2>{t('clearBoundaries')}</h2><p>{t('boundary') || t('demoLegal')}</p></div></div></section>
        </>
      );
    }
    return (
      <>
        <nav className="site-nav" aria-label={t('menu')}>
          {tabs.map(tab => <button key={tab} type="button" className={screen === tab ? 'active' : ''} onClick={() => openSite(tab)}>{t(tab)}</button>)}
          <Button primary onClick={() => { setInApp(true); setSection('overview'); }}>Explore Demo</Button>
        </nav>
        <main className="site-main">{body}</main>
        <footer><div className="wrap footer-grid"><div><div className="footer-brand">♻ ScrapIntel</div><p>{t('subtitle')}</p></div><div><h3>{t('chooseSide')}</h3><Button onClick={() => openRegistration('buyer')}>{t('buyerRegister')}</Button><Button onClick={() => openRegistration('seller')}>{t('sellerRegister')}</Button></div></div></footer>
      </>
    );
  }

  function RegistrationModal() {
    if (!modal) return null;
    if (modal.type === 'settings') return (
      <Modal title={t('settings')} onClose={() => setModal(null)}>
        <div className="form-grid">
          <label>Language<select value={prefs.lang} onChange={e => setPrefs(p => ({ ...p, lang: e.target.value }))}><option value="en">English</option><option value="de">Deutsch</option><option value="hi">हिन्दी</option></select></label>
          <label>Currency<select value={prefs.currency} onChange={e => setPrefs(p => ({ ...p, currency: e.target.value }))}><option>EUR</option><option>USD</option><option>INR</option></select></label>
        </div>
      </Modal>
    );
    if (modal.type === 'help') return <Modal title={t('help')} onClose={() => setModal(null)}><p>{t('helpText')}</p></Modal>;
    if (modal.type === 'lot') return <LotModal lot={modal.lot} />;
    if (modal.type === 'booking') return <BookingModal lot={modal.lot} />;
    if (modal.type === 'registration') return <RegistrationForm role={modal.role} />;
    if (modal.type === 'report') return <ReportModal booking={modal.booking} />;
    if (modal.type === 'assign') return <AssignModal booking={modal.booking} />;
    if (modal.type === 'viewReport') return <Modal title={t('reports')} onClose={() => setModal(null)}>
      <div className="card">
        <h3>{modal.report.lotSnapshot.grade}</h3>
        <span className="chip">{modal.report.status}</span>
        <p><strong>{t('observed')}:</strong> {modal.report.observed}</p>
        <p><strong>{t('qty')}:</strong> {modal.report.qty}</p>
        <p><strong>{t('contamination')}:</strong> {modal.report.contamination}</p>
        <p><strong>{t('method')}:</strong> {modal.report.method}</p>
        <p><strong>{t('findings')}:</strong> {modal.report.findings}</p>
        <p><strong>{t('verdict')}:</strong> {t(modal.report.verdict)}</p>
      </div>
    </Modal>;
    return null;
  }

  function RegistrationForm({ role }) {
    async function submit(event) {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.currentTarget));
      await perform('apply', { ...data, role });
    }
    return <Modal title={t('register')} onClose={() => setModal(null)}><form className="form-grid" onSubmit={submit}>
      <label>{t('name')}<input name="name" required /></label>
      <label>{t('city')}<input name="city" required /></label>
      <label>{t('email')}<input name="email" type="email" required /></label>
      <label>{t('phone')}<input name="phone" required /></label>
      <label>{t('registration')}<input name="registration" required /></label>
      <label className="wide">{t('details')}<textarea name="details" required /></label>
      <div className="wide"><Button type="submit" primary>{t('submit')}</Button></div>
    </form></Modal>;
  }

  function LotModal({ lot }) {
    async function submit(event) {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.currentTarget));
      data.qty = Number(data.qty);
      data.price = Math.round(Number(data.price) * 100);
      data.version = lot?.version ? Number(data.version) : 1;
      await perform(lot ? 'editLot' : 'createLot', { ...data, id: lot?.id });
    }
    const value = lot || { metal: 'Copper', grade: '', qty: '', price: 0, city: state?.user.city || '', spec: '', status: 'draft', version: 1 };
    return <Modal title={lot ? t('edit') : t('create')} onClose={() => setModal(null)}><form className="form-grid" onSubmit={submit}>
      <label>{t('metal')}<select name="metal" defaultValue={value.metal}>{Object.keys(HS).map(m => <option key={m}>{m}</option>)}</select></label>
      <label>HS<input name="hs" defaultValue={lot?.hs || HS[value.metal]} readOnly /></label>
      <label>{t('grade')}<input name="grade" defaultValue={value.grade} required /></label>
      <label>{t('qty')}<input name="qty" type="number" min="0.001" step="0.001" defaultValue={value.qty} required /></label>
      <label>{t('price')}<input name="price" type="number" min="0.01" step="0.01" defaultValue={value.price ? value.price / 100 : ''} required /></label>
      <label>{t('city')}<input name="city" defaultValue={value.city} required /></label>
      <label className="wide">{t('spec')}<textarea name="spec" defaultValue={value.spec} required /></label>
      <label>{t('status')}<select name="status" defaultValue={value.status}><option>draft</option><option>published</option></select></label>
      <input type="hidden" name="version" value={value.version} />
      <input type="hidden" name="photo" value={lot?.photo || 'asset-06.jpg'} />
      <div className="wide"><Button type="submit" primary>{t('save')}</Button></div>
    </form></Modal>;
  }

  function BookingModal({ lot }) {
    async function submit(event) {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.currentTarget));
      await perform('createBooking', { lot: lot.id, ...data });
    }
    return <Modal title={t('book')} onClose={() => setModal(null)}><p>{t('boundary')}</p><h3>{money(FEE)} / {t('visit')}</h3><form className="form-grid" onSubmit={submit}>
      <label>{t('site')}<input name="site" defaultValue={lot.city} required /></label>
      <label>{t('date')}<input name="date" type="date" required /></label>
      <label className="wide">{t('scope')}<textarea name="scope" defaultValue={lot.spec} required /></label>
      <div className="wide"><Button type="submit" primary>{t('book')}</Button></div>
    </form></Modal>;
  }

  function ReportModal({ booking }) {
    async function submit(event) {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.currentTarget));
      data.qty = Number(data.qty);
      data.photo = data.photo || 'asset-06.jpg';
      await perform(event.nativeEvent.submitter?.value === 'submit' ? 'submitReport' : 'saveReport', { id: booking.id, ...data });
    }
    return <Modal title={t('report')} onClose={() => setModal(null)}><p>{t('notGuarantee')}</p><form className="form-grid" onSubmit={submit}>
      <label className="wide">{t('observed')}<textarea name="observed" required /></label>
      <label>{t('qty')}<input name="qty" type="number" required /></label>
      <label>{t('contamination')}<input name="contamination" required /></label>
      <label>{t('method')}<input name="method" required /></label>
      <label className="wide">{t('findings')}<textarea name="findings" required /></label>
      <label>{t('verdict')}<select name="verdict"><option value="conforms">conforms</option><option value="variance">variance</option><option value="inconclusive">inconclusive</option></select></label>
      <input type="hidden" name="photo" value="asset-06.jpg" />
      <div className="wide row"><Button type="submit" value="draft" primary>{t('save')}</Button><Button type="submit" value="submit">{t('submitReport')}</Button></div>
    </form></Modal>;
  }

  function AssignModal({ booking }) {
    const inspectors = state.users.filter(u => u.role === 'inspector' && u.available && u.metals.includes(booking.lotSnapshot.metal));
    return <Modal title={t('assign')} onClose={() => setModal(null)}><form onSubmit={e => { e.preventDefault(); perform('assign', { id: booking.id, inspector: new FormData(e.currentTarget).get('inspector') }); }} className="form-grid">
      <label>{t('inspector')}<select name="inspector">{inspectors.map(i => <option value={i.id} key={i.id}>{i.name} · {i.city}</option>)}</select></label>
      <div className="wide"><Button type="submit" primary disabled={!inspectors.length}>{t('assign')}</Button></div>
    </form></Modal>;
  }

  function Workspace() {
    if (!state) return null;
    const role = state.user.role;
    const navByRole = {
      buyer: ['overview', 'lots', 'saved', 'contacts', 'bookings', 'intel', 'reports', 'payments', 'notices', 'profile', 'settings'],
      seller: ['overview', 'lots', 'contacts', 'bookings', 'applications', 'notices', 'profile', 'settings'],
      inspector: ['overview', 'bookings', 'reports', 'applications', 'notices', 'profile', 'settings'],
      admin: ['overview', 'applications', 'network', 'bookings', 'reports', 'payments', 'audit', 'privacy', 'notices', 'profile', 'settings']
    };
    const names = { overview: 'overview', lots: role === 'buyer' ? 'buyerLots' : 'sellerLots', saved: 'saved', contacts: 'contacts', bookings: 'bookings', intel: 'intel', reports: 'reports', payments: 'payments', notices: 'notices', profile: 'profile', settings: 'settings', applications: 'applications', network: 'network', audit: 'audit', privacy: 'privacy' };
    const ownLots = role === 'seller' ? state.lots.filter(l => l.seller === uid) : state.lots;

    function LotGrid({ savedOnly = false }) {
      let lots = ownLots.filter(l => savedOnly ? state.saved.includes(l.id) : role !== 'seller' || l.seller === uid);
      lots = lots.filter(l => (filter.metal === 'all' || l.metal === filter.metal) && `${l.metal} ${l.hs} ${l.grade} ${l.city}`.toLowerCase().includes(filter.q.toLowerCase()));
      if (filter.sort === 'low') lots = [...lots].sort((a, b) => a.price - b.price);
      if (filter.sort === 'high') lots = [...lots].sort((a, b) => b.price - a.price);
      return (
        <>
          <div className="toolbar listing-toolbar">
            <input className="search-field" placeholder={t('search')} value={filter.q} onChange={e => setFilter(f => ({ ...f, q: e.target.value }))} />
            <select value={filter.metal} onChange={e => setFilter(f => ({ ...f, metal: e.target.value }))}><option value="all">all</option>{Object.keys(HS).map(m => <option key={m}>{m}</option>)}</select>
            <select value={filter.sort} onChange={e => setFilter(f => ({ ...f, sort: e.target.value }))}><option value="newest">newest</option><option value="low">low</option><option value="high">high</option></select>
            {role === 'seller' && <Button primary onClick={() => setModal({ type: 'lot' })}>{t('create')}</Button>}
          </div>
          {lots.length ? <div className="listing-grid">{lots.map(l => {
            const accepted = state.contacts.some(c => c.lot === l.id && c.status === 'accepted');
            const saved = state.saved.includes(l.id);
            return <article className="card" key={l.id}><img src={asset(l.photo)} alt={l.grade} /><h3>{l.grade}</h3><span className="chip">{l.status}</span> <span className="muted">HS {l.hs}</span><p>{l.city} · {l.qty} t</p><div className="metric">{money(l.price)}<small> / t</small></div><p>{l.spec}</p><div className="row">
              {role === 'seller' ? <><Button primary onClick={() => setModal({ type: 'lot', lot: l })}>{t('edit')}</Button><Button danger onClick={() => perform('withdrawLot', { id: l.id })}>{t('withdraw')}</Button></> : <>
                <Button onClick={() => perform('saveLot', { id: l.id })}>{saved ? t('unsave') : t('savedAction')}</Button>
                <Button onClick={() => perform('requestContact', { id: l.id })}>{t('request')}</Button>
                {accepted && <Button primary onClick={() => setModal({ type: 'booking', lot: l })}>{t('book')}</Button>}
              </>}
            </div></article>;
          })}</div> : <div className="empty">{t('empty')}</div>}
        </>
      );
    }

    function Dashboard() {
      const open = state.bookings.filter(b => !['cancelled', 'submitted'].includes(b.status)).length;
      const stats = role === 'buyer'
        ? [['publishedLots', state.lots.filter(l => l.status === 'published').length], ['saved', state.saved.length], ['contacts', state.contacts.length], ['reports', state.reports.length]]
        : role === 'seller'
          ? [['publishedLots', ownLots.filter(l => l.status === 'published').length], ['contacts', state.contacts.length], ['openBookings', open], ['notificationsUnread', state.notices.length]]
          : [['openBookings', open], ['reports', state.reports.length], ['payments', state.payments.length], ['notificationsUnread', state.notices.length]];
      return <><div className="stats">{stats.map(([key, value]) => <div className="stat" key={key}><span>{t(key)}</span><b>{value}</b></div>)}</div><div className="panel"><h2>{t('nextSteps')}</h2><p>{t('demoGuide')}</p></div></>;
    }

    function Content() {
      if (section === 'overview') return <Dashboard />;
      if (section === 'lots' || section === 'saved') return <LotGrid savedOnly={section === 'saved'} />;
      if (section === 'contacts') return state.contacts.length ? <div className="grid">{state.contacts.map(c => <article className="card" key={c.id}><h3>{c.status}</h3><p>{c.lot}</p>{c.details && <p>{c.details.seller.email}<br />{c.details.seller.phone}</p>}<div className="row">
        {role === 'seller' && c.status === 'requested' && <><Button primary onClick={() => perform('respondContact', { id: c.id, status: 'accepted' })}>{t('accept')}</Button><Button onClick={() => perform('respondContact', { id: c.id, status: 'declined' })}>{t('decline')}</Button></>}
      </div></article>)}</div> : <div className="empty">{t('empty')}</div>;
      if (section === 'bookings') return state.bookings.length ? <div className="grid">{state.bookings.map(b => <article className="card" key={b.id}><span className="chip">{b.status}</span><h3>{b.lotSnapshot.grade}</h3><p>{b.site} · {b.date}</p><p>{b.scope}</p><strong>{money(b.fee)}</strong><div className="row">
        {role === 'buyer' && ['paymentPending', 'paymentFailed'].includes(b.status) && <><Button primary onClick={() => perform('payInspection', { id: b.id, outcome: 'success' })}>{t('pay')}</Button><Button onClick={() => perform('payInspection', { id: b.id, outcome: 'failure' })}>{t('failPay')}</Button></>}
        {role === 'admin' && ['paid', 'declined'].includes(b.status) && <Button primary onClick={() => setModal({ type: 'assign', booking: b })}>{t('assign')}</Button>}
        {role === 'inspector' && b.status === 'assigned' && <><Button primary onClick={() => perform('respondJob', { id: b.id, status: 'accepted' })}>{t('accept')}</Button><Button onClick={() => perform('respondJob', { id: b.id, status: 'declined' })}>{t('decline')}</Button></>}
        {role === 'inspector' && b.status === 'accepted' && <Button primary onClick={() => setModal({ type: 'report', booking: b })}>{t('report')}</Button>}
        {role === 'buyer' && state.reports.find(r => r.booking === b.id && r.status === 'submitted') && <Button primary onClick={() => setModal({ type: 'viewReport', report: state.reports.find(r => r.booking === b.id) })}>{t('view')}</Button>}
      </div></article>)}</div> : <div className="empty">{t('empty')}</div>;
      if (section === 'reports') return state.reports.length ? <div className="grid">{state.reports.map(r => <article className="card" key={r.id}><span className="chip">{r.status}</span><h3>{r.lotSnapshot.grade}</h3><p>{t(r.verdict)}</p></article>)}</div> : <div className="empty">{t('empty')}</div>;
      if (section === 'intel') return state.entitled ? <div className="grid">{state.market.map(m => <article className="card" key={m.metal}><h3>{m.metal}</h3><div className="metric">{money(m.index)}</div><p>{m.date}</p></article>)}</div> : <div className="panel"><h2>{money(PLAN)} / {t('month')}</h2><p>{t('intelText')}</p><Button primary onClick={() => perform('subscribe', { outcome: 'success' })}>{t('subscribe')}</Button></div>;
      if (section === 'applications') return state.applications.length ? <div className="grid">{state.applications.map(a => <article className="card" key={a.id}><h3>{a.name}</h3><span className="chip">{a.status}</span>{role === 'admin' && a.status === 'pending' && <div className="row"><Button primary onClick={() => perform('reviewApplication', { id: a.id, status: 'approved' })}>{t('accept')}</Button><Button onClick={() => perform('reviewApplication', { id: a.id, status: 'rejected' })}>{t('decline')}</Button></div>}</article>)}</div> : <div className="empty">{t('empty')}</div>;
      if (section === 'network') return <div className="grid">{state.users.filter(u => u.role === 'inspector').map(u => <article className="card" key={u.id}><h3>{u.name}</h3><p>{u.city}</p><span className="chip">{u.available ? t('available') : t('inactive')}</span></article>)}</div>;
      if (section === 'notices') return state.notices.length ? <div className="grid">{state.notices.map(n => <article className="card" key={n.id}><h3>{t(n.key)}</h3><p>{n.at}</p>{!n.read && <Button onClick={() => perform('readNotice', { id: n.id })}>{t('read')}</Button>}</article>)}</div> : <div className="empty">{t('empty')}</div>;
      if (section === 'profile') return <Profile />;
      if (section === 'payments') return <div className="table-wrap"><table><thead><tr><th>Type</th><th>Amount</th><th>Status</th></tr></thead><tbody>{state.payments.map(p => <tr key={p.id}><td>{p.type}</td><td>{money(p.amount)}</td><td>{p.status}</td></tr>)}</tbody></table></div>;
      if (section === 'audit') return <div className="table-wrap"><table><thead><tr><th>Actor</th><th>Action</th><th>Reference</th></tr></thead><tbody>{state.audit.map(a => <tr key={a.id}><td>{a.actor}</td><td>{a.action}</td><td>{a.ref}</td></tr>)}</tbody></table></div>;
      if (section === 'privacy') return <div className="row"><Button onClick={() => perform('privacyRequest', { type: 'export' })}>{t('export')}</Button><Button danger onClick={() => perform('privacyRequest', { type: 'delete' })}>{t('delete')}</Button></div>;
      return <div className="empty">{t('empty')}</div>;
    }

    function Profile() {
      return <form className="form-grid" onSubmit={e => { e.preventDefault(); const data = Object.fromEntries(new FormData(e.currentTarget)); perform('profile', data); }}><label>{t('name')}<input name="name" defaultValue={state.user.name} /></label><label>{t('city')}<input name="city" defaultValue={state.user.city} /></label><label>{t('email')}<input name="email" type="email" defaultValue={state.user.email} /></label><label>{t('phone')}<input name="phone" defaultValue={state.user.phone} /></label><div className="wide"><Button type="submit" primary>{t('save')}</Button></div></form>;
    }

    return (
      <div className="workspace">
        <aside>
          <div className="workspace-label">{t('workspace')}</div>
          <div className="rolebox"><label htmlFor="account-select">{t('currentAccount')}</label><select id="account-select" value={uid} onChange={e => switchAccount(e.target.value)}>{state.users.map(u => <option value={u.id} key={u.id}>{u.role} · {u.name}</option>)}</select></div>
          <div className="navgroup">{navByRole[role].map(item => <button key={item} type="button" className={section === item ? 'active' : ''} onClick={() => setSection(item)}>{t(names[item] || item)}{item === 'notices' ? ` · ${state.notices.filter(n => !n.read).length}` : ''}</button>)}</div>
        </aside>
        <main className="content"><div className="headrow"><div><div className="eyebrow">{role} · {section}</div><h1>{t(names[section] || section)}</h1></div>{role === 'seller' && section === 'lots' && <Button primary onClick={() => setModal({ type: 'lot' })}>{t('create')}</Button>}<Button onClick={async () => { if (!offline) { const result = await api('state'); setState(result); } else setState(view(mem, uid)); }}>{t('refresh')}</Button></div><Content /></main>
      </div>
    );
  }

  return (
    <>
      <Header />
      {inApp && state ? <Workspace /> : <Website />}
      {notice && <div id="notice" role="status">{notice}</div>}
      <RegistrationModal />
    </>
  );
}
