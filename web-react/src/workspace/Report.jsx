import { useState } from 'react';
import { Button, Field } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { usePhotoUpload } from '../lib/usePhotoUpload.js';

const VERDICTS = ['conforms', 'variance', 'inconclusive'];
const MAX_PHOTOS = 6;

function Photos({ ids, onRemove }) {
  const { t } = usePrefs();
  return (
    <div className="photo-strip">{ids.map((id, i) => (
      <figure key={id}>
        <a href={`/api/photos/${id}`} target="_blank" rel="noreferrer"><img src={`/api/photos/${id}`} alt={`${t('evidence')} ${i + 1}`} /></a>
        {onRemove && <Button onClick={() => onRemove(id)} aria-label={`${t('removePhoto')} ${i + 1}`}>{t('removePhoto')}</Button>}
      </figure>
    ))}</div>
  );
}

export function ReportView({ booking }) {
  const { t, number, dateTime } = usePrefs();
  const { report } = booking;
  const facts = [
    ['verdict', report.verdict && t(report.verdict)], ['observed', report.observed],
    ['observedQuantity', report.quantity_kg !== null && number(report.quantity_kg / 1000)],
    ['contamination', report.contamination], ['method', report.method], ['findings', report.findings]
  ];
  return (
    <div className="panel">
      <div className="row between"><h2>{t('reports')}</h2>{report.status === 'submitted'
        ? <a className="button primary" href={`/api/bookings/${booking.id}/report.pdf`} download>{t('downloadPdf')}</a> : <span className="chip">{t('draft')}</span>}</div>
      {report.submitted_at && <p className="muted">{dateTime(report.submitted_at)}</p>}
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{t(k)}</dt><dd className="preline">{v || '–'}</dd></div>)}</dl>
      <Photos ids={report.photo_ids} />
      <p className="muted">{t('notGuarantee')}</p>
    </div>
  );
}

export function ReportForm({ booking, onChange, reload }) {
  const { t } = usePrefs();
  const { call } = useAuth();
  const draft = booking.report;
  const [photos, setPhotos] = useState(draft?.photo_ids || []);
  const [uploading, setUploading] = useState(false);
  const [saved, setSaved] = useState(false);
  const upload = usePhotoUpload(id => setPhotos(ids => [...ids, id]), setUploading);

  const form = useForm(async ({ action, ...data }) => {
    setSaved(false);
    if (action === 'submit' && !window.confirm(t('submitConfirm'))) return;
    const body = {
      ...data,
      quantity_kg: data.quantity_kg === '' ? null : Math.round(Number(data.quantity_kg) * 1000),
      verdict: data.verdict || null,
      photo_ids: photos,
      version: draft?.version ?? 0
    };
    const path = `/bookings/${booking.id}/report`;
    onChange(await (action === 'submit' ? call(`${path}/submit`, { method: 'POST', data: body }) : call(path, { method: 'PUT', data: body })));
    setSaved(true);
  });
  const area = (name, label, maxLength, wide) => <Field form={form} name={name} label={t(label)} as="textarea" rows={3} wide={wide} required={false} maxLength={maxLength} defaultValue={draft?.[name]} />;
  const photoProblem = upload.error || form.fields.photo_ids;

  return (
    <div className="panel"><h2>{t('report')}</h2><p className="muted">{t('notGuarantee')}</p>
      <form className="form-grid" onSubmit={form.onSubmit}>
        {area('observed', 'observed', 1500, true)}
        <Field form={form} name="quantity_kg" label={t('observedQuantity')} type="number" min="0" max="1000000" step="0.001" required={false} defaultValue={draft?.quantity_kg != null ? draft.quantity_kg / 1000 : ''} />
        <Field form={form} name="verdict" label={t('verdict')} as="select" required={false} defaultValue={draft?.verdict || ''}>
          <option value="">{t('choose')}</option>{VERDICTS.map(v => <option key={v} value={v}>{t(v)}</option>)}
        </Field>
        {area('contamination', 'contamination', 500)}
        {area('method', 'method', 500)}
        {area('findings', 'findings', 2000, true)}
        <div className="field wide">
          <label htmlFor="report-photo">{t('evidence')}</label>
          <Photos ids={photos} onRemove={id => setPhotos(ids => ids.filter(i => i !== id))} />
          <input id="report-photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={upload.choose} disabled={uploading || photos.length >= MAX_PHOTOS} aria-describedby="report-photo-note" />
          <small id="report-photo-note" role="status" className={photoProblem ? 'field-error' : 'muted'}>{t(uploading ? 'uploading' : photoProblem || 'evidenceHint')}</small>
        </div>
        <div className="wide" role="alert">{form.error && <div className="form-error">{t(form.error)} {form.error === 'versionConflict' && <Button onClick={reload}>{t('reload')}</Button>}</div>}</div>
        <div className="wide row">
          <Button type="submit" name="action" value="draft" disabled={form.busy || uploading}>{t('saveDraft')}</Button>
          <Button type="submit" name="action" value="submit" primary disabled={form.busy || uploading}>{t('submitReport')}</Button>
          <span role="status">{saved && t('draftSaved')}</span>
        </div>
      </form>
    </div>
  );
}
