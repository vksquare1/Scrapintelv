import { Link, useNavigate } from 'react-router-dom';
import { Button } from '../components/ui.jsx';
import { useAuth } from '../lib/auth.jsx';
import { usePrefs } from '../lib/prefs.jsx';

import { TradeData } from './TradeData.jsx';
import { LatestDiscovery } from './Discovery.jsx';

export const SITE_TABS = ['home', 'features', 'how', 'guide', 'quality', 'intel', 'pricing', 'trade', 'videos', 'legal'];
const asset = name => `/assets/${name}`;
// `level` follows the heading above the card, so the outline has no gaps.
const Card = ({ title, level: Title = 'h3', children }) => <article className="card"><Title className="card-title">{title}</Title>{children}</article>;

// Pictures and texts exist for these metals. Others are shown with their name and HS code.
const SHORT = { Zinc: ['asset-01.jpg', 'zincShort'], Aluminium: ['asset-02.jpg', 'alShort'], Copper: ['asset-03.jpg', 'cuShort'] };
const DEMO_METALS = [{code:'Copper',hs:'7404'},{code:'Aluminium',hs:'7602'},{code:'Zinc',hs:'7902'}];
const LONG = { Zinc: ['asset-04.jpg', 'zincText'], Aluminium: ['asset-05.jpg', 'alText'], Copper: ['asset-06.jpg', 'copperText'] };

function Home() {
  const { t, corridor, fees, metals, money, metal: catalogueMetal } = usePrefs();
  const visibleMetals = fees ? metals : DEMO_METALS;
  const metal = code => code in SHORT ? t('annualMetal'+code) : catalogueMetal(code);
  const navigate = useNavigate();
  return (
    <>
      <section className="hero"><div className="hero-inner"><div>
        <div className="eyebrow">{corridor}</div>
        <h1>{t('marketHero')}</h1><p className="positioning">{t('homePositioning')}</p><p>{t('homePromise')}</p>
        <div className="pillrow">{['sellerDiscovery', 'optionalIntel', 'beforeDispatch'].map(k => <span className="pill" key={k}>✓ {t(k)}</span>)}</div>
        <div className="hero-actions"><Link className="button primary" to="/marketplace">{t('browseMarketplace')}</Link><Link className="button hero-secondary" to="/features">{t('exploreFeatures')}</Link></div>
      </div><div className="heroimg"><img src={asset('asset-00.jpg')} alt={corridor} /></div></div></section>
      <div className="trustbar"><div className="wrap trustgrid">
        {[['⇄', 'connectShort', t('registeredParties')], ['✓', 'inspectShort', `${money(fees?.inspection_fee_cents)} / ${t('visit')}`], ['▥', 'informShort', t('intel')], ['↔', 'negotiate', t('directOutside')], ['◇', 'transparent', t('noScrapPayment')]].map(([icon, label, detail]) =>
          <div className="trustitem" key={label}><span className="iconbox" aria-hidden="true">{icon}</span><div><strong>{t(label)}</strong><span>{detail}</span></div></div>)}
      </div></div>
      <Section><div className="crumb">{t('homeProblemLabel')}</div><h2>{t('homeProblem')}</h2><p className="lead">{t('homeProblemText')}</p><div className="grid3">
        {[['benefitDiscovery','benefitDiscoveryText'],['benefitEvidence','benefitEvidenceText'],['benefitControl','benefitControlText']].map(([title, detail]) => <Card title={t(title)} key={title}><p>{t(detail)}</p></Card>)}
      </div></Section>
      <section className="section alt"><div className="wrap split">
        <div><div className="crumb">{t('whyCorridor')}</div><h2>{t('goal')}</h2><p className="lead">{t('goalText')}</p><div className="callout"><strong>{t('threeMetals')}</strong><p>{t('focusedText')}</p></div></div>
        <div><div className="crumb">{t('threeMetals')}</div><h2>{t('focusedStart')}</h2><div className="grid3 metal-mini">
          {visibleMetals.map(({ code, hs }) => {
            const [photo, text] = SHORT[code] ?? [];
            return <Card title={metal(code)} key={code}>{photo && <img src={asset(photo)} alt={metal(code)} />}<p>{text ? t(text) : `HS ${hs}`}</p></Card>;
          })}
        </div></div>
      </div></section>
      <section className="section alt"><div className="wrap"><div className="crumb">{t('operatingModel')}</div><h2>{t('dealTrust')}</h2><div className="grid3">
        {[['find', 'discoverText'], ['connect', 'contactText'], ['inspect', 'inspectionText']].map(([title, detail]) => <Card title={t(title)} key={title}><p>{t(detail)}</p></Card>)}
      </div><Boundary /></div></section>
      <Section><div className="headrow"><div><h2>{t('browseMarketplace')}</h2><p>{t('publicIntro')}</p></div><Link className="button" to="/marketplace">{t('view')}</Link></div><form className="row" onSubmit={e => {e.preventDefault(); navigate('/marketplace?q=' + encodeURIComponent(new FormData(e.currentTarget).get('q')));}}><label>{t('search')} <input type="search" name="q" maxLength={100} placeholder={t('marketSearch')} /></label><Button primary type="submit">{t('search')}</Button></form></Section>
      <LatestDiscovery />
      <Section alt><div className="crumb">{t('startHere')}</div><h2>{t('chooseSide')}</h2><div className="grid3">{['buyer', 'seller', 'inspector'].map(role =>
        <Card title={t(role)} key={role}><p>{t(`${role}Desc`)}</p><Link className="button primary" to={'/register?role=' + role}>{t(role + 'Register')}</Link></Card>)}</div><div className="callout row between"><div><h2>{t('demoWorkspace')}</h2><p>{t('demoSample')}</p></div><Link className="button primary" to="/demo">{t('enterDemo')}</Link></div></Section>
    </>
  );
}

