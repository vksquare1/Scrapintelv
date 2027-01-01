import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { usePageChange } from '../lib/usePageChange.js';
import { SITE_TABS } from '../pages/Website.jsx';
import { Button, PrefSelect } from './ui.jsx';

/** Shared by the website and the portal: the skip link and what happens when the page changes. */
export function PageChange() {
  const { t } = usePrefs();
  usePageChange(useLocation().pathname);
  return <a className="skip-link" href="#main">{t('skipToContent')}</a>;
}

const sitePath = tab => (tab === 'home' ? '/' : `/${tab}`);
const Simulated = () => <span className="demo-indicator"><i />{usePrefs().t('localBuild')}</span>;
const Preferences = () => <><PrefSelect name="lang" /><PrefSelect name="currency" /><PrefSelect name="theme" /></>;

/** The public website. */
export function SiteShell() {
  const { t } = usePrefs();
  const { user } = useAuth();
  return (
    <>
      <header>
        <div className="top">
          <Link to="/" className="logo"><i aria-hidden="true">♻</i><div>ScrapIntel<small>{t('route')}</small></div></Link>
          <div className="controls">
            <Preferences />
            {user
              ? <Link className="button primary" to="/app">{t('myWorkspace')}</Link>
              : <><Link className="button outline" to="/login">{t('signIn')}</Link><Link className="button primary" to="/register">{t('registerShort')}</Link></>}
          </div>
        </div>
        <nav className="site-nav" aria-label={t('menu')}>{['marketplace', 'requirements', 'quality', 'trade', ...SITE_TABS.filter(tab => !['quality', 'trade'].includes(tab))].map(tab => <NavLink key={tab} end to={sitePath(tab)}>{t(tab === 'requirements' ? 'buyerRequirements' : tab)}</NavLink>)}</nav>
      </header>
      <main id="main" tabIndex={-1} className="site-main"><Outlet /></main>
      <footer><div className="wrap footer-grid">
        <div><div className="footer-brand">♻ ScrapIntel</div><p>{t('subtitle')}</p><Simulated /></div>
        <div><h2>{t('chooseSide')}</h2>{['buyer', 'seller', 'inspector'].map(role => <Link key={role} to={`/register?role=${role}`}>{t(`${role}Register`)}</Link>)}</div>
        <div><h2>{t('menu')}</h2>{['guide', 'pricing', 'legal'].map(tab => <Link key={tab} to={sitePath(tab)}>{t(tab)}</Link>)}</div>
      </div></footer>
    </>
  );
}

const PortalBrand = ({ to }) => <Link to={to} className="logo portal-brand"><i aria-hidden="true">♻</i><div>ScrapIntel<small>{usePrefs().t('portal')}</small></div></Link>;

/** The door to the portal: login, registration and the pages behind emailed links. */
export function EntryShell({ children = <Outlet /> }) {
  const { t } = usePrefs();
  return (
    <div className="entry">
      <aside className="entry-side"><PortalBrand to="/login" /><p>{t('portalIntro')}</p></aside>
      <div className="entry-main">
        <header className="portal-top"><Link className="button" to="/">← {t('back')}</Link><div className="row"><Preferences /></div></header>
        {children}
        <footer className="portal-note"><Simulated /></footer>
      </div>
    </div>
  );
}

/** The portal after login. */
export function PortalShell({ sidebar, children }) {
  const { t } = usePrefs();
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');

  async function leave() {
    setError('');
    try {
      await signOut();
      navigate('/login');
    } catch (problem) {
      setError(problem.key || 'serverError');
    }
  }

  return (
    <div className="portal">
      <aside><PortalBrand to="/app" />{sidebar}</aside>
      <div className="portal-main">
        <header className="portal-top">
          <Link className="button" to="/">{t('back')}</Link>
          <div className="row">
            {error && <span className="field-error" role="alert">{t(error)}</span>}
            <Preferences />
            <span className="portal-user">{user.name}</span>
            <Button onClick={leave}>{t('signOut')}</Button>
          </div>
        </header>
        {children}
        <footer className="portal-note"><Simulated /></footer>
      </div>
    </div>
  );
}

