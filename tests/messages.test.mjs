import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { MESSAGES } from '../web-react/src/lib/messages.mjs';
import { formatMoney } from '../web-react/src/lib/money.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const known = key => key in MESSAGES.en;

test('messages are complete in every language', () => {
  for (const lang of ['en', 'de', 'hi']) {
    for (const [key, text] of Object.entries(MESSAGES[lang])) assert(text?.trim(), `${lang}.${key}`);
  }
});

test('every error key the API can return has a message', () => {
  const app = '../backend/app/';
  const files = [...readdirSync(new URL(app, import.meta.url)), ...readdirSync(new URL(`${app}routers/`, import.meta.url)).map(f => `routers/${f}`)];
  const keys = new Set();
  for (const file of files.filter(f => f.endsWith('.py'))) {
    const source = read(app + file);
    for (const m of source.matchAll(/(?:AppError|error_response)\(\s*\d+,\s*"(\w+)"(?:,\s*\{"\w+": "(\w+)"\})?/g)) { keys.add(m[1]); if (m[2]) keys.add(m[2]); }
    for (const m of source.matchAll(/PydanticCustomError\("(\w+)"/g)) keys.add(m[1]);
  }
  for (const key of ['required', 'tooShort', 'tooLong', 'invalidValue', 'forbidden', 'notFound', 'badRequest', 'serverError', 'offlineError']) keys.add(key);
  assert(keys.size > 20, 'the scan found too few keys');
  assert.deepEqual([...keys].filter(k => !known(k)), []);
});

test('every literal key used by the UI exists', () => {
  const src = new URL('../web-react/src/', import.meta.url);
  const missing = [];
  for (const file of readdirSync(src, { recursive: true }).filter(f => f.endsWith('.jsx'))) {
    const source = readFileSync(new URL(file.replaceAll('\\', '/'), src), 'utf8');
    for (const m of source.matchAll(/\bt\('(\w+)'\)/g)) if (!known(m[1])) missing.push(`${file}: ${m[1]}`);
  }
  assert.deepEqual(missing, []);
});

test('amounts are stored in EUR cents and converted for display', () => {
  assert.match(formatMoney(50000, 'en', 'EUR'), /500/);
  assert.match(formatMoney(50000, 'en', 'INR', 90), /45,000/);
});

test('every notification kind has a message', () => {
  const kinds = read('../backend/app/notices.py').match(/KINDS = \(([^)]*)\)/)[1].match(/\w+/g);
  assert(kinds.length > 10, 'the scan found too few kinds');
  assert.deepEqual(kinds.filter(k => !known(`notice_${k}`)), []);
});
