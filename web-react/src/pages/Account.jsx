import { useEffect, useState } from 'react';
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { Button, Field, FormError } from '../components/ui.jsx';
import { api } from '../lib/api.js';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';
import { useForm } from '../lib/useForm.js';

const post = (path, data) => api(`/auth/${path}`, { method: 'POST', data });

function AuthPage({ title, intro, children, wide }) {
  return (
    <main id="main" tabIndex={-1} className="auth-page"><section className={`panel ${wide ? 'auth-wide' : ''}`}>
      <h1>{title}</h1>{intro && <p className="muted">{intro}</p>}{children}
    </section></main>
  );
}

const LoginLink = () => <Link to="/login">{usePrefs().t('signIn')}</Link>;

function useHealth() {
  const [health, setHealth] = useState(null);
  useEffect(() => { api('/health').then(setHealth, () => {}); }, []);
  return health;
}

/** The public demo has fixed accounts, so there is nothing to register or to reset. */
function DemoClosed({ title }) {
  const { t } = usePrefs();
  return <AuthPage title={title} intro={t('demoClosed')}><p><LoginLink /></p><Link className="button" to="/demo">{t('enterDemo')}</Link></AuthPage>;
}

/** Emails are not really sent yet, so in development point to where they are kept. */
function CheckEmail({ email }) {
  const { t } = usePrefs();
  const outbox = useHealth()?.outbox;
  return (
    <AuthPage title={t('checkEmail')}>
      <p>{t('checkEmailText')} <strong>{email}</strong></p>
      {outbox && <div className="callout"><p>{t('outboxText')}</p><Link to="/outbox">{t('openOutbox')}</Link></div>}
      <p><LoginLink /></p>
    </AuthPage>
  );
}

/** The token from an emailed link, removed from the address bar and history after reading. */
function useLinkToken() {
  const [token] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('token') || '');
  useEffect(() => { window.history.replaceState(window.history.state, '', window.location.pathname); }, []);
  return token;
}

export function CompanyFields({ form, user }) {
  const { t } = usePrefs();
  return (
    <>
      <Field form={form} name="company" label={t('company')} maxLength={120} defaultValue={user?.company} autoComplete="organization" />
      <Field form={form} name="city" label={t('city')} maxLength={100} defaultValue={user?.city} autoComplete="address-level2" />
      <Field form={form} name="registration" label={t('registration')} maxLength={160} defaultValue={user?.registration} />
      <Field form={form} name="details" label={t('details')} hint={t('detailsHint')} as="textarea" wide maxLength={1000} defaultValue={user?.details ?? undefined} />
    </>
  );
}

export function PasswordFields({ form, label }) {
  const { t } = usePrefs();
  return (
    <>
      <Field form={form} name="password" label={label} type="password" autoComplete="new-password" minLength={10} maxLength={128} hint={t('passwordHint')} />
      <Field form={form} name="repeat" label={t('repeatPassword')} type="password" autoComplete="new-password" maxLength={128} />
    </>
  );
}

export function Register() {
  const { t } = usePrefs();
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [sentTo, setSentTo] = useState('');
  const form = useForm(async data => {
    await post('register', data);
    setSentTo(data.email);
  });
  const wanted = params.get('role');
  const demo = useHealth()?.environment === 'demo';
  if (user) return <Navigate to="/app" replace />;
  if (demo) return <DemoClosed title={t('createAccount')} />;
  if (sentTo) return <CheckEmail email={sentTo} />;
  return (
    <AuthPage title={t('createAccount')} wide>
      <div className="row"><LoginLink /><Link className="button" to="/demo">{t('enterDemo')}</Link></div>
      <form className="form-grid" onSubmit={form.onSubmit}>
        <Field form={form} name="role" label={t('iAmA')} as="select" key={wanted} defaultValue={['seller', 'inspector'].includes(wanted) ? wanted : 'buyer'}>
          {['buyer', 'seller', 'inspector'].map(role => <option key={role} value={role}>{t(role)}</option>)}
        </Field>
        <Field form={form} name="name" label={t('yourName')} maxLength={100} autoComplete="name" />
        <Field form={form} name="email" label={t('email')} type="email" maxLength={254} autoComplete="email" />
        <Field form={form} name="phone" label={t('phone')} type="tel" maxLength={40} autoComplete="tel" />
        <CompanyFields form={form} />
        <PasswordFields form={form} label={t('password')} />
        <FormError form={form} />
        <div className="wide row between"><Button type="submit" primary disabled={form.busy}>{t('createAccount')}</Button><span>{t('haveAccount')} <LoginLink /></span></div>
      </form>
    </AuthPage>
  );
}

