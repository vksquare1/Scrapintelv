import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { METALS, Pagination, RequirementCard, Result, useDiscovery } from '../pages/Discovery.jsx';
import { PageHead, useMember } from './Workspace.jsx';

export default function Requirements() {
  const { t } = usePrefs();
  const user = useMember();
  const [page,setPage] = useState(1);
  const [edit,setEdit] = useState(null);
  const state = useDiscovery(`/requirements?page=${page}`);
  return <>
    <PageHead title="buyerRequirements">{user.role === 'buyer' && <Button primary onClick={() => setEdit({})}>{t('postRequirement')}</Button>}</PageHead>
    {edit && <RequirementForm key={edit.id || 'new'} item={edit} close={() => setEdit(null)} saved={() => {setEdit(null);state.retry();}} />}
    <Result state={state} empty="requirementsEmpty">{data => <><div className="listing-grid">{data.items.map(item =>
      <RequirementCard key={item.id} item={item} actions={user.role === 'buyer' && <><Button onClick={() => setEdit(item)}>{t('edit')}</Button><Matches item={item} /></>} />
    )}</div><Pagination data={data} change={setPage} /></>}</Result>
  </>;
}

function RequirementForm({ item, close, saved }) {
  const { t, metal } = usePrefs();
  const { call } = useAuth();
  const form = useForm(async data => {
    const body = {...data,quantity_kg: Math.round(Number(data.quantity_kg)*1000),target_cents:data.target_cents ? Math.round(Number(data.target_cents)*100) : null,public:data.public === 'yes'};
    if(item.id) body.version=item.version;
    await call(item.id?`/requirements/${item.id}`:'/requirements',{method:item.id?'PUT':'POST',data:body}); saved();
  });
  const input=(key,label,type='text',extra={}) => <label>{t(label)}<input name={key} type={type} required {...extra} /></label>;
  return <section className="panel"><h2>{t(item.id?'edit':'postRequirement')}</h2><form className="form-grid" onSubmit={form.onSubmit}>
    <label>{t('metal')}<select name="metal" defaultValue={item.metal || METALS[0]}>{METALS.map(m => <option value={m} key={m}>{metal(m)}</option>)}</select></label>
    {input('grade','grade','text',{maxLength:100,defaultValue:item.grade})}
    {input('quantity_kg','quantity','number',{min:0.001,max:1000000,step:0.001,defaultValue:item.quantity_kg?item.quantity_kg/1000:''})}
    {input('destination','destinationPort','text',{maxLength:100,defaultValue:item.destination})}
    {input('contamination','acceptableContamination','text',{required:false,maxLength:100,defaultValue:item.contamination})}
    {input('needed_by','neededBy','date',{defaultValue:item.needed_by})}
    {input('target_cents','targetPrice','number',{required:false,min:.01,max:1000000,step:.01,defaultValue:item.target_cents?item.target_cents/100:''})}
    <label>{t('status')}<select name="status" defaultValue={item.status || 'open'}><option value="open">{t('reqOpen')}</option><option value="paused">{t('reqPaused')}</option><option value="closed">{t('reqClosed')}</option></select></label>
    <label>{t('publicRequirement')}<select name="public" defaultValue={item.public?'yes':'no'}><option value="no">{t('no')}</option><option value="yes">{t('yes')}</option></select></label>
    {form.error && <p className="form-error" role="alert">{t(form.error)}</p>}
    <div className="wide row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button><Button onClick={close}>{t('cancel')}</Button></div>
  </form></section>;
}

function Matches({ item }) {
  const { t, number } = usePrefs();
  const [open,setOpen]=useState(false);
  return <><Button aria-expanded={open} onClick={() => setOpen(v=>!v)}>{t('matches')}</Button>{open && <MatchList item={item} number={number} />}</>;
}
function MatchList({ item, number }) {
  const { t } = usePrefs();
  const state=useDiscovery(`/requirements/${item.id}/matches`);
  return <Result state={state}>{data => <div><p>{t('matchReason')}</p>{data.length ? <ul>{data.map(lot=><li key={lot.id}>{lot.grade} · {lot.city} · {number(lot.quantity_kg/1000)} t <Link to="/app/lots">{t('view')}</Link></li>)}</ul> : <p>{t('nothingFound')}</p>}</div>}</Result>;
}
