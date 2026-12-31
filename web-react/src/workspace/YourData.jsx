import { Button, Field, FormError } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';
import { useAction } from '../lib/useList.jsx';
import { LoadState, useResource } from './Inspectors.jsx';
import { useMember } from './Workspace.jsx';

/** Settings: a copy of your own data, and asking for the account to be deleted. */
export function YourData() {
  const { t } = usePrefs();
  const admin = useMember().role === 'admin';
  return (
    <>
      <div className="panel"><h2>{t('yourData')}</h2><p className="muted">{t('yourDataText')}</p>
        <a className="button" href="/api/account/data.zip" download>{t('downloadData')}</a>
      </div>
      {!admin && <Deletion />}
    </>
  );
}

function Deletion() {
  const { t, dateTime } = usePrefs();
  const { call } = useAuth();
  const request = useResource('/account/deletion');
  const action = useAction(request.load);
  const form = useForm(async data => {
    if (window.confirm(t('deleteConfirm'))) request.set(await call('/account/deletion', { method: 'POST', data }));
  });
  const { status, reason, created_at: asked } = request.data || {};
  return (
    <div className="panel"><h2>{t('deleteAccount')}</h2>
      <LoadState resource={request} />
      {status === 'pending' && <>
        <p>{t('deletePending')} {dateTime(asked)}</p>
        {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
        <Button disabled={action.busy} onClick={() => action.run(() => call('/account/deletion/withdraw', { method: 'POST' }))}>{t('deleteWithdraw')}</Button>
      </>}
      {request.data && status !== 'pending' && <>
        {status === 'rejected' && <div className="warning"><p className="preline"><strong>{t('notice_deletionRejected')}:</strong> {reason}</p></div>}
        <p className="muted">{t('deleteText')}</p>
        <form className="form-stack" onSubmit={form.onSubmit}>
          <Field form={form} name="password" label={t('passwordAgain')} type="password" autoComplete="current-password" maxLength={128} />
          <FormError form={form} />
          <div className="row"><Button type="submit" danger disabled={form.busy}>{t('deleteAsk')}</Button></div>
        </form>
      </>}
    </div>
  );
}
