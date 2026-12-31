import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from './api.js';
import { formatMoney } from './money.js';
import { MESSAGES } from './messages.mjs';

const KEY = 'scrapintel-prefs';
const CHOICES = { lang: ['en', 'de', 'hi'], currency: ['EUR', 'USD', 'INR'], theme: ['light', 'dark'] };
const LOCALE = { en: 'en-GB', de: 'de-DE', hi: 'hi-IN' };
const Context = createContext(null);

function load() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { /* unreadable: use defaults */ }
  return Object.fromEntries(Object.entries(CHOICES).map(([k, allowed]) => [k, allowed.includes(saved[k]) ? saved[k] : allowed[0]]));
}

export function PrefsProvider({ children }) {
  const [prefs, setPrefs] = useState(load);

  useEffect(() => {
    document.documentElement.lang = prefs.lang;
    document.documentElement.dataset.theme = prefs.theme;
    try { localStorage.setItem(KEY, JSON.stringify(prefs)); } catch { /* storage blocked: keep for this visit */ }
  }, [prefs]);

  // Metals, fees and rates, which administrators manage. null until loaded.
  const [catalogue, setCatalogue] = useState(null);
  const refreshCatalogue = useCallback(() => api('/catalogue').then(setCatalogue), []);
  useEffect(() => {
    let timer;
    const load = () => refreshCatalogue().catch(() => { clearTimeout(timer); timer = setTimeout(load, 5000); });
    const onVisible = () => document.visibilityState === 'visible' && load();
    load();
    document.addEventListener('visibilitychange', onVisible);
    return () => { clearTimeout(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, [refreshCatalogue]);

  const value = useMemo(() => ({
    prefs,
    setPref: (key, choice) => setPrefs(p => ({ ...p, [key]: choice })),
    t: key => MESSAGES[prefs.lang][key] ?? key,
    refreshCatalogue,
    fees: catalogue?.fees,
    metals: catalogue?.metals.filter(m => m.active) ?? [],
    allMetals: catalogue?.metals ?? [],
    corridor: [(MESSAGES[prefs.lang].route), ...(catalogue?.metals.filter(m => m.active).slice(0, 4).map(m => m[`name_${prefs.lang}`]) ?? [])].join(' · '),
    metal: code => catalogue?.metals.find(m => m.code === code)?.[`name_${prefs.lang}`] ?? code,
    money: cents => {
      if (cents === undefined) return '…';
      const rate = { USD: catalogue?.fees.usd_rate, INR: catalogue?.fees.inr_rate }[prefs.currency];
      return formatMoney(cents, prefs.lang, rate ? prefs.currency : 'EUR', rate);
    },
    number: value => new Intl.NumberFormat(LOCALE[prefs.lang], { maximumFractionDigits: 3 }).format(value),
    day: date => new Intl.DateTimeFormat(LOCALE[prefs.lang], { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(date)),
    dateTime: iso => new Intl.DateTimeFormat(LOCALE[prefs.lang], { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso))
  }), [prefs, catalogue, refreshCatalogue]);
  return <Context value={value}>{children}</Context>;
}

export const usePrefs = () => useContext(Context);
