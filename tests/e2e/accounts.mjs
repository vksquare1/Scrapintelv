import assert from 'node:assert/strict';
import { PW } from './setup.mjs';

const PW2 = 'Another-Good-One-9';

export default async function accounts({ fresh, login, mail, demoPw, ok }) {
  const m = await fresh('member'),
    a = await fresh('admin');
  await m.goto('/');
  await m.locator('header').getByRole('link', { name: 'Register', exact: true }).click();
  await m.getByLabel('I am a').selectOption('seller');
  assert.equal(await m.getByLabel('I am a').inputValue(), 'seller');
  const fill = async o => {
    for (const [k, v] of Object.entries(o)) await m.getByLabel(k, { exact: true }).fill(v);
  };
  await fill({
    'Your name': 'Lena Vogt',
    'Business email': 'lena@rhein.example',
    Phone: 'abc',
    Company: 'Rhein Metall',
    'City / region': 'Duisburg',
    'Company ID / qualification': 'HRB 1',
    Details: 'Copper and zinc recycler',
    Password: PW,
    'Repeat password': 'different-1'
  });
  const submit = m.locator('form').getByRole('button', { name: 'Create account' });
  await submit.click();
  await m.getByText('The passwords do not match.').waitFor();
  await fill({ 'Repeat password': PW });
  await submit.click();
  await m.getByText('Enter a valid phone number').waitFor();
  assert.equal(await m.getByLabel('Company', { exact: true }).inputValue(), 'Rhein Metall');
  await fill({ Phone: '+49 203 555 0100' });
  await submit.click();
  await m.getByText('Check your email').waitFor();
  ok('register, field errors keep input');
  await login(m, 'lena@rhein.example', PW);
  await m.getByText('Please confirm your email address first.').waitFor();
  await m.getByRole('button', { name: 'Send a new confirmation link' }).click();
  await m.getByText('Check your email').waitFor();
  ok('unverified login offers resend');
  await mail(m, 'Confirm your');
  await m.getByRole('button', { name: 'Confirm your email' }).waitFor();
  assert(!m.url().includes('token'), m.url());
  await m.getByLabel('Password', { exact: true }).fill(PW2);
  await m.getByRole('button', { name: 'Confirm your email' }).click();
  await m.getByText('The password is not correct.').waitFor();
  await m.getByLabel('Password', { exact: true }).fill(PW);
  await m.getByRole('button', { name: 'Confirm your email' }).click();
  await m.getByText('Email confirmed.').waitFor();
  ok('verify');
  await login(m, 'lena@rhein.example', PW);
  await m.getByText('being reviewed').waitFor();
  ok('pending status');
  await m.goto('/app/applications');
  await m.getByText('being reviewed').waitFor();
  ok('member redirected from admin page');
  await a.goto('/app/applications');
  await a.waitForURL('**/login');
  await a.getByLabel('Business email').fill('admin@demo.example.com');
  await a.getByLabel('Password', { exact: true }).fill(demoPw);
  await a.locator('form').getByRole('button', { name: 'Login' }).click();
  await a.waitForURL('**/app/applications');
  await a.getByText('Rhein Metall').waitFor();
  ok('login returns to requested page');
  const box = a.getByRole('searchbox');
  await box.pressSequentially('rhein');
  assert.equal(await box.inputValue(), 'rhein');
  ok('search keeps focus');
  await a.locator('.card', { hasText: 'Rhein Metall' }).getByRole('button', { name: 'Reject' }).click();
  await a.locator('dialog textarea').fill('Registration number incomplete');
  await a.locator('dialog form').getByRole('button', { name: 'Reject' }).click();
  await a.getByText('Nothing found.').waitFor();
  await m.goto('/app');
  await m.getByText('Registration number incomplete').waitFor();
  await m.getByLabel('Company ID / qualification').fill('HRB 12345');
  await m.getByRole('button', { name: 'Resubmit application' }).click();
  await m.getByText('being reviewed').waitFor();
  ok('reject and resubmit');
  await a.getByRole('button', { name: 'Refresh' }).click();
  await a.locator('.card', { hasText: 'Rhein Metall' }).getByRole('button', { name: 'Approve' }).click();
  await a.locator('dialog form').getByRole('button', { name: 'Approve' }).click();
  await a.getByText('Nothing found.').waitFor();
  await m.reload();
  await m.getByText('Your account is approved').waitFor();
  ok('approve');
  await m.getByRole('link', { name: 'My profile' }).click();
  await m.getByLabel('Your name').fill('Lena V.');
  await m.getByRole('button', { name: 'Save' }).click();
  await m.getByText('Saved successfully.').waitFor();
  await m.reload();
  assert.equal(await m.getByLabel('Your name').inputValue(), 'Lena V.');
  ok('profile persists');
  await m.getByRole('link', { name: 'Settings' }).click();
  await m.getByLabel('Current password').fill(PW);
  await m.getByLabel('New password').fill(PW2);
  await m.getByLabel('Repeat password').fill(PW2);
  await m.getByRole('button', { name: 'Change password' }).click();
  await m.getByText('Saved successfully.').waitFor();
  ok('change password');
  await m.getByRole('button', { name: 'Logout' }).click();
  await m.waitForURL('**/login');
  await m.goto('/app');
  await m.waitForURL('**/login');
  ok('sign out');
  await m.getByRole('link', { name: 'Forgot your password?' }).click();
  await m.getByRole('button', { name: 'Send link' }).waitFor();
  await m.getByLabel('Business email').fill('lena@rhein.example');
  await m.getByRole('button', { name: 'Send link' }).click();
  await m.getByText('Check your email').waitFor();
  await mail(m, 'Reset your');
  await m.getByLabel('New password').fill(PW);
  await m.getByLabel('Repeat password').fill(PW);
  await m.getByRole('button', { name: 'Save' }).click();
  await m.getByText('Your password was changed.').waitFor();
  await login(m, 'lena@rhein.example', PW);
  await m.getByText('Your account is approved').waitFor();
  ok('forgot and reset');
}

