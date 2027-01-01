# ScrapIntel
B2B portal for the Germany → India trade in metal scrap, starting with copper, aluminium and zinc. Buyers, sellers and inspectors register, an administrator approves them, and the scrap sale itself stays outside the platform.

**Status:** every module runs on the Python backend. This is local development software: emails are stored instead of sent, payments are simulated, and a production start is refused.

## Run it
Needs Python 3.14+ and Node.js 24+.
```sh
npm ci
npm start
```
Open http://127.0.0.1:4183/. On Windows you can double-click `START-WINDOWS.cmd` instead. The first start creates `backend/.venv` and the database.

Create accounts to sign in with:
```sh
npm run backend -- seed-demo                                # 7 demo accounts, example lots and made-up reference prices; prints the password once
npm run backend -- create-admin --email you@company.com     # your own administrator; asks for a password
```
Emails, including confirmation and password links, appear at http://127.0.0.1:4183/outbox.

For frontend work, run `npm start` and `npm run dev` side by side and use http://localhost:5173/react/.

## What works
| Module | State |
|---|---|
| Registration, email confirmation, sign-in, password reset and change | Done |
| Application review: approve, reject with a reason, correct and resubmit | Done |
| Profile, language, currency and theme | Done |
| Website in English, German and Hindi, with Login and Register buttons that lead to the separate portal | Done |
| Seller lots: drafts with undo, publish, withdraw, version history, photos | Done |
| Buyer search, shortlist and contact requests | Done |
| Inspection booking, assignment, reports with photos and PDF | Done |
| Catalogue & fees: administrators change metals, HS codes, fees and exchange rates | Done |
| Payments and refunds for inspections | Simulated, no money moves |
| Market data subscription | Simulated payment; administrators enter the prices |
| In-app notifications, CSV and Excel exports | Done |
| User administration, lot removal, activity log | Done |
| Copy of personal data, account deletion | Done; retention periods need a legal decision |
| Backup and restore | Done; started by hand |

## Public demo
`vercel.json` publishes the website on Vercel, and `render.yaml` runs the backend on Render's free plan with `SCRAPINTEL_ENV=demo`: made-up data only, registration and password changes closed, the outbox for administrators only. Everything entered is lost when the service sleeps. The two passwords are in Render under Environment. Vercel forwards `/api` to Render, set in `vercel.json`.

## Layout
- `backend/app/`: FastAPI application. `accounts.py` holds the account rules, `listings.py` the lot rules, `bookings.py` the inspection rules, `payments.py` the simulated payments, `catalogue.py` metals, fees and rates, `report_pdf.py` the PDF, `photos.py` the upload handling, `routers/` the endpoints, `models.py` the tables.
- `backend/migrations/`: database migrations, applied on every start.
- `web-react/`: React interface (`components/Shells.jsx` holds the layouts of the website, the login pages and the portal), built by Vite into `react-dist/` and served by the backend.
- `tests/`: checks on texts and constants. `tests/e2e/`: the portal in a real browser.
- `docs/ACCOUNTS.md`: account and security rules. `docs/MARKETPLACE.md`: lots, photos, search and contact rules. `docs/INSPECTIONS.md`: booking, payment and report rules. `docs/OPERATIONS.md`: subscription, notifications, administration, personal data and exports. `docs/SECURITY.md`: protections, the security review and what is open before a launch. The other files in `docs/`, and `reference/`, describe the earlier V14/V15 demo, whose Node code was removed.

## Tests
```sh
npm run test:backend   # rules, access and data, about 20 seconds
npm test               # build, texts in all languages
npm run test:e2e       # complete journeys, accessibility and phone layout in Google Chrome, about a minute
```
The browser tests start their own server with a temporary database and never touch `backend/data`. If one fails, screenshots are in `tests/e2e/failures/`. GitHub runs all three on every push, and checks the dependencies for known vulnerabilities every week.

## Data
The database is `backend/data/scrapintel.db` and photos are in `backend/data/uploads/`; both are ignored by git. Settings are listed in `backend/.env.example`.

```sh
npm run backend -- backup                       # one ZIP in backend/data/backups, also while the server runs
npm run backend -- backup --to E:/backups       # somewhere else
npm run backend -- restore E:/backups/scrapintel-20270104-180000-ab12.zip   # stop the server first
```
A restore checks the file first and moves the current data to `backend/data/replaced-...` instead of deleting it. `docs/OPERATIONS.md` has the details.


## Optional Supabase managed PostgreSQL sandbox
The current FastAPI backend can use the dedicated ScrapIntel Frankfurt Supabase sandbox instead of SQLite.
Follow [the database setup and acceptance note](docs/SUPABASE.md). Default SQLite and the public demo configuration remain unchanged. No real data, real payments, or production hosting authorized.
