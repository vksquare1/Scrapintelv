import assert from 'node:assert/strict';
import { accessible, fits, settled } from './checks.mjs';

const PATHS = ['/', '/features', '/marketplace', '/requirements', '/demo', '/how', '/guide', '/quality', '/intel', '/pricing', '/trade', '/videos', '/legal', '/register', '/login', '/forgot-password', '/verify-email#token=abc', '/outbox', '/nope'];
const VIEWS = [['de', 'dark', 390], ['hi', 'light', 390], ['en', 'light', 320], ['en', 'dark', 1280], ['en', 'light', 1280]];

export default async function website({ fresh, devBase, demoPw, problems, ok }) {
  await Promise.all(VIEWS.map(async ([lang, theme, width]) => {
    const page = await fresh(`${lang}-${theme}-${width}`, { viewport: { width, height: 800 } });
    await page.addInitScript(v => localStorage.setItem('scrapintel-prefs', v), JSON.stringify({ lang, theme, currency: 'INR' }));
    for (const path of PATHS) {
      const where = `${path} ${lang} ${theme} ${width}`;
      await page.goto(path);
      await settled(page);
      await fits(page, where, problems);
      await accessible(page, where, problems);
      ok(where);
    }
  }));

  const guest = await fresh('isolated-demo');
  await guest.goto('/marketplace');
  await guest.getByRole('heading', { name: 'Marketplace' }).waitFor();
  await guest.getByText('No confirmed public listings yet.').waitFor();
  await guest.goto('/');
  const websiteNav = guest.locator('.site-nav');
  const nav = await websiteNav.getByRole('link').allTextContents();
  assert.equal(nav[0], 'Home', 'value proposition must be first');
  assert.match(nav[1], /Features|Product/, 'product capabilities must be second');
  assert.equal(nav[2], 'How it works', 'workflow description must be third');
  assert.equal(nav.at(-1), 'Enter Demo', 'demo environment must be easy to reach');
  for (const label of ['Login', 'Register']) {
    assert.equal(await guest.locator('header').getByRole('link', { name: label, exact: true }).count(), 1);
    assert.equal(await guest.locator('main').getByRole('link', { name: label, exact: true }).count(), 0);
  }
  assert.equal(await guest.locator('.site-nav a[href="/requirements"]').count(), 0);
  assert.equal(await guest.locator('main a[href="/requirements"]').count(), 0);
  for (const role of ['buyer', 'seller', 'inspector']) {
    await guest.locator(`main a.button.primary[href="/register?role=${role}"]`).waitFor();
  }
  await guest.goto('/intel');
  await guest.getByRole('heading', { name: 'Optional paid service' }).waitFor();
  await guest.getByRole('heading', { name: 'Metal reference prices and trends' }).waitFor();
  await guest.getByRole('heading', { name: 'Compare published asking prices' }).waitFor();
  assert.equal(await guest.locator('main .metric').count(), 0, 'subscription price belongs on Pricing only');
  await guest.goto('/');
  await websiteNav.getByRole('link', { name: 'Enter Demo' }).click();
  await guest.waitForURL('**/demo');
  await guest.locator('.demo-warning').getByText('Demo · Sample data only. No real records, payments or emails.').waitFor();
  const mutatingRequests = [];
  guest.on('request', request => {
    if (new URL(request.url()).pathname.startsWith('/api/') && !['GET','HEAD','OPTIONS'].includes(request.method())) {
      mutatingRequests.push(`${request.method()} ${request.url()}`);
    }
  });
  const roles = guest.getByLabel('I am a');
  await guest.getByLabel('Grade', { exact: true }).fill('QA Sample Copper');
  const workflow = [
    ['seller', 'Publish sample lot'], ['buyer', 'Send sample enquiry'],
    ['seller', 'Accept contact'], ['buyer', 'Request inspection'],
    ['admin', 'Prepare inspection quote'], ['buyer', 'Simulate payment'],
    ['admin', 'Assign inspector'], ['inspector', 'Submit report'], ['admin', 'Release report']
  ];
  for (const [role, action] of workflow) {
    await roles.selectOption(role);
    if (action === 'Send sample enquiry') {
      await guest.getByRole('navigation', { name: 'Workspace' }).getByRole('button', { name: 'Find German sellers', exact: true }).click();
      const search = guest.getByRole('searchbox', { name: /Search metal/ });
      await search.fill('no matching lot');
      assert.equal(await guest.getByRole('heading', { name: 'QA Sample Copper', exact: true }).count(), 0);
      await search.fill('7404');
      await guest.getByRole('heading', { name: 'QA Sample Copper', exact: true }).waitFor();
      await guest.getByRole('button', { name: 'Save lot', exact: true }).click();
      await guest.getByRole('button', { name: 'Remove saved', exact: true }).waitFor();
      await guest.getByRole('navigation', { name: 'Workspace' }).getByRole('button', { name: 'Overview', exact: true }).click();
    }
    await guest.getByRole('button', { name: action, exact: true }).click();
    ok(`sample workflow: ${role} ${action}`);
  }
  await guest.getByRole('heading', { name: 'Sample report delivered', exact: true }).waitFor();
  await roles.selectOption('buyer');
  await guest.getByRole('navigation', { name: 'Workspace' }).getByRole('button', { name: 'Reports', exact: true }).click();
  await guest.getByText('Sample report delivered', { exact: true }).waitFor();
  await guest.getByText('Copper · QA Sample Copper · 24 t', { exact: true }).waitFor();
  const savedState = await guest.evaluate(() => JSON.parse(localStorage.getItem('scrapintel-isolated-demo-v2')));
  assert.equal(savedState.step, 9);
  await guest.reload();
  await guest.getByText('Sample report delivered', { exact: true }).waitFor();
  await guest.getByRole('button', { name: 'Reset Demo', exact: true }).click();
  assert.equal(await roles.inputValue(), 'seller');
  await guest.getByRole('button', { name: 'Publish sample lot' }).waitFor();
  assert.deepEqual(mutatingRequests, [], 'isolated sample workflow must not call mutating API');
  await guest.getByRole('link', { name: 'Exit Demo' }).click();
  await guest.waitForURL(url => url.pathname === '/');
  await guest.goto('/marketplace');
  await guest.getByText('No confirmed public listings yet.').waitFor();
  ok('marketplace and full four-role isolated sample walkthrough');

  await guest.goto('/trade');
  const annual = guest.getByRole('table', { name: 'Annual reported exports by HS code' });
  await annual.waitFor();
  const annualText = await annual.innerText();
  for (const value of ['7404', '7602', '7902', '2021', '2022', '2023', '2024', '2025']) {
    assert.ok(annualText.includes(value), `annual trade table must include ${value}`);
  }
  assert.match(annualText, /Not available/i, 'missing observation must not be reported as zero');
  ok('annual reported trade by all three HS codes, missing observation preserved');

  const page = await fresh('dev');
  await page.goto(`${devBase}/react/login`);
  await page.getByLabel('Business email').fill('buyer-a@demo.example.com');
  await page.getByLabel('Password', { exact: true }).fill(demoPw);
  await page.locator('form').getByRole('button', { name: 'Login' }).click();
  await page.getByText('Your account is approved').waitFor();
  ok('sign-in through the Vite dev server');
}

