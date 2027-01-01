import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../components/ui.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { Result, useDiscovery } from './Discovery.jsx';
import { ANNUAL_TRADE, REPORTED_TRADE_AS_OF } from '../data/reportedAnnualTrade.js';

const HS = [['7902','Zinc'], ['7602','Aluminium'], ['7404','Copper']];

// Published historical year-end observations are independent of marketplace/demo records.
// Keep this snapshot separate from the optional, operator-imported monthly API.
export function AnnualTrade() {
  const { t, number, day } = usePrefs();
  const byMetal = [...HS].reverse();
  const max = Math.max(1, ...ANNUAL_TRADE.map(r => r.kg === null ? 0 : r.kg / 1000));
  const tonne = r => r.kg === null ? t('annualNotAvailable') : `${number(r.kg / 1000)} t`;
  const usd = r => r.usd === null ? t('annualNotAvailable') : `USD ${number(r.usd)}`;
  function download() {
    const header = 'reporter,flow,partner,year,hs4,hs6,quantity_kg,value_usd,source_url,snapshot_checked';
    const csv = [header, ...ANNUAL_TRADE.map(r => ['Germany','Exports','India',r.year,r.hs,`${r.hs}00`,r.kg ?? '',r.usd ?? '',r.source ?? '',REPORTED_TRADE_AS_OF].join(','))].join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type:'text/csv;charset=utf-8' }));
    const a = document.createElement('a'); a.href = url; a.download = 'germany-india-annual-scrap-exports.csv'; a.click(); URL.revokeObjectURL(url);
  }
  return <section className="panel annual-trade" aria-labelledby="annual-trade-title">
    <div className="headrow"><div><h2 id="annual-trade-title">{t('annualReportedTrade')}</h2><p>{t('annualTradeContext')}</p></div><Button onClick={download}>{t('csv')}</Button></div>
    <p className="muted">{t('annualTradeSource')} · {t('annualChecked')} {day(REPORTED_TRADE_AS_OF)}</p>
    <p className="muted">{t('annualTradeUnits')}</p>
    <div className="grid3 annual-chart-grid">
      {byMetal.map(([hs, name], i) => <article className="card annual-chart" key={hs}>
        <h3>{t(`annualMetal${name}`)} · HS {hs}</h3>
        <div className="bar-stack">
          {ANNUAL_TRADE.filter(r => r.hs === hs).map(r => <div className="annual-bar-row" key={r.year}>
            <span>{r.year}</span><div className="annual-bar-track" aria-hidden="true">{r.kg !== null && <meter className={`annual-bar metal-${i}`} min={0} max={max} value={r.kg/1000}/>}</div><b>{tonne(r)}</b>
          </div>)}
        </div>
      </article>)}
    </div>
    <div className="trade-table annual-table"><table aria-label={t('annualReportedTrade')}><thead><tr>
      <th scope="col">{t('annualYear')}</th><th scope="col">{t('metal')} / HS</th><th scope="col">{t('quantity')}</th><th scope="col">{t('annualValueUsd')}</th><th scope="col">{t('source')}</th>
    </tr></thead><tbody>{ANNUAL_TRADE.map(r => <tr key={`${r.year}-${r.hs}`} data-year={r.year} data-hs={r.hs}>
      <th scope="row">{r.year}</th><td>{t(`annualMetal${HS.find(([hs])=>hs===r.hs)[1]}`)} · {r.hs}00</td><td>{tonne(r)}</td><td>{usd(r)}</td><td>{r.source ? <a href={r.source} target="_blank" rel="noreferrer" aria-label={`WITS · ${r.year} · HS ${r.hs}00`}>WITS</a> : '—'}</td>
    </tr>)}</tbody></table></div>
    <p className="muted">{t('annualTradeLimitations')}</p>
  </section>;
}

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
  return <><AnnualTrade /><section className="panel"><h2>{t('monthlyReportedTrade')}</h2><p>{t('reportedTradeDisclaimer')}</p>
    <div className="row"><label>{t('metal')} <select value={hs} onChange={e=>setHs(e.target.value)}>{HS.map(([code,m])=><option key={code} value={code}>{metal(m)} · HS {code}</option>)}</select></label>
      <label>{t('historyMonths')} <select value={months} onChange={e=>setMonths(Number(e.target.value))}>{[12,36,60].map(m=><option key={m}>{m}</option>)}</select></label></div>
    <p><a href="https://comtrade.un.org/en/" target="_blank" rel="noreferrer">UN Comtrade</a> · {t('manualSource')}</p>
    <Result state={state.error === 'notFound' ? {...state,error:'tradeUnavailable'} : state} empty="tradeUnavailable">{data => {
      const rows=data.items, max=Math.max(1,...rows.map(r=>r.tonnes??0));
      const lastImport=rows.map(r=>r.imported_at).filter(Boolean).sort().at(-1);
      return <><p>{t('lastImport')}: {lastImport?day(lastImport):'—'}</p><Button onClick={()=>download(rows)}>{t('csv')}</Button>
        <div className="trade-table"><table><thead><tr><th scope="col">{t('period')}</th><th scope="col">{t('quantity')}</th><th scope="col">{t('estimatedWeight')}</th><th scope="col">{t('volume')}</th></tr></thead>
          <tbody>{rows.map(r=><tr key={r.period}><th scope="row">{r.period.slice(0,7)}</th><td>{r.tonnes===null?t('missingData'):`${number(r.tonnes)} t`}</td><td>{r.estimated===null?'—':t(r.estimated?'yes':'no')}</td>
          <td>{r.tonnes===null?'—':<meter min={0} max={max} value={r.tonnes} aria-label={`${r.period}: ${number(r.tonnes)} t`}/>}</td></tr>)}</tbody></table></div></>;
    }}</Result>
  </section></>;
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
