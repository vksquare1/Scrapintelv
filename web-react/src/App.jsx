import Analytics from './Analytics.jsx';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { EntryShell, PageChange, SiteShell } from './components/Shells.jsx';
import { AuthProvider } from './lib/auth.jsx';
import { PrefsProvider, usePrefs } from './lib/prefs.jsx';
import { ForgotPassword, Login, Outbox, Register, ResetPassword, VerifyEmail } from './pages/Account.jsx';
import { UnreadProvider } from './lib/unread.jsx';
import { Marketplace, PublicLotDetail, PublicRequirements } from './pages/Discovery.jsx';
import Demo from './pages/Demo.jsx';
import TradeImport from './workspace/TradeImport.jsx';
import Requirements from './workspace/Requirements.jsx';
import Website, { SITE_TABS } from './pages/Website.jsx';
import { BookingDetail, Bookings, BookInspection } from './workspace/Bookings.jsx';
import { Catalogue } from './workspace/Catalogue.jsx';
import { Contacts } from './workspace/Contacts.jsx';
import { AdminLots, Audit, Privacy, Users } from './workspace/Admin.jsx';
import { Intel, MarketPrices } from './workspace/Intel.jsx';
import { Network } from './workspace/Inspectors.jsx';
import { LotEditor, MarketLots, SellerLots } from './workspace/Lots.jsx';
import { Notices } from './workspace/Notices.jsx';
import { Payments } from './workspace/Payments.jsx';
import { RoleOnly, Workspace } from './workspace/Workspace.jsx';
import { Applications, Overview, Profile, Settings } from './workspace/pages.jsx';

function NotFound() {
  const { t } = usePrefs();
  return <div className="auth-page"><h1>{t('pageNotFound')}</h1><Link to="/">{t('home')}</Link></div>;
}

export default function App() {
  return (
    <PrefsProvider><AuthProvider><BrowserRouter basename={import.meta.env.DEV ? '/react' : '/'}>
      <PageChange />
      <Analytics tabs={SITE_TABS} />
      <Routes>
        <Route element={<SiteShell />}>
          {SITE_TABS.map(tab => <Route key={tab} path={tab === 'home' ? '/' : `/${tab}`} element={<Website tab={tab} />} />)}
          <Route path="/marketplace" element={<Marketplace />} />
          <Route path="/marketplace/:id" element={<PublicLotDetail />} />
          <Route path="/requirements" element={<PublicRequirements />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route element={<EntryShell />}>
          <Route path="/register" element={<Register />} />
          <Route path="/login" element={<Login />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/outbox" element={<Outbox />} />
        </Route>
        <Route path="/demo" element={<Demo />} />
        <Route path="/app" element={<UnreadProvider><Workspace /></UnreadProvider>}>
          <Route index element={<Overview />} />
          <Route path="applications" element={<RoleOnly admin={<Applications />} />} />
          <Route path="lots" element={<RoleOnly buyer={<MarketLots />} seller={<SellerLots />} admin={<AdminLots />} />} />
          <Route path="lots/new" element={<RoleOnly seller={<LotEditor key="new" />} />} />
          <Route path="lots/:id" element={<RoleOnly seller={<LotEditor key="edit" />} />} />
          <Route path="requirements" element={<RoleOnly buyer={<Requirements />} seller={<Requirements />} />} />
          <Route path="saved" element={<RoleOnly buyer={<MarketLots key="saved" saved />} />} />
          <Route path="contacts" element={<RoleOnly buyer={<Contacts />} seller={<Contacts />} />} />
          <Route path="book/:lotId" element={<RoleOnly buyer={<BookInspection />} />} />
          <Route path="bookings" element={<RoleOnly all={<Bookings key="bookings" />} />} />
          <Route path="bookings/:id" element={<RoleOnly all={<BookingDetail />} />} />
          <Route path="reports" element={<RoleOnly all={<Bookings key="reports" reports />} />} />
          <Route path="payments" element={<RoleOnly buyer={<Payments />} admin={<Payments />} />} />
          <Route path="network" element={<RoleOnly admin={<Network />} />} />
          <Route path="users" element={<RoleOnly admin={<Users />} />} />
          <Route path="intel" element={<RoleOnly buyer={<Intel />} />} />
          <Route path="trade-import" element={<RoleOnly admin={<TradeImport />} />} />
          <Route path="market-prices" element={<RoleOnly admin={<MarketPrices />} />} />
          <Route path="catalogue" element={<RoleOnly admin={<Catalogue />} />} />
          <Route path="audit" element={<RoleOnly admin={<Audit />} />} />
          <Route path="privacy" element={<RoleOnly admin={<Privacy />} />} />
          <Route path="notices" element={<Notices />} />
          <Route path="profile" element={<Profile />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </BrowserRouter></AuthProvider></PrefsProvider>
  );
}

