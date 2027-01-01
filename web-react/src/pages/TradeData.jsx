import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../components/ui.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { Result, useDiscovery } from './Discovery.jsx';

const HS = [['7902','Zinc'], ['7602','Aluminium'], ['7404','Copper']];

export function TradeData() {
  const { t, metal, number, day } = usePrefs();
  const [hs,setHs]=useState('7902');
  const [months,setMonths]=useState(12);
  const state=useDiscovery(`/public/trade?hs=${hs}&months=${months}`);
  function download(rows) {
    const csv=['reporter,flow,partner,hs,period,net_weight_kg,tonnes,estimated',...rows.map(r=>['Germany','Exports','India',hs,r.period,r.net_weight_kg??'',r.tonnes??'',r.estimated??''].join(','))].join('\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download=`reported-exports-${hs}.csv`;a.click();URL.revokeObjectURL(url);
  }
  return <section className="panel"><h2>{t('reportedExports')}</h2><p>{t('reportedTradeDisclaimer')}</p>
    <div className="row"><label>{t('metal')} <select value={hs} onChange={e=>setHs(e.target.value)}>{HS.map(([code,m])=><option key={code} value={code}>{metal(m)} · HS {code}</option>)}</select></label>
      <label>{t('historyMonths')} <select value={months} onChange={e=>setMonths(Number(e.target.value))}>{[12,36,60].map(m=><option key={m}>{m}</option>)}</select></label></div>
    <p><a href="https://comtrade.un.org/en/" target="_blank" rel="noreferrer">UN Comtrade</a> · {t('manualSource')}</p>
    <Result state={state} empty="tradeUnavailable">{data => {
      const rows=data.items, max=Math.max(1,...rows.map(r=>r.tonnes??0));
      const lastImport=rows.map(r=>r.imported_at).filter(Boolean).sort().at(-1);
      return <><p>{t('lastImport')}: {lastImport?day(lastImport):'—'}</p><Button onClick={()=>download(rows)}>{t('csv')}</Button>
        <div className="trade-table"><table><thead><tr><th scope="col">{t('period')}</th><th scope="col">{t('quantity')}</th><th scope="col">{t('estimatedWeight')}</th><th scope="col">{t('volume')}</th></tr></thead>
          <tbody>{rows.map(r=><tr key={r.period}><th scope="row">{r.period.slice(0,7)}</th><td>{r.tonnes===null?t('missingData'):`${number(r.tonnes)} t`}</td><td>{r.estimated===null?'—':t(r.estimated?'yes':'no')}</td>
          <td>{r.tonnes===null?'—':<meter min={0} max={max} value={r.tonnes} aria-label={`${r.period}: ${number(r.tonnes)} t`}/>}</td></tr>)}</tbody></table></div></>;
    }}</Result>
  </section>;
}
export function TradeSummary() {
  const { t, metal, number } = usePrefs();
  const [hs,setHs]=useState('7902');
  const state=useDiscovery(`/public/trade?hs=${hs}&months=2`);
  return <div className="panel"><label>{t('reportedExports')} <select value={hs} onChange={e=>setHs(e.target.value)}>{HS.map(([code,m])=><option value={code} key={code}>{metal(m)}</option>)}</select></label>
    <Result state={state} empty="tradeUnavailable">{data=>{
      const current=data.items.at(-1), previous=data.items.at(-2);
      const change=previous?.tonnes>0 && current?.tonnes!==null ? (current.tonnes/previous.tonnes-1)*100:null;
      return <p>{current.period.slice(0,7)} · {number(current.tonnes)} t {change===null?'':`· ${number(change)}%`}</p>;
    }}</Result><Link to="/trade">{t('trade')}</Link></div>;
}
