// Historic annual gross exports, Germany reporter, India partner.
// World Bank WITS / UN Comtrade, HS 1988/92 (H0) six-digit codes.
// Source reports value in thousands of nominal US dollars; multiply by 1,000.
// Checked 2027-01-01. Data may be revised; no fabricated or mirror observations.
// 2025 zinc was not verifiable from the Germany-reporter source; null is not zero.
export const REPORTED_TRADE_AS_OF = '2027-01-01';
const observations = [
  [2021,'7404',46902000,191684870],
  [2021,'7602',58874000,101842220],
  [2021,'7902',7171040,17316030],
  [2022,'7404',34868000,171347730],
  [2022,'7602',47735800,96524100],
  [2022,'7902',8217220,21877280],
  [2023,'7404',32399300,156438520],
  [2023,'7602',52725300,93343880],
  [2023,'7902',4993380,10726290],
  [2024,'7404',38786900,204801410],
  [2024,'7602',63151100,120040590],
  [2024,'7902',5868990,12678810],
  [2025,'7404',47786800,248490380],
  [2025,'7602',68387100,142127180],
  [2025,'7902',null,null],
];
export const ANNUAL_TRADE = Object.freeze(observations.map(([year,hs,kg,usd]) =>
  Object.freeze({year,hs,kg,usd,source: kg === null ? null :
    `https://wits.worldbank.org/trade/comtrade/en/country/DEU/year/${year}/tradeflow/Exports/partner/ALL/product/${hs}00`})
));
