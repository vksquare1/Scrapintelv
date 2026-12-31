# ScrapIntel V15 — local functional MVP candidate
Germany → India | Copper, aluminium, zinc | fictional fixture, not a production system.

## Try it
**Non-technical:** open `dist/scrapintel_v15.html` in a full desktop/mobile browser. It contains the same domain rules, website, application, existing V13 photos and video recordings. Browser storage only. WhatsApp previews may suppress scripts; save and open in a real browser. No real data.

**Engineering:** Node.js 24+; no runtime npm packages or external calls. From this folder:
```sh
npm ci
npm test
npm run check
npm run build
npm start
```
Open http://127.0.0.1:4183/ (loopback only). The local version uses HTTP API and a persistent SQLite fixture database. Never expose to the internet; production/sandbox startup refused. Existing videos are old recordings and may show another UI. No new media.

Switch between fixture accounts in the left sidebar of Explore Demo. Two buyers, two sellers, two inspectors and admin are available. An application reviewed by the demo admin creates another fictional account. No real account creation or identity verification. Use email addresses ending in .invalid. The actual sale/dispatch/customs/payment for the scrap remain outside ScrapIntel.

1. Seller publishes a lot with actual declared specification, HS, asking price and stock; edit/version or withdraw.
2. Buyer searches, shortlists and requests contact.
3. Switch to seller; accept; switch to buyer to reveal consented contact details and book agreed inspection.
4. Simulate failed or successful €500 service payment; admin assigns qualified available inspector; inspector accepts/declines, drafts and submits report.
5. Buyer sees report, photos, notification and print/save PDF. Submitted report cannot be rewritten.
6. Simulate €50/month intelligence subscription; fictional market data only. Cancel and access is removed.
7. Settings are shared; reset revokes fixture sessions and replaces only this fixture DB/browser state.

## Architecture
`src/domain.mjs`: common pure domain transitions, actor-specific read model and validation; shared by browser offline and local API. `src/server.mjs`: loopback Node HTTP, SQLite store, session hash, scoped actions, transactions. `src/providers.mjs`: exact copy of inspected Core V4 provider contract; intentionally inactive. `web/`: modular native JS, localized UI and exports. `scripts-build.mjs`: generates single-file offline version from same source and assets. `reference/core-v4-registry.json`: applicable generic module registry. Internal standards and the archived V13 baseline are available separately from the founder. No React migration: retaining zero-dependency vanilla JS for a small, testable local build avoids introducing an unverified toolchain; future React/V4.2 migration can consume same API/domain. No claim that V4.2 was reused.

V15 restores the approved V13 visual structure on the V14 shared domain; no legacy iframe or legacy data handlers were restored. The original V13 remains unchanged in the founder’s separate archive. Prior content has been condensed and the historical numbers marked as carried-over; not a refreshed trade study. Existing video files are retained unchanged. V13/V15 desktop browser comparison and four-role inspection happy path were exercised in a local static preview; mobile/tablet, browser file upload, Excel/PDF UI, full accessibility and video playback QA remain pending. See docs/V15-DESIGN-RELEASE.md.

## Storage
Default `data/scrapintel.fixture.sqlite` (ignored). Set `DB_PATH` to a separate path ending .fixture.sqlite; `PORT` optionally changes loopback port. SQLite version 1 stores records in an indexed collection table with JSON validity check plus hashed fixture sessions. Each mutation is a SQLite transaction. Logical product collections are documented in docs/DATA.md. This small snapshot repository is not a production normalized PostgreSQL schema, nor load-tested. For manual backup, stop process, copy database file plus any WAL/SHM companions if present; restart disposable copies only. Never copy demo records into a production database. No managed auth, database, storage, email, billing, AI, market feed or production backend deployment configured. The hosted demo uses browser storage only.

## Evidence
See `docs/ACCEPTANCE.md`, `docs/API.md`, `docs/PRD.md`, `docs/MODULES.csv`, `docs/DATA.md` and `docs/V13-audit.md`. CI recipe tests/build/check only; remote CI not verified until actually pushed. Production sign-off is not granted.

## Handover scope
This public repository contains the complete buildable V15 application, tests, reusable provider contracts, existing media and developer handover documents. The historical V13 snapshot and internal Venture Studio reference documents are intentionally kept in the founder’s separate handover archive. No credentials, real data or external services are included.
