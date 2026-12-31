import assert from 'node:assert/strict';
import { PW } from './setup.mjs';

export default async function operations({ fresh, login, demoPw, ok }) {
  const [b, a, m] = [await fresh('buyer'), await fresh('admin'), await fresh('member')];
  await login(b, 'buyer-a@demo.example.com', demoPw);
  await login(a, 'admin@demo.example.com', demoPw);
  await a.waitForURL('**/app');
  await b.waitForURL('**/app');
  // Subscription
  await b.goto('/app/intel');
  await b.getByRole('button', { name: 'Simulate failed payment' }).click();
  await b.getByText('The payment failed.').waitFor();
  await b.getByRole('button', { name: 'Simulate successful payment' }).click();
  await b.getByText('The next payment is due on').waitFor();
  await b.getByText('Made-up example').first().waitFor();
  await b.getByRole('button', { name: 'Cancel subscription' }).click();
  await b.getByRole('button', { name: 'Keep the subscription' }).click();
  await b.getByRole('button', { name: 'Cancel subscription' }).waitFor();
  ok('subscription and market data');
  await a.goto('/app/market-prices');
  await a.getByLabel('Metal').selectOption('Zinc');
  await a.getByLabel('Price (EUR per tonne)').fill('2755.5');
  await a.getByLabel('Date', { exact: true }).fill('2026-10-01');
  await a.getByLabel('Source').fill('Browser check');
  await a.getByRole('button', { name: 'Save' }).click();
  await a.locator('td', { hasText: 'Browser check' }).waitFor();
  await a.locator('tr', { hasText: 'Browser check' }).getByRole('button', { name: 'Remove' }).click();
  await a.locator('td', { hasText: 'Browser check' }).waitFor({ state: 'detached' });
  ok('reference prices');
  // A new seller
  const post = (p, path, data, method = 'POST') =>
    p.evaluate(
      async ([path, data, method]) => {
        const s = await (await fetch('/api/auth/session')).json();
        const r = await fetch('/api' + path, {
          method,
          headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf || '' },
          body: JSON.stringify(data)
        });
        if (!r.ok) throw new Error(path + ' ' + (await r.text()));
        return r.json();
      },
      [path, data, method]
    );
  await m.goto('/login');
  await post(m, '/auth/register', {
    role: 'seller',
    name: 'Tom Ops',
    email: 'tom@ops.example',
    phone: '+49 203 555 0111',
    password: PW,
    company: 'Ops Metall',
    city: 'Essen',
    registration: 'HRB 9',
    details: 'Copper recycler'
  });
  await m.goto('/outbox');
  await m.locator('.mail', { hasText: 'tom@ops.example' }).first().locator('a').first().click();
  await m.getByLabel('Password', { exact: true }).fill(PW);
  await m.getByRole('button', { name: 'Confirm your email' }).click();
  await m.getByText('Email confirmed').waitFor();
  await a.goto('/app/notices');
  await a.locator('.notices li', { hasText: 'Ops Metall' }).getByRole('button', { name: 'View' }).click();
  await a.waitForURL('**/applications');
  await a.locator('.card', { hasText: 'Ops Metall' }).getByRole('button', { name: 'Approve' }).click();
  await a.locator('dialog').getByRole('button', { name: 'Approve' }).click();
  await a.locator('dialog').waitFor({ state: 'detached' });
  await login(m, 'tom@ops.example', PW);
  await m.waitForURL('**/app');
  await m.locator('.badge', { hasText: '1' }).waitFor();
  await m.getByRole('link', { name: 'Notifications' }).click();
  await m.getByText('Your account was approved').waitFor();
  await m.getByRole('button', { name: 'Mark all as read' }).click();
  await m.locator('.badge').waitFor({ state: 'detached' });
  ok('notifications and badge');
  // Removing a lot
  await post(m, '/my/lots', {
    metal: 'Copper',
    grade: 'Moderate me',
    quantity_kg: 1000,
    price_cents: 100000,
    city: 'Essen',
    spec: 'Something doubtful',
    status: 'published'
  });
  await a.goto('/app/lots');
  await a
    .locator('.card img')
    .first()
    .evaluate(x => x.decode());
  await a.locator('.card', { hasText: 'Moderate me' }).getByRole('button', { name: 'Remove lot' }).click();
  await a.getByLabel('Reason').fill('Not a real lot');
  await a.locator('dialog').getByRole('button', { name: 'Remove lot' }).click();
  await a.locator('.card', { hasText: 'Moderate me' }).waitFor({ state: 'detached' });
  ok('remove a lot');
  // Suspension
  const users = async () => {
    await a.goto('/app/users');
    await a.getByPlaceholder('Search name').fill('tom@ops');
    return a.locator('.card', { hasText: 'Ops Metall' });
  };
  await (await users()).getByRole('button', { name: 'Suspend' }).click();
  await a.getByLabel('Reason').fill('Checking the account');
  await a.locator('dialog').getByRole('button', { name: 'Suspend' }).click();
  await a.locator('.chip', { hasText: 'Suspended' }).waitFor();
  await m.goto('/app/lots');
  await m.waitForURL('**/login');
  await login(m, 'tom@ops.example', PW);
  await m.getByText('This account is suspended.').waitFor();
  await a.locator('.card', { hasText: 'Ops Metall' }).getByRole('button', { name: 'Lift suspension' }).click();
  await a.locator('dialog').getByRole('button', { name: 'Lift suspension' }).click();
  await a.locator('.chip', { hasText: 'Active' }).waitFor();
  ok('suspend and reactivate');
  // Own data and deletion
  await login(m, 'tom@ops.example', PW);
  await m.waitForURL(/\/app/);
  await m.goto('/app/settings');
  const save = async (p, link) => {
    const [d] = await Promise.all([p.waitForEvent('download'), link.click()]);
    assert.equal(await d.failure(), null);
    return d.suggestedFilename();
  };
  assert.match(await save(m, m.getByRole('link', { name: 'Download my data' })), /my-data.*zip/);
  const ask = m.locator('.panel', { hasText: 'Delete account' });
  await ask.getByLabel('Confirm with your password').fill('wrong-password-1');
  await ask.getByRole('button', { name: 'Ask for deletion' }).click();
  await m.getByText('The password is not correct.').waitFor();
  await ask.getByLabel('Confirm with your password').fill(PW);
  await ask.getByRole('button', { name: 'Ask for deletion' }).click();
  await m.getByRole('button', { name: 'Withdraw request' }).waitFor();
  await a.goto('/app/privacy');
  await a.locator('.card', { hasText: 'Ops Metall' }).getByRole('button', { name: 'Delete account' }).click();
  await a.locator('dialog').getByRole('button', { name: 'Delete account' }).click();
  await a.locator('dialog').waitFor({ state: 'detached' });
  await login(m, 'tom@ops.example', PW);
  await m.getByText('Email or password is not correct.').waitFor();
  ok('own data and account deletion');
  // Exports
  await a.goto('/app/audit');
  await a.locator('td', { hasText: 'privacy.deletion_completed' }).waitFor();
  await save(a, a.getByRole('link', { name: 'Export Excel' }));
  await save(a, a.getByRole('link', { name: 'Export CSV' }));
  for (const [p, path] of [
    [b, 'lots'],
    [b, 'contacts'],
    [b, 'bookings'],
    [b, 'payments'],
    [a, 'users']
  ]) {
    await p.goto(`/app/${path}`);
    await save(p, p.getByRole('link', { name: 'Export CSV' }));
  }
  ok('activity log and exports');
}
