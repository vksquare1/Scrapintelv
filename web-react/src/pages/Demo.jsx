import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, PrefSelect } from '../components/ui.jsx';
import { usePrefs } from '../lib/prefs.jsx';

// Independent, local fictional walkthrough. There are deliberately no account,
// marketplace, payment, notification or inspection API mutations here.
const KEY = 'scrapintel-isolated-demo-v2';
const ROLES = ['buyer','seller','inspector','admin'];
const STEPS = [
  ['seller', 'demoPublish', 'lots'], ['buyer', 'demoEnquire', 'lots'], ['seller', 'demoAcceptContact', 'contacts'],
  ['buyer', 'demoBook', 'bookings'], ['admin', 'demoQuote', 'bookings'], ['buyer', 'demoPay', 'payments'],
  ['admin', 'demoAssign', 'network'], ['inspector', 'demoReport', 'reports'], ['admin', 'demoRelease', 'reports']
];
const NAV = {
  buyer: [['lots','buyerLots','▤'], ['requirements','buyerRequirements','≡'], ['saved','saved','☆'], ['contacts','contacts','↔'], ['bookings','bookings','✓'], ['reports','reports','▥'], ['intel','intel','◫'], ['payments','payments','€']],
  seller: [['lots','sellerLots','▤'], ['requirements','buyerRequirements','≡'], ['contacts','contacts','↔'], ['bookings','bookings','✓'], ['reports','reports','▥']],
  inspector: [['bookings','bookings','✓'], ['reports','reports','▥']],
  admin: [['applications','applications','▣'], ['network','network','⇄'], ['bookings','bookings','✓'], ['reports','reports','▥'], ['payments','payments','€'], ['lots','lots','▤'], ['audit','audit','≡']]
};
const METALS = { Copper: {hs:'7404', grade:'Millberry', price:6290, image:'asset-06.jpg'}, Aluminium: {hs:'7602', grade:'6063', price:1850, image:'asset-05.jpg'}, Zinc: {hs:'7902', grade:'Die-cast', price:1250, image:'asset-04.jpg'} };
const dateSeed = () => { const date = new Date(); date.setUTCDate(date.getUTCDate()+7); return date.toISOString().slice(0,10); };
const fresh = () => ({role:'seller', page:'overview', step:0, metal:'Copper', grade:'Millberry', tonnes:24, euros:6290, saved:false, search:'', metalFilter:'all', scope:null, visit:dateSeed(), findings:null, observed:24, requirement:false, application:false, profiles:{buyer:'Example India Metals',seller:'Example Rhein Recycling',inspector:'Example Inspector',admin:'Example ScrapIntel Operations'}});
function read() {
  try {
    const data=JSON.parse(localStorage.getItem(KEY));
    if (!data || !ROLES.includes(data.role) || !Number.isInteger(data.step) || data.step<0 || data.step>STEPS.length || !METALS[data.metal]) return fresh();
    const state={...fresh(), ...data};
    const pages = ['overview','notices','profile','settings', ...NAV[state.role].map(([page])=>page)];
    if (!pages.includes(state.page)) state.page='overview';
    return state;
  } catch { return fresh(); }
}
const demoRates = { EUR:1, USD:1.08, INR:90 };
const demoLocales = { en:'en-GB', de:'de-DE', hi:'hi-IN' };
const desk = {buyer:'buyerDesk',seller:'sellerDesk',inspector:'inspectorDesk',admin:'adminDesk'};
const moduleNotes = {
  lots:'demoLotsNote', requirements:'demoRequirementsNote', saved:'demoSavedNote', contacts:'demoContactsNote', bookings:'demoBookingsNote', reports:'demoReportsNote', payments:'demoPaymentsNote', intel:'demoIntelNote', applications:'demoApplicationsNote', network:'demoNetworkNote', audit:'demoAuditNote', notices:'demoNoticesNote', profile:'demoProfileNote', settings:'demoSettingsNote'
};
function exportReport(state) {
  const data = [['sample_only','metal','grade','observed_tonnes','visit_date','scope','findings'], ['true',state.metal,state.grade,state.observed,state.visit,state.scope,state.findings]];
  const csv=data.map(row=>row.map(v=>'"'+String(v).replace(/^[\s\uFEFF]*[=+@-]|^[\t\r\n]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download='fictional-inspection-report.csv';a.click();URL.revokeObjectURL(url);
}
export default function Demo() {
  const { t, prefs, number, setPref } = usePrefs();
  const [state,setState]=useState(read);
  const {role,page,step,metal,grade,tonnes,euros,saved,search,metalFilter,visit,observed,requirement,application,profiles}=state;
  const scope=state.scope===null?t('demoScopeSeed'):state.scope;
  const findings=state.findings===null?t('demoFindingsSeed'):state.findings;
  const patch = object => setState(s=>({...s, ...object}));
  useEffect(()=>{ try { localStorage.setItem(KEY,JSON.stringify(state)); } catch {/* no persistence in private mode */} },[state]);
  const changeRole = next=>patch({role:next,page:'overview',search:'',metalFilter:'all'});
  const changePage = next=>patch({page:next});
  const reset = () => {
    if (!window.confirm(t('demoResetConfirm'))) return;
    try { localStorage.removeItem(KEY); } catch {/* reset memory too */}
    setState(fresh()); setPref('lang','en');setPref('currency','EUR');setPref('theme','light');
  };
  const money = n=>new Intl.NumberFormat(demoLocales[prefs.lang], {style:'currency',currency:prefs.currency}).format(n * demoRates[prefs.currency]);
  const metalName = name=>t('annualMetal'+name);
  const next=STEPS[step];
  const canAdvance = next && role===next[0] && (step!==0 || (grade.trim() && tonnes>0 && tonnes<=10000 && euros>0 && euros<=1000000)) && (step!==3 || (scope.trim() && visit && visit>=new Date().toISOString().slice(0,10))) && (step!==7 || (findings.trim() && observed>0 && observed<=10000));
  const advance=()=>setState(s=>s.step===step && canAdvance ? {...s,step:s.step+1} : s);
  const eventCount = step;
  const nav = [['overview','overview','⌂'], ...NAV[role], ['notices','notices','✉'],['profile','profile','♙'],['settings','settings','⚙']];
  const currentLabel=nav.find(([id])=>id===page)?.[1]||'overview';
  const currentLot=METALS[metal];
  const lotMatches= (!search.trim() || [metal, metalName(metal), currentLot.hs, grade,'Duisburg'].some(v=>v.toLowerCase().includes(search.toLowerCase()))) && (metalFilter==='all'||metalFilter===metal);
  const releaseVisible = step===STEPS.length || (role==='inspector'||role==='admin') && step>=8;
  function lotScreen(edit=false) {
    return <article className="card demo-record"><div className="row between"><span className="chip">{metalName(metal)} · HS {currentLot.hs}</span><span className="chip">{t(step>0?'published':'draft')}</span></div>
      <img className="demo-lot-image" src={'/assets/'+currentLot.image} alt={metalName(metal)} />
      <h3>{grade||'—'}</h3><p>{profiles.seller} · Duisburg</p><p><strong>{number(Number(tonnes)||0)} t</strong> · {money(Number(euros)||0)} / t</p>
      <p className="muted">{t('listingDeclaration')}</p>
      {edit && step===0 && <div className="form-grid"><label>{t('metal')}<select value={metal} onChange={e=>{const name=e.target.value;patch({metal:name,grade:METALS[name].grade,euros:METALS[name].price});}}>{Object.keys(METALS).map(name=><option key={name} value={name}>{metalName(name)}</option>)}</select></label><label>{t('grade')}<input maxLength={70} value={grade} onChange={e=>patch({grade:e.target.value})}/></label><label>{t('quantity')}<input type="number" min="1" max="10000" value={tonnes} onChange={e=>patch({tonnes:Number(e.target.value)})}/></label><label>{t('priceEur')}<input type="number" min="1" max="1000000" value={euros} onChange={e=>patch({euros:Number(e.target.value)})}/></label></div>}
      {role==='buyer' && step>0 && <Button onClick={()=>patch({saved:!saved})}>{t(saved?'unsave':'savedAction')}</Button>}
    </article>;
  }
  function workflowScreen() {
    return <section className="panel demo-workflow"><h2>{t('demoWorkflow')}</h2><p>{t('demoWorkflowHelp')}</p><ol className="demo-progress">{STEPS.map(([r,k],i)=><li className={i===step?'current':i<step?'complete':''} key={k}><span>{i<step?'✓':i+1}</span><div><strong>{t(k)}</strong><small>{t(r)}</small></div></li>)}</ol>
      {next ? <div className="demo-action"><p><strong>{t('nextRole')}: {t(next[0])}</strong></p>
        {role!==next[0] ? <Button onClick={()=>changeRole(next[0])}>{t('demoSwitchTo')} {t(next[0])}</Button> : <>
          {step===0 && page==='overview' && <p className="muted">{t('demoEditLotHelp')}</p>}
          {step===3 && <div className="form-grid"><label>{t('visitDate')}<input type="date" min={new Date().toISOString().slice(0,10)} value={visit} onChange={e=>patch({visit:e.target.value})}/></label><label>{t('scope')}<textarea value={scope} maxLength={1000} onChange={e=>patch({scope:e.target.value})}/></label></div>}
          {(step===4||step===5) && <p>{t('fee')}: <strong>{money(500)}</strong> · {t('illustrative')}</p>}
          {step===6 && <p>{t('inspector')}: <strong>{profiles.inspector}</strong> · {t('demoAvailable')}</p>}
          {step===7 && <div className="form-grid"><label>{t('observedQuantity')}<input type="number" min="1" max="10000" value={observed} onChange={e=>patch({observed:Number(e.target.value)})}/></label><label>{t('findings')}<textarea value={findings} maxLength={1000} onChange={e=>patch({findings:e.target.value})}/></label><figure className="demo-evidence"><img src={'/assets/'+currentLot.image} alt={t('evidence')}/><figcaption>{t('demoEvidence')}</figcaption></figure></div>}
          <Button primary disabled={!canAdvance} onClick={advance}>{t(next[1])}</Button>
        </>}
      </div> : <div className="callout" role="status"><h3>{t('demoReportDelivered')}</h3><p>{findings}</p><p>{t('notGuarantee')}</p></div>}
    </section>;
  }
  function bookingScreen() {
    return <article className="card"><h3>{t('inspection')} · #SAMPLE-001</h3>{step<4?<p>{t('demoBookingEmpty')}</p>:<><span className="chip">{t(step>=9?'demoReportDelivered':step>=8?'submitted':step>=7?'assigned':step>=6?'bookingPaid':step>=5?'paymentPending':'pending')}</span><dl className="facts"><div><dt>{t('visitDate')}</dt><dd>{visit}</dd></div><div><dt>{t('scope')}</dt><dd>{scope}</dd></div><div><dt>{t('fee')}</dt><dd>{money(500)} · {t('illustrative')}</dd></div>{step>=7&&<div><dt>{t('inspector')}</dt><dd>{profiles.inspector}</dd></div>}</dl></>}</article>;
  }
  function reportScreen() {
    return <article className="card"><h3>{t('reports')} · #SAMPLE-001</h3>{!releaseVisible ? <p>{t('demoReportEmpty')}</p>:<><span className="chip">{t(step>=9?'demoReportDelivered':'submitted')}</span><p>{metalName(metal)} · {grade} · {number(observed)} t</p><p>{findings}</p><p>{t('notGuarantee')}</p><img className="demo-lot-image" src={'/assets/'+currentLot.image} alt={t('evidence')} /><Button onClick={()=>exportReport({...state, scope, findings})}>{t('csv')}</Button></>}</article>;
  }
  const panels = {
    overview: <><div className="stats demo-stats">{[[t('lots'),step>0?1:0],[t('contacts'),step>=2?1:0],[t('bookings'),step>=4?1:0],[t('reports'),step>=9?1:0]].map(([label,v])=><div className="stat" key={label}><span>{label}</span><b>{v}</b></div>)}</div><div className="split demo-overview"><div>{role==='seller'?lotScreen(true):role==='buyer'&&step>0?lotScreen():role==='inspector'||role==='admin'?bookingScreen():<div className="card"><h2>{t('lots')}</h2><p>{t('demoBuyerEmpty')}</p></div>}<div className="panel"><h2>{t('help')}</h2><p>{t(role+'FeatureText')}</p></div></div>{workflowScreen()}</div></>,
    lots: <><div className="row listing-toolbar">{role!=='seller'&&<><input aria-label={t('search')} type="search" value={search} onChange={e=>patch({search:e.target.value})} placeholder={t('marketSearch')}/><select aria-label={t('metal')} value={metalFilter} onChange={e=>patch({metalFilter:e.target.value})}><option value="all">{t('all')}</option>{Object.keys(METALS).map(name=><option key={name} value={name}>{metalName(name)}</option>)}</select></>}</div>{role==='seller'||step>0&&lotMatches?lotScreen(role==='seller'):<p className="panel">{t('demoBuyerEmpty')}</p>}</>,
    saved: saved&&step>0?lotScreen():<p className="panel">{t('demoSavedEmpty')}</p>,
    requirements: <section className="card"><h2>{t('buyerRequirements')}</h2>{requirement?<><p>Example India Metals · {metalName(metal)} · {number(tonnes)} t</p><span className="chip">{t('active')}</span>{role==='buyer'&&<Button onClick={()=>patch({requirement:false})}>{t('close')}</Button>}</>:<p>{t('requirementsEmpty')}</p>}{role==='buyer'&&!requirement&&<Button primary onClick={()=>patch({requirement:true})}>{t('postRequirement')}</Button>}</section>,
    contacts: <section className="card"><h2>{t('contacts')}</h2>{step<2?<p>{t('empty')}</p>:<><span className="chip">{t(step>=3?'accepted':'pending')}</span><p>{profiles.buyer} ↔ {profiles.seller}</p><p>{step>=3?t('demoContactAccepted'):t('contactHidden')}</p></>}</section>,
    bookings: bookingScreen(),
    reports: reportScreen(),
    payments: <section className="card"><h2>{t('payments')}</h2>{step<5?<p>{t('empty')}</p>:<><p>{t('inspection')} · {money(500)}</p><span className="chip">{t(step>=6?'bookingPaid':'paymentPending')}</span><p>{t('payNote')}</p></>}</section>,
    intel: <section className="card"><h2>{t('intel')}</h2><p>{t('demoIntelNote')}</p><Link className="button" to="/trade">{t('trade')}</Link></section>,
    applications: <section className="card"><h2>{t('applications')}</h2><p>Example Germany Recycling · {t('seller')}</p><span className="chip">{t(application?'accepted':'pending')}</span>{!application&&<Button primary onClick={()=>patch({application:true})}>{t('demoApproveApplication')}</Button>}</section>,
    network: <section className="card"><h2>{t('network')}</h2><p>{profiles.inspector} · Duisburg · {metalName(metal)}</p><span className="chip">{t(step>=7?'assigned':'demoAvailable')}</span></section>,
    audit: <section className="card"><h2>{t('audit')}</h2>{eventCount===0?<p>{t('empty')}</p>:<ol>{STEPS.slice(0,step).map(([r,k])=><li key={k}>{t(k)} · {t(r)}</li>)}</ol>}</section>,
    notices: <section className="card"><h2>{t('notices')}</h2>{eventCount===0?<p>{t('empty')}</p>:<ul>{STEPS.slice(0,step).map(([r,k])=><li key={k}>{t(k)} · {t(r)}</li>)}</ul>}</section>,
    profile: <section className="card"><h2>{t('profile')}</h2><label>{t('company')}<input maxLength={80} aria-label={t('company')} value={profiles[role]} onChange={e=>patch({profiles:{...profiles,[role]:e.target.value}})}/></label><p className="muted">{t('demoProfileNote')}</p></section>,
    settings: <section className="card"><h2>{t('settings')}</h2><div className="row"><PrefSelect name="lang"/><PrefSelect name="currency"/><PrefSelect name="theme"/></div><p>{t('demoFxNote')}</p><Button danger onClick={reset}>{t('resetDemo')}</Button></section>
  };
  return <div className="portal demo-portal"><aside><Link className="logo portal-brand" to="/"><i aria-hidden="true">♻</i><div>ScrapIntel<small>{t('demoWorkspace')}</small></div></Link>
    <div className="rolebox"><label htmlFor="demo-role">{t('iAmA')}</label><select id="demo-role" value={role} onChange={e=>changeRole(e.target.value)}>{ROLES.map(r=><option key={r} value={r}>{t(r)}</option>)}</select><small>{t('demoSample')}</small></div>
    <nav className="navgroup" aria-label={t('workspace')}>{nav.map(([id,label,icon])=><Button key={id} className={page===id?'active':''} aria-current={page===id?'page':undefined} onClick={()=>changePage(id)}><span aria-hidden="true">{icon}</span>{t(label)}</Button>)}</nav>
    </aside><div className="portal-main"><header className="portal-top"><Link className="button" to="/">{t('exitDemo')}</Link><div className="row"><PrefSelect name="lang"/><PrefSelect name="currency"/><PrefSelect name="theme"/><Button onClick={reset}>{t('resetDemo')}</Button></div></header>
      <main id="main" tabIndex={-1} className="content demo-content"><div className="warning demo-warning" role="status">{t('demoSample')}</div>
        <div className="headrow"><div><div className="eyebrow">{t(role)} · {t('demoWorkspace')}</div><h1>{page==='overview'?t(desk[role]):t(currentLabel)}</h1><p className="sub">{page==='overview'?t(role+'FeatureText'):t(moduleNotes[page])}</p></div></div>
        {panels[page]}{page!=='overview'&&next&&next[0]===role&&next[2]===page&&workflowScreen()}
        <p className="muted">{t('demoFxNote')}</p>
      </main><footer className="portal-note"><span className="demo-indicator"><i/>{t('demoSample')}</span></footer>
    </div></div>;
}
