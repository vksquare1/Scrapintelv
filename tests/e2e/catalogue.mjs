import assert from 'node:assert/strict';
import { accessible } from './checks.mjs';

/** Runs alone: it changes metals and prices that every other journey reads. */
export default async function catalogue({ fresh, login, demoPw, problems, ok }) {
  const [a, s, v] = [await fresh('admin'), await fresh('seller'), await fresh('visitor')];
  await login(a, 'admin@demo.example.com', demoPw);
  await login(s, 'seller-b@demo.example.com', demoPw);
  await Promise.all([a.waitForURL('**/app'), s.waitForURL('**/app')]);
  await a.getByRole('link', { name: 'Catalogue & fees' }).click();
  await a.getByRole('button', { name: 'Add metal' }).click();
  const dialog = a.locator('dialog');
  await accessible(a, 'metal dialog', problems);
  await dialog.getByLabel('Name in English').fill('Copper');
  await dialog.getByLabel('Name in German').fill('Messing');
  await dialog.getByLabel('Name in Hindi').fill('पीतल');
  await dialog.getByLabel('HS code').fill('7404');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await dialog.getByText('Another metal already has this name.').waitFor();
  await dialog.getByLabel('Name in English').fill('Brass');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await dialog.waitFor({ state: 'detached' });
  await a.locator('tr', { hasText: 'Brass' }).waitFor();
  ok('add a metal');

  const metals = async () => {
    await s.goto('/app/lots/new');
    await s.getByLabel('Metal').waitFor();
    return s.getByLabel('Metal').locator('option').allTextContents();
  };
  assert.deepEqual(await metals(), ['Copper', 'Aluminium', 'Zinc', 'Brass']);
  await s.getByLabel('Metal').selectOption({ label: 'Brass' });
  await s.getByText('HS 7404').waitFor();
  await v.goto('/guide');
  await v.getByRole('heading', { name: 'Brass' }).waitFor();
  ok('new metal on the website and in Add lot');

  await a.getByRole('button', { name: 'Edit: Brass' }).click();
  await dialog.getByLabel('Sellers can choose this metal').uncheck();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await a.locator('tr', { hasText: 'Brass' }).getByText('Off').waitFor();
  assert.deepEqual(await metals(), ['Copper', 'Aluminium', 'Zinc']);
  ok('switch a metal off');

  const stale = await fresh('second-admin');
  await login(stale, 'admin@demo.example.com', demoPw);
  await stale.waitForURL('**/app');
  await stale.goto('/app/catalogue');
  await stale.getByLabel('Inspection fee (EUR)').fill('1');
  await a.getByLabel('Inspection fee (EUR)').fill('612.5');
  await a.getByLabel('Indian rupees for 1 euro').fill('100');
  await a.getByRole('button', { name: 'Save' }).click();
  await a.getByText('Saved successfully.').waitFor();
  await stale.getByRole('button', { name: 'Save' }).click();
  await stale.getByRole('button', { name: 'Load the latest version' }).click();
  await stale.waitForFunction(() => document.querySelector('[name=inspection_fee_cents]')?.value === '612.5');
  ok('fees, and a conflicting change is refused');

  await v.goto('/pricing');
  await v.getByText('€612.50').first().waitFor();
  await v.getByLabel('Currency').selectOption('INR');
  await v.getByText('₹61,250').first().waitFor();
  ok('website shows the new fee and rate');
}