export function Login() {
  const { t } = usePrefs();
  const { user, signIn } = useAuth();
  const { state } = useLocation();
  const [email, setEmail] = useState('');
  const [sentTo, setSentTo] = useState('');
  const form = useForm(signIn);
  const resend = useForm(async () => {
    await post('resend-verification', { email });
    setSentTo(email);
  });
  if (user) return <Navigate to={state?.from || '/app'} replace />;
  if (sentTo) return <CheckEmail email={sentTo} />;
  return (
    <AuthPage title={t('signIn')}>
      <div className="row"><Link className="button" to="/register">{t('registerShort')}</Link><Link className="button" to="/demo">{t('enterDemo')}</Link></div>
      {state?.message && <div className="callout" role="status">{t(state.message)}</div>}
      <form className="form-stack" onSubmit={form.onSubmit}>
        <Field form={form} name="email" label={t('email')} type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} />
        <Field form={form} name="password" label={t('password')} type="password" autoComplete="current-password" maxLength={128} />
        <FormError form={form} />
        <Button type="submit" primary disabled={form.busy}>{t('signIn')}</Button>
      </form>
      {form.error === 'emailNotVerified' && <form className="form-stack" onSubmit={resend.onSubmit}><FormError form={resend} /><Button type="submit" disabled={resend.busy}>{t('resend')}</Button></form>}
      <p><Link to="/forgot-password">{t('forgotPassword')}</Link></p>
      <p>{t('noAccount')} <Link to="/register">{t('createAccount')}</Link></p>
    </AuthPage>
  );
}

export function ForgotPassword() {
  const { t } = usePrefs();
  const [sentTo, setSentTo] = useState('');
  const form = useForm(async data => {
    await post('forgot-password', data);
    setSentTo(data.email);
  });
  const demo = useHealth()?.environment === 'demo';
  if (demo) return <DemoClosed title={t('forgotPassword')} />;
  if (sentTo) return <CheckEmail email={sentTo} />;
  return (
    <AuthPage title={t('forgotPassword')} intro={t('forgotIntro')}>
      <form className="form-stack" onSubmit={form.onSubmit}>
        <Field form={form} name="email" label={t('email')} type="email" autoComplete="username" />
        <FormError form={form} />
        <Button type="submit" primary disabled={form.busy}>{t('sendLink')}</Button>
      </form>
      <p><LoginLink /></p>
    </AuthPage>
  );
}

export function ResetPassword() {
  const { t } = usePrefs();
  const { refresh } = useAuth();
  const token = useLinkToken();
  const [done, setDone] = useState(false);
  const form = useForm(async data => {
    await post('reset-password', { ...data, token });
    await refresh(); // The reset ended every session, including one in this browser.
    setDone(true);
  });
  if (done) return <Navigate to="/login" replace state={{ message: 'passwordSaved' }} />;
  if (!token) return <BadLink again="/forgot-password" label="forgotPassword" />;
  return (
    <AuthPage title={t('resetTitle')}>
      <form className="form-stack" onSubmit={form.onSubmit}>
        <PasswordFields form={form} label={t('newPassword')} />
        <FormError form={form}>{form.error === 'invalidLink' && <> <Link to="/forgot-password">{t('sendLink')}</Link></>}</FormError>
        <Button type="submit" primary disabled={form.busy}>{t('save')}</Button>
      </form>
    </AuthPage>
  );
}

export function VerifyEmail() {
  const { t } = usePrefs();
  const token = useLinkToken();
  const [done, setDone] = useState(false);
  // A button rather than automatic: mail scanners that open links would otherwise use up the token.
  const form = useForm(async data => {
    await post('verify-email', { ...data, token });
    setDone(true);
  });
  if (done) return <Navigate to="/login" replace state={{ message: 'emailConfirmed' }} />;
  if (!token) return <BadLink again="/login" label="signIn" />;
  return (
    <AuthPage title={t('confirmEmail')} intro={t('confirmEmailText')}>
      <form className="form-stack" onSubmit={form.onSubmit}>
        <Field form={form} name="password" label={t('password')} type="password" autoComplete="current-password" maxLength={128} />
        <FormError form={form}>{form.error === 'invalidLink' && <> <LoginLink /></>}</FormError>
        <Button type="submit" primary disabled={form.busy}>{t('confirmEmail')}</Button>
      </form>
      <p><Link to="/forgot-password">{t('forgotPassword')}</Link></p>
    </AuthPage>
  );
}

function BadLink({ again, label }) {
  const { t } = usePrefs();
  return <AuthPage title={t('checkEmail')} intro={t('invalidLink')}><Link to={again}>{t(label)}</Link></AuthPage>;
}

export function Outbox() {
  const { t, dateTime } = usePrefs();
  const [state, setState] = useState({ emails: null, error: '' });
  const load = () => api('/dev/outbox').then(emails => setState({ emails, error: '' }), e => setState({ emails: [], error: e.key }));
  useEffect(() => { load(); }, []);
  // Links in the message bodies are plain text; make the ones to this site clickable.
  const linked = body => body.split(/(https?:\/\/\S+)/).map((part, i) => {
    if (i % 2 === 0 || !URL.canParse(part)) return part;
    const url = new URL(part);
    return <Link key={i} to={url.pathname + url.hash}>{part}</Link>;
  });
  return (
    <AuthPage title={t('outbox')} intro={t('outboxText')} wide>
      <Button onClick={load}>{t('refresh')}</Button>
      {state.error && <div className="form-error" role="alert">{t(state.error)}</div>}
      {!state.emails ? <p>{t('loading')}</p> : state.emails.length === 0 ? <div className="empty">{t('empty')}</div> : state.emails.map(mail =>
        <article className="card mail" key={mail.id}><h2>{mail.subject}</h2><p className="muted">{mail.recipient} · {dateTime(mail.created_at)}</p><div className="mail-body">{linked(mail.body)}</div></article>)}
    </AuthPage>
  );
}

