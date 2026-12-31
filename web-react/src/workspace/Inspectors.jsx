import { useEffect, useState } from 'react';
import { Button, FormError } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { PageHead } from './Workspace.jsx';

/** Loads one resource when the page opens. */
export function useResource(path) {
  const { call } = useAuth();
  const [state, setState] = useState({ data: null, error: '' });
  const load = () => call(path).then(data => setState({ data, error: '' }), e => setState({ data: null, error: e.key || 'serverError' }));
  useEffect(() => { load(); }, [path]);
  return { ...state, load, set: data => setState({ data, error: '' }) };
}

export function LoadState({ resource }) {
  const { t } = usePrefs();
  if (resource.error) return <div className="form-error" role="alert">{t(resource.error)} <Button onClick={resource.load}>{t('tryAgain')}</Button></div>;
  return resource.data ? null : <p role="status">{t('loading')}</p>;
}

export function Network() {
  const { t, metal } = usePrefs();
  const inspectors = useResource('/admin/inspectors');
  return (
    <>
      <PageHead title="network"><Button onClick={inspectors.load}>{t('refresh')}</Button></PageHead>
      <LoadState resource={inspectors} />
      {inspectors.data?.length === 0 && <div className="empty">{t('empty')}</div>}
      <div className="grid">{inspectors.data?.map(i => (
        <article className="card" key={i.id}>
          <span className="chip">{t(i.available ? 'available' : 'inactive')}</span>
          <h2 className="card-title">{i.name}</h2><p>{i.city}</p><p>{i.metals.map(m => metal(m)).join(' · ')}</p><p>{t('openJobs')}: {i.open_jobs}</p>
        </article>
      ))}</div>
    </>
  );
}

export function Availability() {
  const { t, allMetals, metal } = usePrefs();
  const { call } = useAuth();
  const settings = useResource('/inspector/settings');
  const [saved, setSaved] = useState(false);
  const form = useForm(async (_, element) => {
    setSaved(false);
    const data = new FormData(element);
    settings.set(await call('/inspector/settings', { method: 'PUT', data: { available: data.has('available'), metals: data.getAll('metals') } }));
    setSaved(true);
  });
  return (
    <div className="panel"><h2>{t('availability')}</h2>
      <LoadState resource={settings} />
      {settings.data && (
        <form className="form-stack" onSubmit={form.onSubmit}>
          <label className="check"><input type="checkbox" name="available" defaultChecked={settings.data.available} /> {t('availableForJobs')}</label>
          <fieldset className="checks"><legend>{t('myMetals')}</legend>
            {allMetals.filter(m => m.active || settings.data.metals.includes(m.code)).map(({ code: m }) => <label className="check" key={m}><input type="checkbox" name="metals" value={m} defaultChecked={settings.data.metals.includes(m)} /> {metal(m)}</label>)}
          </fieldset>
          {form.fields.metals && <small className="field-error">{t('required')}</small>}
          <FormError form={form} />
          <div className="row"><Button type="submit" primary disabled={form.busy}>{t('save')}</Button><span role="status">{saved && t('success')}</span></div>
        </form>
      )}
    </div>
  );
}
