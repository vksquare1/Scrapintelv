// Runs the Python backend from npm on any OS, creating its virtual environment on first use.
// Usage: node scripts/backend.mjs serve | migrate | seed-demo | create-admin --email you@company.com | test
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';

const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const windows = process.platform === 'win32';
const python = join(backend, '.venv', windows ? 'Scripts/python.exe' : 'bin/python');
const [command = 'serve', ...rest] = process.argv.slice(2);

function run(program, args) {
  const result = spawnSync(program, args, { cwd: backend, stdio: 'inherit' });
  if (result.error) {
    console.error(`Could not start ${program}. Install Python 3.14 or newer.`);
    process.exit(1);
  }
  if (result.status) process.exit(result.status);
}

const requirements = join(backend, command === 'test' ? 'requirements-dev.txt' : 'requirements.txt');
const installed = join(backend, '.venv', command === 'test' ? 'installed-dev.txt' : 'installed.txt');
if (!existsSync(python)) run(windows ? 'py' : 'python3', windows ? ['-3.14', '-m', 'venv', '.venv'] : ['-m', 'venv', '.venv']);
if (!existsSync(installed) || readFileSync(installed, 'utf8') !== readFileSync(requirements, 'utf8')) {
  run(python, ['-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', requirements]);
  copyFileSync(requirements, installed);
}
run(python, command === 'test' ? ['-m', 'pytest', '-q', ...rest] : ['-m', 'app.cli', command, ...rest]);
