import assert from 'node:assert/strict';
import { accessible } from './checks.mjs';

/** Signs in, moves around and answers a dialog without a mouse. */
export default async function keyboard({ fresh, demoPw, problems, ok }) {
  const page = await fresh('keyboard');
  const press = key => page.keyboard.press(key);
  const focused = () => page.evaluate(() => document.activeElement.textContent.trim() || document.activeElement.name);
  const tabTo = async text => {
    for (let i = 0; i < 60; i++) {
      await press('Tab');
      if ((await focused()) === text) return;
    }
    throw new Error(`Tab never reached "${text}"`);
  };
  await page.goto('/login');
  await page.getByRole('heading', { level: 1 }).waitFor();
  await press('Tab');
  assert.equal(await focused(), 'Skip to content');
  const ring = await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
  assert.notEqual(ring, 'none', 'the focused element has no visible outline');
  await press('Enter');
  await tabTo('email');
  await page.keyboard.type('admin@demo.example.com');
  await press('Tab');
  await page.keyboard.type(demoPw);
  await press('Enter');
  await page.waitForURL('**/app');
  ok('sign in');

  await tabTo('☰Users');
  await press('Enter');
  await page.waitForURL('**/app/users');
  await page.getByRole('heading', { level: 1, name: 'Users' }).waitFor();
  assert.match(await page.title(), /^Users/);
  assert.equal(await page.evaluate(() => document.activeElement.tagName), 'H1', 'focus moves to the new page');
  ok('change page');

  await page.locator('.card').first().waitFor();
  await tabTo('Suspend');
  await press('Enter');
  await page.locator('dialog[open]').waitFor();
  await accessible(page, 'dialog', problems);
  await press('Escape');
  await page.locator('dialog').waitFor({ state: 'detached' });
  assert.equal(await focused(), 'Suspend', 'focus returns to the button that opened the dialog');
  ok('dialog');
}
