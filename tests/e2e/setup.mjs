// Starts the real server with an empty temporary database, plus the Vite dev server and Chrome.
// Nothing here touches backend/data.
import { spawn, spawnSync } from 'node:child_process';
import { createWriteStream, mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createServer as createSocket } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { createServer as createVite } from 'vite';

const root = fileURLToPath(new URL('../../', import.meta.url));
const failures = join(root, 'tests/e2e/failures');
export const PHOTO = join(root, 'assets/asset-04.jpg');
export const PHOTO_2 = join(root, 'assets/asset-05.jpg');
export const PW = 'Correct-Horse-7';

const freePort = () =>
  new Promise((resolve, reject) => {
    const socket = createSocket().once('error', reject);
    socket.listen(0, '127.0.0.1', () => {
      const { port } = socket.address();
      socket.close(() => resolve(port));
    });
  });

export async function start() {
  const folder = mkdtempSync(join(tmpdir(), 'scrapintel-e2e-'));
  const [port, vitePort] = [await freePort(), await freePort()];
  const base = `http://127.0.0.1:${port}`;
  const devBase = `http://localhost:${vitePort}`;
  const stops = [];
  const stop = async () => {
    for (const step of stops.reverse()) await step();
    // Windows releases the files of an ended process a moment later.
    for (let tries = 1; ; tries++) {
      try {
        return rmSync(folder, { recursive: true, force: true });
      } catch (error) {
        if (tries === 25) throw error;
        await new Promise(resolve => setTimeout(resolve, 200));
      }
    }
  };
  try {
    const env = {
      ...process.env,
      SCRAPINTEL_ENV: 'development',
      SCRAPINTEL_DATABASE_PATH: join(folder, 'e2e.db'),
      SCRAPINTEL_PORT: String(port),
      SCRAPINTEL_PUBLIC_URL: base,
      SCRAPINTEL_DEV_ORIGINS: JSON.stringify([devBase]),
      // Every person in these tests has the same address. backend/tests covers the limits.
      SCRAPINTEL_RATE_LIMITS: 'false'
    };
    const seeded = spawnSync(process.execPath, ['scripts/backend.mjs', 'seed-demo'], { cwd: root, env, encoding: 'utf8' });
    const demoPw = seeded.stdout.match(/^Password for all of them: (\S+)/m)?.[1];
    if (!demoPw) throw new Error(`No demo accounts: ${seeded.stdout}${seeded.stderr}`);

    const python = join(root, 'backend/.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
    const server = spawn(python, ['-m', 'app.cli', 'serve'], { cwd: join(root, 'backend'), env });
    const log = createWriteStream(join(folder, 'server.log'));
    server.stdout.pipe(log, { end: false });
    server.stderr.pipe(log, { end: false });
    const ended = new Promise(resolve => server.once('exit', resolve));
    stops.push(async () => {
      server.kill();
      await ended;
      await new Promise(resolve => log.end(resolve));
    });

    const target = { target: base };
    const vite = await createVite({
      configFile: join(root, 'web-react/vite.config.js'),
      cacheDir: join(folder, 'vite'),
      logLevel: 'error',
      server: { port: vitePort, strictPort: true, proxy: { '/api': target, '/assets': target } }
    });
    stops.push(() => vite.close());
    await vite.listen();

    const deadline = Date.now() + 20_000;
    while (!(await fetch(`${base}/api/health`).then(r => r.ok, () => false))) {
      if (Date.now() > deadline || server.exitCode !== null) throw new Error(`The server did not start:\n${readFileSync(join(folder, 'server.log'), 'utf8')}`);
      await new Promise(resolve => setTimeout(resolve, 150));
    }

    const browser = await chromium.launch(process.env.SCRAPINTEL_CHROME_PATH ? { executablePath: process.env.SCRAPINTEL_CHROME_PATH } : { channel: 'chrome' });
    stops.push(() => browser.close());
    return { browser, base, devBase, demoPw, stop, serverLog: () => readFileSync(join(folder, 'server.log'), 'utf8') };
  } catch (error) {
    await stop();
    throw error;
  }
}

// The browser reports every refused request as an error; the journeys provoke these on purpose.
const EXPECTED = /status of (400|401|402|403|409|422)/;

/** The same problem on many pages is listed once, with the first place it was seen. */
function grouped(problems) {
  const places = new Map();
  for (const problem of problems) {
    const [where, ...what] = problem.split(': ');
    places.set(what.join(': '), [...(places.get(what.join(': ')) ?? []), where]);
  }
  return [...places].map(([what, where]) => `${what} [${where[0]}${where.length > 1 ? ` and ${where.length - 1} more` : ''}]`).join('\n');
}

/** Runs one journey with its own browser windows. Page errors and `problems` make it fail. */
export async function run(portal, name, journey) {
  const problems = [];
  const pages = [];
  const contexts = [];
  let last = 'start';
  const fresh = async (who, options = {}) => {
    const context = await portal.browser.newContext({ baseURL: portal.base, acceptDownloads: true, reducedMotion: 'reduce', ...options });
    contexts.push(context);
    const page = await context.newPage();
    pages.push([who, page]);
    page.setDefaultTimeout(8000);
    page.on('dialog', dialog => dialog.accept());
    page.on('pageerror', e => problems.push(`${who}: ${e.message}`));
    page.on('console', m => {
      if (m.type() === 'error' && !EXPECTED.test(m.text())) problems.push(`${who}: ${m.text()} ${m.location().url}`);
    });
    return page;
  };
  const login = async (page, email, password) => {
    await page.goto('/login');
    await page.getByLabel('Business email').fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    await page.locator('form').getByRole('button', { name: 'Login' }).click();
  };
  const mail = async (page, text) => {
    await page.goto('/outbox');
    await page.locator('.mail', { hasText: text }).first().locator('a').first().click();
  };
  try {
    await journey({ ...portal, fresh, login, mail, problems, ok: step => { last = step; } });
    if (problems.length) throw new Error(grouped(problems));
  } catch (error) {
    mkdirSync(failures, { recursive: true });
    for (const [who, page] of pages) await page.screenshot({ path: join(failures, `${name}-${who}.png`), fullPage: true }).catch(() => {});
    error.message = `After "${last}": ${error.message}\nScreenshots: tests/e2e/failures/${name}-*.png`;
    throw error;
  } finally {
    for (const context of contexts) await context.close();
  }
}