const Section = ({ alt, children }) => <section className={`section ${alt ? 'alt' : ''}`}><div className="wrap">{children}</div></section>;
const Panel = ({ title, children }) => <section className="panel"><h2>{title}</h2>{children}</section>;

function Boundary() {
  const { t } = usePrefs();
  return <div className="boundary"><h2>{t('clearBoundaries')}</h2><p>{t('boundary')}</p></div>;
}

function NoGuarantee() {
  const { t } = usePrefs();
  return <div className="warning"><h2>{t('noGuaranteeTitle')}</h2><p>{t('notGuarantee')}</p></div>;
}

function MetalCards({ level: Title = 'h2' }) {
  const { t, fees, metals, metal: catalogueMetal } = usePrefs();
  const visibleMetals = fees ? metals : DEMO_METALS;
  const metal = code => code in LONG ? t('annualMetal'+code) : catalogueMetal(code);
  return <div className="grid3 metal-guide">{visibleMetals.map(({ code, hs }) => {
    const [photo, text] = LONG[code] ?? [];
    return <article className="card metal-card" key={code}>{photo && <img src={asset(photo)} alt={metal(code)} />}<div className="cardbody"><span className="chip">HS {hs}</span><Title className="card-title">{metal(code)}</Title>{text && <p>{t(text)}</p>}</div></article>;
  })}</div>;
}

function Start({ primary = true }) {
  const { t } = usePrefs();
  const { user } = useAuth();
  const navigate = useNavigate();
  return <Button primary={primary} onClick={() => navigate(user ? '/app' : '/demo')}>{t(user ? 'myWorkspace' : 'enterDemo')}</Button>;
}

function Features() {
  const { t } = usePrefs();
  const pillars = [
    ['featureDiscovery', 'featureDiscoveryText', '/marketplace', 'marketplace'],
    ['connect', 'contactText', '/how', 'how'],
    ['featureInspection', 'featureInspectionText', '/quality', 'quality'],
    ['featureIntel', 'featureIntelText', '/intel', 'intel'],
  ];
  return <Section><div className="grid feature-grid">{pillars.map(([title, detail, path, label]) => <article key={title} className="card feature-card">
    <h2 className="card-title">{t(title)}</h2><p>{t(detail)}</p><Link className="button" to={path}>{t(label)}</Link>
  </article>)}</div><Panel title={t('roleFeatures')}><div className="grid">{['buyer','seller','inspector','admin'].map(role => <Card title={t(role)} key={role}><p>{t(`${role}FeatureText`)}</p></Card>)}</div><div className="row feature-actions"><Link className="button primary" to="/demo">{t('enterDemo')}</Link><Link className="button" to="/how">{t('how')}</Link></div></Panel><Boundary /></Section>;
}

function How() {
  const { t } = usePrefs();
  const steps = [['register', 'registerReview'], ['sellerPublishes', 'sellerDesc'], ['buyerSearches', 'discoverText'], ['contactNegotiate', 'contactText'], ['inspect', 'inspectionText'], ['reportUploaded', 'reportDesc']];
  return <Section><div className="steps">{steps.map(([k, v], i) => <div className="step" key={k}><div className="num">{i + 1}</div><b>{t(k)}</b><p>{t(v)}</p></div>)}</div><NoGuarantee /><Boundary /></Section>;
}

function Guide() {
  const { t, metal, number } = usePrefs();
  return (
    <Section>
      <MetalCards />
      <Panel title={t('clusters')}><div className="grid">{[['clusterNrw', 'nrwText'], ['clusterSouth', 'southText'], ['clusterCentral', 'centralText']].map(([k, v]) => <Card title={t(k)} key={k}><p>{t(v)}</p></Card>)}</div></Panel>
      <Panel title={t('historical')}>
        <p>{t('historySource')}</p>
        <div className="grid">{[['Copper', 367164, 'exports2023'], ['Aluminium', 1177620, 'exports2023'], ['Aluminium', 490000, 'secondary2024']].map(([code, tonnes, label]) => <Card title={metal(code)} key={code + label}><div className="metric">{number(tonnes)} t</div><p>{t(label)}</p></Card>)}</div>
        <p>{t('zincGap')}</p><p>{t('regulatory')}</p>
      </Panel>
    </Section>
  );
}

