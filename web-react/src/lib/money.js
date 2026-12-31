const LOCALE = { en: 'en-GB', de: 'de-DE', hi: 'hi-IN' };

/** Amounts are stored and charged in EUR cents. `rate` is only for showing another currency. */
export const formatMoney = (cents, lang, currency, rate = 1) => new Intl.NumberFormat(LOCALE[lang], {
  style: 'currency', currency, maximumFractionDigits: 2
}).format((cents / 100) * rate);
