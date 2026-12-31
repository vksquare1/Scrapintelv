import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const axe = readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');
const RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'];
const LOADING = ['Loading…', 'Wird geladen…', 'लोड हो रहा है…'];

/** Waits until the page shows its content rather than a loading note. */
export async function settled(page) {
  await page.locator('h1').first().waitFor();
  await page.waitForFunction(words => ![...document.querySelectorAll('p, div, [role=status]')].some(e => words.includes(e.textContent.trim())), LOADING);
}

export async function fits(page, where, problems) {
  const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (extra > 0) problems.push(`${where}: ${extra}px too wide`);
  const broken = await page.evaluate(() => [...document.images].filter(i => i.complete && !i.naturalWidth).map(i => i.src));
  if (broken.length) problems.push(`${where}: broken images ${broken}`);
}

/** WCAG 2.2 A and AA, as far as a program can judge them. */
export async function accessible(page, where, problems) {
  if (!(await page.evaluate(() => 'axe' in window))) await page.evaluate(axe);
  const found = await page.evaluate(async rules => {
    const { violations } = await window.axe.run(document, { runOnly: rules, resultTypes: ['violations'] });
    return violations.map(v => `${v.id}: ${v.nodes.slice(0, 3).map(n => `${n.target.join(' ')} (${n.any[0]?.message ?? v.help})`).join('; ')}`);
  }, RULES);
  problems.push(...found.map(text => `${where}: ${text}`));
}

export const setPrefs = (page, prefs) => page.evaluate(v => localStorage.setItem('scrapintel-prefs', JSON.stringify(v)), { currency: 'INR', ...prefs });
