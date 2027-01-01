# Marketplace-first MVP upgrade, phase 1
Scope: Germany → India, Copper, Aluminium, Zinc. No ferrous product. No scrap settlement, transport or customs services. No paid service or real payment activated.

## Implemented code (review and CI required)
- Public marketplace home, separate discoverable lot and buyer requirement routes, filtering/pagination, honest empty/error states. A public lot projection exposes only explicitly seller-confirmed current versions (30 days, fresh confirmation needed after an edit), no account email/phone, exact yard address, company registration or material specification text. Lot photo is served only while public publication is valid. Existing private lots remain private. Public routes return no sample records in demo environment or from seeded demo accounts.
- Buyer requirements create/edit/pause/close and optional anonymous public publication. Approved buyers own their own records; approved sellers can browse open requirements. Version conflict protection and material/grade/quantity suggestions; no invented seller match or deal.
- Retained all existing seller contact handshake, paid-inspection **simulation**, admin/inspector booking, report PDF, existing market-price subscription simulation, language/currency/theme, user profile, exports, and website content. No real email, payment, data feed or production registration. Separate four-role **browser-only sample walkthrough** from login; reset/exit discard sample progress. This walkthrough is not the full existing signed-in demo backend.
- Three metals only for new public discovery and requirements. Existing catalogue administration and historic records are retained; do not activate other metals in customer operations.
- Additive Alembic migration 0007, no destructive changes. Managed PostgreSQL requires an operator-applied migration and separately approved new runtime-table access before shared hosted opt-in. Do not deploy the revision to a managed sandbox without this. No live database migration applied in this phase.

## Acceptance and rollout
Backend tests cover public opt-in/revoke/expiry, no private fields, matching, seller/buyer isolation, version conflicts. Browser journey verifies public empty state and isolated demo. CI evidence is the PR check run, not this document. Production startup remains blocked. Existing free demo hosted app can continue its SQLite fixture; GitHub review required before merging.

## Remaining founder specification
- Real identity/MFA, trusted inspector onboarding and multi-user memberships, legal-reviewed data retention, storage, backup/restore and security review.
- Complete listing metadata (yard permissions, packaging/minimum order, quote basis, grade spec, availability lifecycle, sold/reserved), company verification documents, seller requirement offers, durable messaging/attachments/quote acceptance/version snapshots.
- Outside-supplier inspection booking, owner quote and cost lines, visit scheduling/time zones, yard access/reschedule/cancellation/dispute and structured check-by-check evidence, report review/release, PDF access.
- Actual hosted sandbox DB credentials and role test, licensed commodity-price feed and approved official trade importer (UN Comtrade, Germany reporter/exports/India partner/7404, 7602, 7902), caching, logs, CSV import, ticker/chart. Public Trade page states unavailable; no synthetic volume.
- Hosted test-mode checkout, signature verification/idempotency/reconciliation, invoices/refunds/tax, transactional email and approved external connectors. No live service or media without founder approval.
- V4 G0–G10: G1/G8 code changes and regression/sandbox tests pending CI; G2/G3/G4/G5/G6/G7/G9/G10 not signed off. No claims of release or connector production verification. Full 15-module registry and release acceptance must be updated before release.
