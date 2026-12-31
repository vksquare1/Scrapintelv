import { accessible, fits, settled } from './checks.mjs';

const PATHS = ['/', '/how', '/guide', '/quality', '/intel', '/pricing', '/trade', '/videos', '/legal', '/register', '/login', '/forgot-password', '/verify-email#token=abc', '/outbox', '/nope'];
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

  const page = await fresh('dev');
  await page.goto(`${devBase}/react/login`);
  await page.getByLabel('Business email').fill('buyer-a@demo.example.com');
  await page.getByLabel('Password', { exact: true }).fill(demoPw);
  await page.locator('form').getByRole('button', { name: 'Login' }).click();
  await page.getByText('Your account is approved').waitFor();
  ok('sign-in through the Vite dev server');
}
