import { useState } from 'react';
import { Button, Field, FormError, Modal } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { LoadState, useResource } from './Inspectors.jsx';
import { PageHead } from './Workspace.jsx';

/** Administrator: the metals, fees and exchange rates that the website and the portal use. */
export function Catalogue() {
  const { t, prefs, refreshCatalogue } = usePrefs();
  const catalogue = useResource('/admin/catalogue');
  const [editing, setEditing] = useState(null); // A metal, or {} for a new one.
  const [saved, setSaved] = useState('');
  const reload = () => {
    catalogue.load();
    refreshCatalogue().catch(() => {}); // Loaded again when the person returns to the tab.
  };
  const done = part => { setEditing(null); setSaved(part); reload(); };
  return (
    <>
      <PageHead title="catalogue" />
      <LoadState resource={catalogue} />
      {catalogue.data && <>
        <section className="panel">
          <div className="row between"><h2>{t('metals')}</h2><Button primary onClick={() => { setSaved(''); setEditing({}); }}>{t('addMetal')}</Button></div>
          <p className="muted">{t('metalsText')}</p>
          <p role="status">{saved === 'metal' && t('success')}</p>
          <div className="table-wrap"><table>
            <thead><tr>{['metal', 'hsCode', 'status', 'actions'].map(k => <th key={k}>{t(k)}</th>)}</tr></thead>
            <tbody>{catalogue.data.metals.map(m => {
              const name = m[`name_${prefs.lang}`];
              return <tr key={m.code}><td>{name}</td><td>{m.hs}</td><td><span className="chip">{t(m.active ? 'switchedOn' : 'switchedOff')}</span></td>
                <td><Button aria-label={`${t('edit')}: ${name}`} onClick={() => { setSaved(''); setEditing(m); }}>{t('edit')}</Button></td></tr>;
            })}</tbody>
          </table></div>
        </section>
        <section className="panel">
          <h2>{t('feesTitle')}</h2><p className="muted">{t('feesText')}</p>
          <FeesForm key={catalogue.data.fees.version} fees={catalogue.data.fees} onStart={() => setSaved('')} onSaved={() => done('fees')} reload={reload} />
          <p role="status">{saved === 'fees' && t('success')}</p>
        </section>
      </>}
      {editing && <MetalDialog metal={editing} onClose={() => setEditing(null)} onSaved={() => done('metal')} reload={() => { setEditing(null); reload(); }} />}
    </>
  );
}

function SaveError({ form, reload }) {
  const { t } = usePrefs();
  return <FormError form={form}>{form.error === 'versionConflict' && <> <Button onClick={reload}>{t('reload')}</Button></>}</FormError>;
}

function MetalDialog({ metal, onClose, onSaved, reload }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const form = useForm(async data => {
    const body = { ...data, active: 'active' in data };
    if (metal.code) await call(`/admin/metals/${metal.code}`, { method: 'PUT', data: { ...body, version: metal.version } });
    else await call('/admin/metals', { method: 'POST', data: body });
    onSaved();
  });
  return (
    <Modal title={t(metal.code ? 'editMetal' : 'addMetal')} onClose={onClose}>
      <form className="form-grid" onSubmit={form.onSubmit}>
        {[['name_en', 'nameEn'], ['name_de', 'nameDe'], ['name_hi', 'nameHi']].map(([name, label]) =>
          <Field key={name} form={form} name={name} label={t(label)} defaultValue={metal[name]} minLength={2} maxLength={60} />)}
        <Field form={form} name="hs" label={t('hsCode')} hint={t('hsHint')} defaultValue={metal.hs} inputMode="numeric" pattern="\d{4,10}" maxLength={10} />
        <Field form={form} name="synonyms" label={t('synonyms')} hint={t('synonymsHint')} defaultValue={metal.synonyms} maxLength={200} required={false} wide />
        <label className="check wide"><input type="checkbox" name="active" defaultChecked={metal.active ?? true} /> {t('metalActive')}</label>
        <SaveError form={form} reload={reload} />
        <div className="wide row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button><Button onClick={onClose}>{t('cancel')}</Button></div>
      </form>
    </Modal>
  );
}

function FeesForm({ fees, onStart, onSaved, reload }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const form = useForm(async data => {
    onStart();
    await call('/admin/fees', {
      method: 'PUT',
      data: {
        inspection_fee_cents: Math.round(Number(data.inspection_fee_cents) * 100),
        plan_cents: Math.round(Number(data.plan_cents) * 100),
        usd_rate: Number(data.usd_rate),
        inr_rate: Number(data.inr_rate),
        rates_date: data.rates_date,
        version: fees.version
      }
    });
    onSaved();
  });
  const euros = { type: 'number', min: '0.01', max: '1000000', step: '0.01' };
  const rate = { type: 'number', min: '0.0001', max: '100000', step: 'any' };
  return (
    <form className="form-grid" onSubmit={form.onSubmit}>
      <Field form={form} name="inspection_fee_cents" label={t('inspectionFee')} defaultValue={fees.inspection_fee_cents / 100} {...euros} />
      <Field form={form} name="plan_cents" label={t('planFee')} defaultValue={fees.plan_cents / 100} {...euros} />
      <Field form={form} name="usd_rate" label={t('usdRate')} defaultValue={fees.usd_rate} {...rate} />
      <Field form={form} name="inr_rate" label={t('inrRate')} defaultValue={fees.inr_rate} {...rate} />
      <Field form={form} name="rates_date" label={t('ratesDate')} type="date" defaultValue={fees.rates_date} />
      <SaveError form={form} reload={reload} />
      <div className="wide row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button></div>
    </form>
  );
}
