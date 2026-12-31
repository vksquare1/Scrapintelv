import { useNavigate } from 'react-router-dom';
import { Button } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { ListView, useAction, useList } from '../lib/useList.jsx';
import { useUnread } from '../lib/unread.jsx';
import { PageHead } from './Workspace.jsx';

export function Notices() {
  const { t, dateTime } = usePrefs();
  const { call } = useAuth();
  const navigate = useNavigate();
  const badge = useUnread();
  const list = useList('/notices', { unread: false });
  const action = useAction(() => { list.reload(); badge.reload(); });
  const read = notice => call(`/notices/${notice.id}/read`, { method: 'POST' });
  const newest = list.data?.items[0]?.created_at;

  // Opens the page even if marking it as read fails.
  const open = async notice => {
    if (!notice.read_at) await read(notice).catch(() => {});
    navigate(notice.link);
  };
  return (
    <>
      <PageHead title="notices">
        <Button disabled={action.busy || !list.data?.unread} onClick={() => action.run(() => call('/notices/read', { method: 'POST', data: { until: newest } }))}>{t('readAll')}</Button>
      </PageHead>
      <div className="toolbar listing-toolbar">
        <select aria-label={t('status')} value={String(list.filter.unread)} onChange={e => list.setFilter({ unread: e.target.value === 'true' })}>
          <option value="false">{t('all')}</option><option value="true">{t('unreadOnly')}</option>
        </select>
        <Button onClick={() => { list.reload(); badge.reload(); }}>{t('refresh')}</Button>
      </div>
      {action.error && <div className="form-error" role="alert">{t(action.error)}</div>}
      <ListView list={list}>{items => <ul className="notices">{items.map(n => (
        <li className={`card ${n.read_at ? '' : 'unread'}`} key={n.id}>
          <div><strong>{t(`notice_${n.kind}`)}</strong>{!n.read_at && <> <span className="chip">{t('isNew')}</span></>}<p>{n.detail}</p><small className="muted">{dateTime(n.created_at)}</small></div>
          <div className="row"><Button onClick={() => open(n)}>{t('view')}</Button>{!n.read_at && <Button disabled={action.busy} onClick={() => action.run(() => read(n))}>{t('read')}</Button>}</div>
        </li>
      ))}</ul>}</ListView>
    </>
  );
}
