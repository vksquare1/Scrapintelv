import { Link } from 'react-router-dom';
import { ExportLinks } from '../components/ui.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { ListView, useList } from '../lib/useList.jsx';
import { PageHead } from './Workspace.jsx';

export function Payments() {
  const { t, dateTime } = usePrefs();
  const list = useList('/payments', {});
  const amount = p => new Intl.NumberFormat('en-GB', { style: 'currency', currency: p.currency }).format(p.amount_cents / 100);
  return (
    <>
      <PageHead title="payments"><ExportLinks name="payments" /></PageHead>
      <p className="muted">{t('payNote')}</p>
      <ListView list={list}>{items => (
        <div className="table-wrap"><table>
          <thead><tr>{['onDate', 'type', 'company', 'amount', 'status', 'actions'].map(k => <th key={k}>{t(k)}</th>)}</tr></thead>
          <tbody>{items.map(p => (
            <tr key={p.id}><td>{dateTime(p.created_at)}</td><td>{t(p.kind)}</td><td>{p.company}</td><td>{amount(p)}</td>
              <td><span className="chip">{t(p.status)}</span>{p.refunded_at && <> {dateTime(p.refunded_at)}</>}</td>
              <td>{p.booking_id && <Link to={`/app/bookings/${p.booking_id}`}>{t('view')}</Link>}</td></tr>
          ))}</tbody>
        </table></div>
      )}</ListView>
    </>
  );
}
