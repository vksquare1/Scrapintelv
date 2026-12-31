import { useId, useLayoutEffect, useRef } from 'react';
import { usePrefs } from '../lib/prefs.jsx';

export function Button({ primary, danger, type = 'button', className = '', ...rest }) {
  return <button type={type} className={`${primary ? 'primary' : ''} ${danger ? 'danger' : ''} ${className}`.trim()} {...rest} />;
}

/** The same records as on the page, without its filters. */
export function ExportLinks({ name }) {
  const { t } = usePrefs();
  return <>{['csv', 'xlsx'].map(kind => <a className="button" key={kind} href={`/api/export/${name}.${kind}`} download>{t(kind)}</a>)}</>;
}

export function Field({ label, name, form, hint, wide, as: Tag = 'input', required = true, children, ...rest }) {
  const { t } = usePrefs();
  const id = useId();
  const problem = form?.fields[name];
  const note = problem ? t(problem) : hint;
  return (
    <div className={`field ${wide ? 'wide' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <Tag id={id} name={name} required={required} aria-invalid={problem ? true : undefined} aria-describedby={note ? `${id}-note` : undefined} {...rest}>{children}</Tag>
      {note && <small id={`${id}-note`} className={problem ? 'field-error' : 'muted'}>{note}</small>}
    </div>
  );
}

export function FormError({ form, children }) {
  const { t } = usePrefs();
  return <div className="wide" role="alert">{form.error && <div className="form-error">{t(form.error)}{children}</div>}</div>;
}

export function Modal({ title, onClose, children }) {
  const { t } = usePrefs();
  const dialog = useRef(null);
  // Layout effect: closing must happen before React removes the dialog, or the focus is lost.
  useLayoutEffect(() => {
    // The native dialog provides focus trapping, Escape and focus return.
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);
  return (
    <dialog ref={dialog} className="react-modal" aria-label={title} onCancel={e => { e.preventDefault(); onClose(); }}>
      <div className="row between"><h2>{title}</h2><Button onClick={onClose}>{t('close')}</Button></div>
      {children}
    </dialog>
  );
}

export function PrefSelect({ name, ...rest }) {
  const { prefs, setPref, t } = usePrefs();
  const options = {
    lang: [['en', 'English'], ['de', 'Deutsch'], ['hi', 'हिन्दी']],
    currency: [['EUR', 'EUR'], ['USD', 'USD'], ['INR', 'INR']],
    theme: [['light', t('light')], ['dark', t('dark')]]
  }[name];
  return (
    <select aria-label={t(name === 'lang' ? 'language' : name)} value={prefs[name]} onChange={e => setPref(name, e.target.value)} {...rest}>
      {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
  );
}
