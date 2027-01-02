import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { usePrefs } from './lib/prefs.jsx';

const key = 'scrapintel-analytics-v1';
function readChoice() {
  try { return localStorage.getItem(key); } catch { return null; }
}

let started = false;
function track(path) {
  if (!started) {
    // Official PostHog browser loader. Only load after explicit consent.
    !function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}(p=t.createElement("script")).type="text/javascript",p.crossOrigin="anonymous",p.async=!0,p.src=s.api_host.replace(".i.posthog.com","-assets.i.posthog.com")+"/static/array.js",(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",u.people=u.people||[],Object.defineProperty(u,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e}}),Object.defineProperty(u.people,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(){return u.toString(1)+".people (stub)"}}),o="init capture register register_once register_for_session unregister unregister_for_session getFeatureFlag getFeatureFlagResult isFeatureEnabled reloadFeatureFlags updateEarlyAccessFeatureEnrollment getEarlyAccessFeatures on onFeatureFlags onSessionId getSurveys getActiveMatchingSurveys renderSurvey canRenderSurvey getNextSurveyStep identify setPersonProperties group resetGroups setPersonPropertiesForFlags resetPersonPropertiesForFlags setGroupPropertiesForFlags resetGroupPropertiesForFlags reset get_distinct_id getGroups get_session_id get_session_replay_url alias set_config startSessionRecording stopSessionRecording sessionRecordingStarted captureException loadToolbar get_property getSessionProperty createPersonProfile opt_in_capturing opt_out_capturing has_opted_in_capturing has_opted_out_capturing clear_opt_in_out_capturing debug".split(" "),n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);
    window.posthog.init('phc_nLw3dEkfNYDk9ycpensxQgM59NW2SbgKZaTpBViFMQoH', {
      api_host: 'https://eu.i.posthog.com',
      defaults: '2026-08-30',
      persistence: 'memory',
      person_profiles: 'never',
      capture_pageview: false,
      capture_pageleave: false,
      autocapture: false,
      disable_session_recording: true,
      disable_surveys: true,
      disable_external_dependency_loading: true,
      advanced_disable_flags: true,
      capture_exceptions: false,
      capture_performance: false,
      before_send(event) {
        if (event?.event !== '$pageview') return null;
        const { distinct_id, $current_url, $pathname } = event.properties;
        event.properties = { distinct_id, $current_url, $pathname };
        return event;
      }
    });
    started = true;
  }
  window.posthog.capture('$pageview', { $current_url: location.origin + path, $pathname: path });
}

const labels = {
  en: ['Allow PostHog EU to measure public page views?', 'Allow', 'Decline', 'Analytics settings'],
  de: ['Darf PostHog EU öffentliche Seitenaufrufe messen?', 'Erlauben', 'Ablehnen', 'Analyse-Einstellungen'],
  hi: ['क्या PostHog EU सार्वजनिक पेज के व्यू गिन सकता है?', 'अनुमति दें', 'मना करें', 'एनालिटिक्स सेटिंग्स']
};

export default function Analytics({ tabs }) {
  const { pathname } = useLocation();
  const { prefs } = usePrefs();
  const [choice, setChoice] = useState(readChoice);
  const [open, setOpen] = useState(false);
  const last = useRef(null);
  const [question, yes, no, settings] = labels[prefs.lang] || labels.en;
  const allowed = ['/', '/demo', '/marketplace', '/requirements', ...tabs.map(t => '/' + t)];
  const page = allowed.includes(pathname) ? pathname : null;

  useEffect(() => {
    const sync = () => setChoice(readChoice());
    window.addEventListener('storage', sync);
    return () => window.removeEventListener('storage', sync);
  }, []);

  useEffect(() => {
    if (!page || choice !== 'yes') { last.current = null; return; }
    if (last.current === page) return;
    last.current = page;
    track(page);
  }, [choice, page]);

  function choose(value) {
    try { localStorage.setItem(key, value); } catch { /* use in-memory choice */ }
    setChoice(value);
    setOpen(false);
    if (started && value === 'no') window.location.reload();
  }

  if (!page) return null;
  return <aside aria-label={settings} style={{padding: 10, textAlign: 'center', background: '#132c39', color: 'white'}}>
    {choice && !open ? <button onClick={() => setOpen(true)}>{settings}</button> :
      <>{question} <button onClick={() => choose('yes')}>{yes}</button>{' '}
      <button onClick={() => choose('no')}>{no}</button></>}
  </aside>;
}
