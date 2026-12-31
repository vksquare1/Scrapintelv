import { accessible, fits, setPrefs, settled } from './checks.mjs';

const COMMON = ['', '/notices', '/profile', '/settings', '/bookings', '/reports'];
const ROLES = {
  'buyer-a': [...COMMON, '/lots', '/saved', '/contacts', '/intel', '/payments'],
  'buyer-b': ['/bookings/:open'],
  'seller-b': [...COMMON, '/lots', '/lots/new', '/contacts', '/bookings/:open'],
  'inspector-b': [...COMMON, '/bookings/:open'],
  admin: [...COMMON, '/applications', '/users', '/network', '/payments', '/lots', '/market-prices', '/catalogue', '/audit', '/privacy', '/bookings/:open']
};

/** Every page behind the sign-in: fits a phone in every language, and is accessible in both themes. */
export default async function pages({ fresh, login, demoPw, problems, ok }) {
  await Promise.all(Object.entries(ROLES).map(async ([who, paths]) => {
    const page = await fresh(who);
    await login(page, `${who}@demo.example.com`, demoPw);
    await page.waitForURL('**/app');
    const submitted = await page.evaluate(async () => (await (await fetch('/api/bookings?status=submitted')).json()).items?.[0]?.id);
    for (const path of paths) {
      const url = `/app${path.replace(':open', submitted)}`;
      for (const theme of ['light', 'dark']) {
        await setPrefs(page, { lang: 'en', theme });
        await page.goto(url);
        await settled(page);
        await accessible(page, `${who} ${url} ${theme}`, problems);
      }
      await page.setViewportSize({ width: 390, height: 800 });
      for (const lang of ['de', 'hi', 'en']) {
        await page.locator('header select').first().selectOption(lang);
        await fits(page, `${who} ${url} ${lang}`, problems);
      }
      await page.setViewportSize({ width: 1280, height: 800 });
      ok(`${who} ${url}`);
    }
  }));
}
