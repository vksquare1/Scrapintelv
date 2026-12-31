import assert from 'node:assert/strict';

/** The website and the portal are two places, with a door between them. */
export default async function shells({ fresh, login, demoPw, ok }) {
  const page = await fresh('visitor');
  const header = page.locator('header');
  await page.goto('/');
  await header.getByRole('link', { name: 'Register', exact: true }).click();
  await page.waitForURL('**/register');
  assert.equal(await page.locator('.site-nav').count(), 0, 'no website menu in the portal');
  await page.getByRole('link', { name: 'Visit website' }).click();
  await header.getByRole('link', { name: 'Login' }).click();
  await page.waitForURL('**/login');
  await page.waitForFunction(() => document.title === 'Login · ScrapIntel Portal');
  ok('from the website to login and registration');

  await login(page, 'buyer-a@demo.example.com', demoPw);
  await page.waitForURL('**/app');
  assert.equal(await page.locator('.site-nav, .footer-grid').count(), 0, 'no website menu in the portal');
  await page.getByRole('link', { name: 'Visit website' }).click();
  await page.locator('.site-nav').waitFor();
  assert.equal(await header.getByRole('link', { name: 'Login' }).count(), 0);
  await header.getByRole('link', { name: 'Open portal' }).click();
  await page.waitForURL('**/app');
  ok('between website and portal when logged in');
}
