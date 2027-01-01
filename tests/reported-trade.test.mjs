import assert from 'node:assert/strict';
import test from 'node:test';
import { ANNUAL_TRADE, REPORTED_TRADE_AS_OF } from '../web-react/src/data/reportedAnnualTrade.js';

// Audited annual WITS/UN Comtrade Germany-reporter / India-partner observations.
// This protects the snapshot against swapped weight/value units and accidental zero-filling.
test('annual reported trade snapshot has complete year/HS keys and valid provenance', () => {
  assert.match(REPORTED_TRADE_AS_OF, /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(ANNUAL_TRADE.length, 15);
  assert.equal(new Set(ANNUAL_TRADE.map(r => `${r.year}/${r.hs}`)).size, 15);
  for (const year of [2021, 2022, 2023, 2024, 2025]) {
    assert.deepEqual(ANNUAL_TRADE.filter(r => r.year === year).map(r => r.hs).sort(), ['7404', '7602', '7902']);
  }
  for (const row of ANNUAL_TRADE) {
    if (row.year === 2025 && row.hs === '7902') {
      assert.equal(row.kg, null);
      assert.equal(row.usd, null);
      continue;
    }
    assert.ok(Number.isInteger(row.kg) && row.kg > 0);
    assert.ok(Number.isInteger(row.usd) && row.usd > 0);
    const source = new URL(row.source);
    assert.equal(source.origin, 'https://wits.worldbank.org');
    assert.match(source.pathname, new RegExp(`/DEU/year/${row.year}/tradeflow/Exports/`));
    assert.match(source.pathname, new RegExp(`/product/${row.hs}(00)?$`));
  }
});

test('2024 and 2025 official reported weights and nominal USD match audited WITS rows', () => {
  const expected = [
    [2024, '7404', 38_786_900, 204_801_410],
    [2024, '7602', 63_151_100, 120_040_590],
    [2024, '7902', 5_868_990, 12_678_810],
    [2025, '7404', 47_786_800, 248_490_380],
    [2025, '7602', 68_387_100, 142_127_180],
  ];
  for (const [year, hs, kg, usd] of expected) {
    const found = ANNUAL_TRADE.find(r => r.year === year && r.hs === hs);
    assert.deepEqual([found.kg, found.usd], [kg, usd]);
  }
});
