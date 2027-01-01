import { Navigate, NavLink, Outlet, useLocation, useOutletContext } from 'react-router-dom';
import { EntryShell, PortalShell } from '../components/Shells.jsx';
import { Button } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useUnread } from '../lib/unread.jsx';

const MODULES = {
  buyer: [['requirements', 'buyerRequirements', '≡'], ['lots', 'buyerLots', '▤'], ['saved', 'saved', '☆'], ['contacts', 'contacts', '↔'], ['bookings', 'bookings', '✓'], ['reports', 'reports', '▥'], ['intel', 'intel', '◫'], ['payments', 'payments', '€']],
  seller: [['requirements', 'buyerRequirements', '≡'], ['lots', 'sellerLots', '▤'], ['contacts', 'contacts', '↔'], ['bookings', 'bookings', '✓'], ['reports', 'reports', '▥']],
  inspector: [['bookings', 'bookings', '✓'], ['reports', 'reports', '▥']],
  admin: [['applications', 'applications', '▣'], ['users', 'users', '☰'], ['network', 'network', '⇄'], ['bookings', 'bookings', '✓'], ['reports', 'reports', '▥'], ['payments', 'payments', '€'], ['lots', 'lots', '▤'], ['market-prices', 'marketPrices', '◫'], ['trade-import', 'tradeImport', '⇄'], ['catalogue', 'catalogue', '⚖'], ['audit', 'audit', '≡'], ['privacy', 'privacy', '⊘']]
};
const navFor = user => [['', 'overview', '⌂'], ...(user.approval === 'approved' ? MODULES[user.role] : []), ['notices', 'notices', '✉'], ['profile', 'profile', '♙'], ['settings', 'settings', '⚙']];

export function Workspace() {
  const { t } = usePrefs();
  const { user, status, error, refresh } = useAuth();
  const { pathname } = useLocation();
  const { unread } = useUnread();
  if (status === 'loading') return <EntryShell><main id="main" tabIndex={-1} className="auth-page"><p role="status">{t('loading')}</p></main></EntryShell>;
  if (status === 'failed') return <EntryShell><main id="main" tabIndex={-1} className="auth-page"><div className="form-error" role="alert">{t(error)}</div><Button onClick={refresh}>{t('tryAgain')}</Button></main></EntryShell>;
  if (!user) return <Navigate to="/login" replace state={{ from: pathname }} />;
  return (
    <PortalShell sidebar={
      <>
        <div className="rolebox"><strong>{user.company}</strong><small>{t(user.role)} · {t(user.approval)}</small></div>
        <nav className="navgroup" aria-label={t('workspace')}>
          {navFor(user).map(([path, label, icon]) =>
            <NavLink key={label} end={!path} to={path ? `/app/${path}` : '/app'}><span aria-hidden="true">{icon}</span>{t(label)}{path === 'notices' && unread > 0 && <span className="badge">{unread}</span>}</NavLink>)}
        </nav>
      </>
    }>
      {/* Keyed by account so nothing from a previous sign-in stays on screen. */}
      <main id="main" tabIndex={-1} className="content" key={user.id}><Outlet context={user} /></main>
    </PortalShell>
  );
}

export const useMember = () => useOutletContext();

/** Shows a page only to approved accounts in the given role. The API enforces the same rule. */
export function RoleOnly({ all, buyer = all, seller = all, inspector = all, admin = all }) {
  const user = useMember();
  const page = user.approval === 'approved' ? { buyer, seller, inspector, admin }[user.role] : null;
  return page || <Navigate to="/app" replace />;
}

export function PageHead({ title, children }) {
  const { t } = usePrefs();
  return <div className="headrow"><div><div className="eyebrow">{t(useMember().role)}</div><h1>{t(title)}</h1></div><div className="row">{children}</div></div>;
}

