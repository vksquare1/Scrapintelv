# V14 acceptance — development fixture only
31 Dec 2026; Node 24.24.0, Linux. 14/14 node tests passed: registration approval/new fictional account, seller validation/ownership/versioning and draft undo/redo, contact consent and duplicate prevention, payment authority/retry/idempotency and snapshot, assigned inspector workflow/private draft/immutable report, decline/reassignment/refund, subscription entitlement/cancel, notice and profile boundaries/privacy request, dictionary parity and currency, CSV and XLSX, HTTP sessions/ACL/reset/origin/static routes, SQLite persistence and transactional rollback, live-mode startup refused, generated offline HTML/site/platform rendering in stub DOM. Source syntax and single-file build passed. Generic core provider contract reused exactly, reference tests of V4 in audit. No browser binary in current executor; DOM-stub render is not browser UI E2E, not actual file upload/video/mobile/print QA. Export XLSX zip signature tested, not Excel UI. PDF uses browser print/save PDF, not programmatically generated PDF. Real language content coverage of application labels tested; user-entered names/grade/spec and historical recordings intentionally unchanged; audit action identifiers are technical keys. No source parity with existing inaccessible GitHub, no remote CI or deployment. Local store and fixture role switch are not real authentication. No production claims.
| Gate | V14 status | Open |
|---|---|---|
| G0 | scoped hypothesis | buyer evidence/pilots and inspector economics; classification review |
| G1 | local source/build/test | GitHub remote, ownership/license review, V4.2 comparison |
| G2 | local fixture session tested | managed auth, real email/recovery/MFA/membership lifecycle |
| G3 | local server object guards tested | threat review, production least privilege, ASVS, security audit |
| G4 | SQLite persistence/transactions/reset tested | normalized managed DB, migration/load/backup/restore, private storage and data rights |
| G5 | service checkout and subscription simulated | approved checkout sandbox, signed live webhooks, invoices/tax/refund/reconciliation |
| G6 | disclaimers/requests | approved operator notice/privacy/terms/cookies, processor/retention and trade legal review |
| G7 | providers disabled | approved per-provider market/identity/payment/email/etc., licensed sources; AI deferred |
| G8 | local domain + stub rendering | real browser E2E, accessibility, upload, mobile, print, full regression/original UX review |
| G9 | CI recipe local | remote CI, deployment/monitor/restore/rollback and incident response |
| G10 | NO GO | independent review + launch signoff |
## Threat/risk register
Fixture login selects known accounts intentionally; never expose or reuse in production. Offline store untrusted and inspectable; no PII. Server host/origin restrictions, hashed sessions, owner checks, no external calls, controlled routes, escaping at UI boundary, DB transaction, input constraints. The repository is small snapshot storage, not hardened multi-tenant production. Body upload validates type/size shape only, must add file signatures/scanning/private object storage before launch. No secure cookie/TLS in loopback fixture; production requires managed auth, secure storage, transport, CSRF/abuse controls and independent review. Admin workflow audited but no formal user verification. No guarantee about trade legality or shipment quality. All provider activation separately approved. Restore only disposable fixture data. No production deployment until qualified gate signoff.

## V15 update
See [V15 design release and QA evidence](V15-DESIGN-RELEASE.md). V14 business/domain/API tests retained; desktop browser happy-path inspection workflow across four roles and shared settings/reset now tested. Full G8 browser matrix, owner visual acceptance and production release gates remain open.
