import assert from 'node:assert/strict';
import { PHOTO, PHOTO_2 } from './setup.mjs';

export default async function inspection({ fresh, login, demoPw, ok }) {
  const [b, s, i, a] = await Promise.all(
    ['buyer-b', 'seller-b', 'inspector-b', 'admin'].map(async who => {
      const p = await fresh(who);
      await login(p, who + '@demo.example.com', demoPw);
      await p.getByRole('heading', { level: 1 }).waitFor();
      await p.waitForURL('**/app');
      return p;
    })
  );
  await b.goto('/app/lots');
  await b.locator('.card', { hasText: '6063 extrusion' }).getByRole('button', { name: 'Request contact' }).click();
  await b.getByText('Request sent').waitFor();
  await s.goto('/app/contacts');
  await s.getByRole('button', { name: 'Accept' }).click();
  await s.getByText('buyer-b@demo.example.com').waitFor();
  await b.goto('/app/contacts');
  await b.getByRole('link', { name: 'Book inspection' }).click();
  await b.getByLabel('Site address').fill('Hafenstr. 1, Nürnberg');
  await b.getByLabel('Visit date').fill(new Date().toLocaleDateString('sv-SE'));
  await b.getByRole('button', { name: 'Book inspection' }).click();
  await b.waitForURL(/bookings\/[0-9a-f-]{36}/);
  const url = b.url();
  await b.getByRole('button', { name: 'Simulate failed payment' }).click();
  await b.getByText('Payment failed').waitFor();
  await b.getByRole('button', { name: 'Simulate successful payment' }).click();
  await b.locator('dd', { hasText: /^Paid$/ }).waitFor();
  ok('book, failed payment, paid');
  await a.goto('/app/bookings?status=waiting');
  await a.locator('.card', { hasText: '6063' }).getByRole('link', { name: 'View' }).click();
  await a.getByLabel('Inspector', { exact: true }).waitFor();
  assert(
    (await a.getByLabel('Inspector', { exact: true }).locator('option').first().textContent()).startsWith('Inspector South')
  );
  await a.getByRole('button', { name: 'Assign inspector' }).click();
  await a.locator('dd', { hasText: 'Assigned' }).waitFor();
  ok('assign, nearest first');
  await i.goto(url);
  await i.getByRole('button', { name: 'Decline' }).click();
  await i.getByText('This field is required.').waitFor();
  await i.getByRole('button', { name: 'Accept' }).click();
  await i.getByRole('heading', { name: 'Prepare report' }).waitFor();
  await i.getByRole('button', { name: 'Submit final report' }).click();
  await i.getByText('Add at least one photo.').waitFor();
  await i.getByLabel('Observed grade').fill('Clean extrusion, größtenteils 6063');
  await i.locator('#report-photo').setInputFiles(PHOTO);
  await i.locator('.photo-strip img').waitFor();
  await i.getByRole('button', { name: 'Save draft' }).click();
  await i.getByText('Draft saved.').waitFor();
  await i.reload();
  await i.locator('.photo-strip img').waitFor();
  assert.match(await i.getByLabel('Observed grade').inputValue(), /größtenteils/);
  ok('answer, report draft survives reload');
  await b.goto(url);
  await b.getByText('Lot as booked').waitFor();
  assert.equal(await b.getByText('größtenteils').count(), 0);
  await i.locator('#report-photo').setInputFiles(PHOTO_2);
  await i.locator('.photo-strip img').nth(1).waitFor();
  await i.getByLabel('Observed quantity').fill('37.5');
  await i.getByLabel('Conformity verdict').selectOption('conforms');
  await i.getByLabel('Contamination').fill('None');
  await i.getByLabel('Sampling').fill('XRF, 5 samples');
  await i.getByLabel('Findings').fill('एल्यूमीनियम ठीक है. Matches the declared grade.');
  await i.getByRole('button', { name: 'Submit final report' }).click();
  await i.getByRole('link', { name: 'Download PDF' }).waitFor();
  ok('submit report');
  await b.getByRole('button', { name: 'Refresh' }).click();
  await b.getByText('größtenteils').waitFor();
  assert.equal(await b.locator('.photo-strip img').count(), 2);
  await b
    .locator('.photo-strip img')
    .nth(1)
    .evaluate(x => x.decode());
  const [d] = await Promise.all([b.waitForEvent('download'), b.getByRole('link', { name: 'Download PDF' }).click()]);
  assert.match(d.suggestedFilename(), /^inspection-.*\.pdf$/);
  ok('buyer reads report and downloads PDF');
  await b.goto(
    '/app/book/' + (await b.evaluate(async () => (await (await fetch('/api/lots?q=6063')).json()).items[0].id))
  );
  await b.getByLabel('Visit date').fill(new Date(Date.now() + 5 * 864e5).toLocaleDateString('sv-SE'));
  await b.getByRole('button', { name: 'Book inspection' }).click();
  await b.getByRole('button', { name: 'Simulate successful payment' }).click();
  await b.locator('dd', { hasText: /^Paid$/ }).waitFor();
  await b.getByRole('button', { name: 'Cancel inspection' }).click();
  await b.locator('dd', { hasText: 'Cancelled' }).waitFor();
  await b.goto('/app/payments');
  await b.getByText('Refunded').waitFor();
  assert.equal(await b.locator('tbody tr').count(), 3);
  ok('cancel and refund');
  await i.goto('/app/profile');
  await i.getByLabel('Zinc').uncheck();
  await i.locator('.panel', { hasText: 'Availability' }).getByRole('button', { name: 'Save' }).click();
  await i.getByText('Saved successfully.').waitFor();
  await a.goto('/app/network');
  await a.locator('.card', { hasText: 'Inspector South' }).getByText('Copper · Aluminium', { exact: true }).waitFor();
  ok('inspector availability');
}
