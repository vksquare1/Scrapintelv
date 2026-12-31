import { useRef, useState } from 'react';

/** Submission state for a form: blocks double submits and holds the errors the API returned. */
export function useForm(send) {
  const [state, setState] = useState({ busy: false, error: '', fields: {} });
  const running = useRef(false);

  async function onSubmit(event) {
    event.preventDefault();
    if (running.current) return;
    const form = event.currentTarget;
    running.current = true;
    setState({ busy: true, error: '', fields: {} });
    try {
      const data = Object.fromEntries(new FormData(form, event.nativeEvent.submitter));
      if ('repeat' in data) {
        if (data.repeat !== data.password) throw { key: 'checkFields', fields: { repeat: 'passwordMismatch' } };
        delete data.repeat;
      }
      await send(data, form);
      setState({ busy: false, error: '', fields: {} });
    } catch (error) {
      const fields = error.fields || {};
      setState({ busy: false, error: error.key || 'serverError', fields });
      if (!error.key) console.error(error);
      [...form.elements].find(e => fields[e.name])?.focus();
    } finally {
      running.current = false;
    }
  }
  return { ...state, onSubmit };
}
