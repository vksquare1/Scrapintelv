// The portal in a real browser: npm run test:e2e. Needs Google Chrome.
import assert from 'node:assert/strict';
import test from 'node:test';
import accounts from './accounts.mjs';
import catalogue from './catalogue.mjs';
import inspection from './inspection.mjs';
import keyboard from './keyboard.mjs';
import market from './market.mjs';
import operations from './operations.mjs';
import pages from './pages.mjs';
import { run, start } from './setup.mjs';
import shells from './shells.mjs';
import website from './website.mjs';

test('the portal in Chrome', { concurrency: 6, timeout: 180_000 }, async t => {
  const portal = await start();
  const all = journeys => Promise.all(Object.entries(journeys).map(([name, journey]) => t.test(name, () => run(portal, name, journey))));
  try {
    await all({ accounts, market, inspection, operations, website, shells });
    await all({ pages, keyboard }); // Uses the records the first group created.
    await all({ catalogue });
    assert.doesNotMatch(portal.serverLog(), /Traceback|Unhandled error/);
  } finally {
    await portal.stop();
  }
});