function Quality() {
  const { t, fees, money } = usePrefs();
  return (
    <Section>
      <div className="split">
        <div><h2>{t('inspect')}</h2><p>{t('inspectionText')}</p><div className="callout"><h2>{t('bookAndCheck')}</h2><div className="metric">{money(fees?.inspection_fee_cents)} <small>/ {t('visit')}</small></div><p>{t('illustrative')}</p><Start /></div></div>
        <div className="feature-photo"><img src={asset('asset-00.jpg')} alt={t('quality')} /></div>
      </div>
      <h2>{t('guide')}</h2><MetalCards /><NoGuarantee />
    </Section>
  );
}

function Intel() {
  const { t } = usePrefs();
  return <Section>
    <div className="callout"><h2>{t('intelPaid')}</h2><p>{t('intelPaidText')}</p></div>
    <Panel title={t('intelTools')}><div className="grid">
      {['Reference','Asking','Trade','Negotiation'].map(key => <Card title={t('intel'+key+'Title')} key={key}><p>{t('intel'+key+'Text')}</p></Card>)}
    </div></Panel>
    <Panel title={t('intelLimitsTitle')}><p>{t('intelLimitsText')}</p><div className="warning"><p>{t('marketFixture')}</p></div><div className="row feature-actions"><Link className="button primary" to="/demo">{t('enterDemo')}</Link><Link className="button" to="/trade">{t('trade')}</Link><Link className="button" to="/pricing">{t('pricing')}</Link></div></Panel>
  </Section>;
}

function Rates() {
  const { t, day, fees, number } = usePrefs();
  return fees && <p className="muted">{t('exchangeRates')}: 1 EUR = {number(fees.usd_rate)} USD = {number(fees.inr_rate)} INR ({day(fees.rates_date)}). {t('ratesNote')}</p>;
}

function Pricing() {
  const { t, fees, money } = usePrefs();
  const plans = [['free', 0, 'freeText'], ['quality', fees?.inspection_fee_cents, 'inspectionText', 'visit'], ['intel', fees?.plan_cents, 'intelText', 'month']];
  return (
    <Section>
      <div className="grid3 pricing-grid">{plans.map(([k, cents, detail, unit]) =>
        <article className="card price-card" key={k}><h2 className="card-title">{t(k)}</h2><div className="metric">{money(cents)}{unit && <small> / {t(unit)}</small>}</div><p>{t(detail)}</p><Start primary={k === 'quality'} /></article>)}</div>
      <p>{t('illustrative')}</p><Rates /><Boundary />
    </Section>
  );
}

function Trade() {
  const { t } = usePrefs();
  return <Section><TradeData /><Panel title={t('trust')}><p>{t('tradeText')}</p></Panel><Panel title={t('policySources')}><p>{t('policyNote')}</p><p>{t('regulatory')}</p></Panel><Boundary /></Section>;
}

function Videos() {
  const { t } = usePrefs();
  const video = (key, n) => <Card title={t(key)} level="h2" key={key}><video controls playsInline preload="none" src={asset(`asset-${String(n).padStart(2, '0')}.mp4`)} aria-label={t(key)} /></Card>;
  return <Section><div className="video-feature">{video('introVideo', 7)}</div><div className="grid3 video-grid">{['buyerVideo', 'sellerVideo', 'inspectorVideo', 'adminVideo'].map((k, i) => video(k, 8 + i))}</div><Start /></Section>;
}

function Legal() {
  const { t } = usePrefs();
  return <Section><Panel title={t('legal')}><p>{t('legalText')}</p><p>{t('legalPending')}</p></Panel><Panel title={t('noGuaranteeTitle')}><p>{t('notGuarantee')}</p></Panel><Boundary /></Section>;
}

// Page: [content, title, introduction]
const PAGES = {
  features: [Features, 'featuresTitle', 'featuresIntro'],
  how: [How, 'workflowTitle', 'contactText'],
  guide: [Guide, 'materialTitle', 'materialIntro'],
  quality: [Quality, 'qualityTitle', 'qualityIntro'],
  intel: [Intel, 'intelTitle', 'intelPageIntro'],
  pricing: [Pricing, 'priceTitle', 'boundary'],
  trade: [Trade, 'tradeTitle', 'tradeText'],
  videos: [Videos, 'videos', 'existingVideos'],
  legal: [Legal, 'legal', 'demoLegal']
};

function InnerPage({ tab }) {
  const { t } = usePrefs();
  const [Content, title, intro] = PAGES[tab];
  return <><section className="pagehero"><div className="wrap"><div className="crumb">{t(tab)}</div><h1>{t(title)}</h1><p>{t(intro)}</p></div></section><Content /></>;
}

export default function Website({ tab }) {
  return tab === 'home' ? <Home /> : <InnerPage tab={tab} />;
}

