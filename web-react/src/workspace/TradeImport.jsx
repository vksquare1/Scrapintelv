import { useState } from 'react';
import { Button } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { PageHead } from './Workspace.jsx';

// Deliberately strict normalized CSV. Never guess column order, units or trade direction.
function parse(text) {
  const rows=text.trim().split(/\r?\n/).map(line=>line.split(',').map(v=>v.trim()));
  const header='hs,period,net_weight_kg,estimated';
  if(rows.shift()?.join(',')!==header || !rows.length || rows.length>600) throw new Error('tradeCsvInvalid');
  return rows.map(([hs,period,kg,estimated,...extra])=>{
    if(extra.length || !['7404','7602','7902'].includes(hs) || !/^\d{4}-\d{2}-01$/.test(period) || !/^\d+$/.test(kg) || !['true','false'].includes(estimated)) throw new Error('tradeCsvInvalid');
    return {hs,period,net_weight_kg:Number(kg),estimated:estimated==='true'};
  });
}
export default function TradeImport() {
  const {t}=usePrefs();const {call}=useAuth();
  const [file,setFile]=useState(null), [consent,setConsent]=useState(false), [busy,setBusy]=useState(false), [error,setError]=useState(''), [result,setResult]=useState(null);
  async function submit(e) {
    e.preventDefault();setBusy(true);setError('');setResult(null);
    try {
      if(!file || file.size>200000 || !consent) throw new Error('tradeCsvInvalid');
      const rows=parse(await file.text());
      setResult(await call('/admin/trade/import',{method:'POST',data:{reporter:'Germany',flow:'Exports',partner:'India',rows}}));
    } catch(e) {setError(e.key|| (e.message==='tradeCsvInvalid'?e.message:'serverError'));}finally{setBusy(false);}
  }
  return <><PageHead title="tradeImport"/><section className="panel"><p>{t('tradeCsvInstructions')}</p><code>hs,period,net_weight_kg,estimated</code><form className="form-stack" onSubmit={submit}>
    <label>{t('csv')} <input type="file" accept=".csv,text/csv" onChange={e=>setFile(e.target.files[0])} required /></label>
    <label><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} required /> {t('tradeConfirmSource')}</label>
    <Button primary type="submit" disabled={busy}>{t('tradeImport')}</Button>
    {error && <p role="alert">{t(error)}</p>}{result && <p role="status">{t('tradeImportResult')}: {result.inserted} / {result.revised} / {result.unchanged}</p>}
  </form></section></>;
}
