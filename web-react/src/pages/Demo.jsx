import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, PrefSelect } from '../components/ui.jsx';
import { usePrefs } from '../lib/prefs.jsx';

// Isolated walkthrough: no mutations, authentication, payment or messaging API calls.
const STEPS = [
  ['seller', 'demoPublish'], ['buyer', 'demoEnquire'], ['seller', 'demoAcceptContact'],
  ['buyer', 'demoBook'], ['admin', 'demoQuote'], ['buyer', 'demoPay'],
  ['admin', 'demoAssign'], ['inspector', 'demoReport'], ['admin', 'demoRelease']
];
export default function Demo() {
  const { t, money, metal, setPref } = usePrefs();
  const [role,setRole]=useState('seller');
  const [step,setStep]=useState(0);
  const [grade,setGrade]=useState('Millberry');
  const [tonnes,setTonnes]=useState(24);
  const [findings,setFindings]=useState('Observed sample matched the declared grade. Visual check only.');
  const reset = () => {
    if (!window.confirm(t('demoResetConfirm'))) return;
    setRole('seller');setStep(0);setGrade('Millberry');setTonnes(24);
    setFindings('Observed sample matched the declared grade. Visual check only.');
    setPref('lang','en');setPref('currency','EUR');setPref('theme','light');
  };
  return <><header className="top"><Link className="logo" to="/">ScrapIntel</Link><div className="controls"><PrefSelect name="lang"/><PrefSelect name="currency"/><PrefSelect name="theme"/><Link className="button" to="/login">{t('exitDemo')}</Link></div></header>
    <main id="main" className="wrap" tabIndex={-1}><div className="warning" role="status">{t('demoSample')}</div><h1>{t('demoWorkspace')}</h1>
      <div className="row"><label>{t('iAmA')} <select value={role} onChange={e=>setRole(e.target.value)}>{['buyer','seller','inspector','admin'].map(r=><option key={r} value={r}>{t(r)}</option>)}</select></label><Button onClick={reset}>{t('resetDemo')}</Button></div>
      <div className="split"><section className="panel"><h2>{t('lots')}</h2><img className="demo-lot-image" src="/assets/asset-06.jpg" alt={metal('Copper')}/><p>{metal('Copper')} · {grade} · {tonnes} t · Duisburg</p><p>{money(629000)} / t</p>
        {role==='seller' && step===0 && <><label>{t('grade')} <input value={grade} onChange={e=>setGrade(e.target.value)} /></label><label>{t('quantity')} <input type="number" min="1" value={tonnes} onChange={e=>setTonnes(Number(e.target.value))}/></label></>}
      </section><section className="panel"><h2>{t('demoWorkflow')}</h2><ol>{STEPS.map(([r,k],i)=><li key={k}>{i<step?'✓ ':''}{t(k)} · {t(r)}</li>)}</ol>
        {step<STEPS.length ? <><p>{t('nextRole')}: {t(STEPS[step][0])}</p>
          {role==='inspector' && step===7 && <label>{t('findings')}<textarea value={findings} onChange={e=>setFindings(e.target.value)} /></label>}
          <Button primary disabled={role!==STEPS[step][0] || !grade.trim() || tonnes<=0 || (step===7 && !findings.trim())} onClick={()=>setStep(s=>s+1)}>{t(STEPS[step][1])}</Button></> :
          <div className="callout"><h3>{t('demoReportDelivered')}</h3><p>{findings}</p><p>{t('notGuarantee')}</p></div>}
      </section></div>
    </main></>;
}
