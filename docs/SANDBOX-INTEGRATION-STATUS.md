# ScrapIntel integration checkpoint — 2027-01-02

Scope: dedicated fictional database, sandbox/test payments, invitation-only email.
No live customer onboarding, commodity payment, dispatch, or paid service activation.

## Verified
- GitHub base: ea99ca3f5a8ec804babfb4f7d695bd52f4b24719.
- Supabase project scrapintel-sandbox (Frankfurt): additive migration 0006 to 0009 applied. 30 tables, all RLS enabled, runtime SELECT on all 30, CRUD on business tables. No real accounts; runtime login deliberately disabled. No public grants added.
- Resend synthetic provider test: onboarding@resend.dev to its documented delivered test recipient; provider confirmed delivered, event 01a2d3ca-1d40-7f02-8490-bbeaca803f6e. This was a connector test, NOT application email delivery.
- Application: Resend HTTPS adapter reuses the durable existing outbox, invited recipients, idempotency key, timeout and retry rules. No provider credentials committed. No real sending in demo/development/test. UI recognises queued Resend messages. Existing SMTP path remains.

## Remaining release gates

1. Confirm Render workspace, service ownership, exact GitHub branch and Frankfurt free-plan availability. Do not repoint live frontend before health, origin, authentication and four-role tests pass.
2. Securely provision the restricted PostgreSQL runtime secret in the sandbox host only; do not use database admin or commit DSN/password. Test runtime CRUD and RLS using fictional rows, seed the fixtures, then verify restart persistence. The public Vercel demo and invited email pilot must have isolated origins and stores. Free Render has ephemeral disk; the pilot intentionally requires a durable isolated store. Do not weaken this guard to activate the pilot.
3. Resend: verify owned sending domain (SPF/DKIM/DMARC); provision sending-only key in host secret store; pilot only: SCRAPINTEL_MAIL_MODE=resend, SCRAPINTEL_RESEND_FROM, SCRAPINTEL_RESEND_API_KEY and the existing pilot approval, allowlist, separate origin and durable store. Neither public registration nor production enabled. Registration, verification, login, reset and approval need a real invited-inbox test. Delivery acknowledgement is not proof of inbox receipt; provider event/bounce lifecycle remains pending.
4. Stripe Nexora sandbox only: hosted Checkout for inspection (EUR 500) and market intelligence (EUR 50/month). Existing simulator stays separate. Implement persisted Checkout attempt mapping to buyer, booking/plan, server-side prices, signed webhook verification, duplicate/out-of-order event handling, refunds, recurrent invoice and entitlement reconciliation, customer portal; test success, decline, cancel, expiry, refund and webhook replay. No Connect, money movement for scrap or live keys. Sandbox credentials and webhook secret must be injected securely.
5. PostHog: dedicated project, EU data residency check, consent-gated anonymous test event whitelist, no session replay, no emails or customer IDs. Capture and verify an event from the actual application, not a connector-only call.
6. Sentry: existing scrapintel-web and scrapintel-api projects; add redacted SDK configuration and verify errors from deployed frontend and API. Disable user data, replay and request body capture by default.
7. Run exact GitHub CI, browser four-role workflow, hosted persistence, email, payment, analytics and error monitoring tests. Record results with evidence; do not release public customer onboarding until all applicable gates pass.

Existing demo remains a fixture demonstration, not production-ready or a functioning payments service.

## Provider verification follow-up (same date)
- GitHub PR #7 merged; all four CI jobs (backend, frontend, browser, dependencies) passed. Local QA: 201 backend and 8 frontend tests passed; the local Python 3.12 copy needed compatibility shims, CI uses exact Python 3.14.
- Render dedicated free service `scrapintel-sandbox-api` created in Frankfurt. First deploy live at commit 0db23b5856389e198772a788c9816f105fcb1a0f. Browser GET returned `status: ok, environment: demo, database: sqlite, shared_sandbox: false, registration_open: false, mail_mode: outbox`. This was intentionally isolated from the existing public Vercel deployment.
- Stripe Nexora sandbox: a standalone hosted Checkout for the fictional EUR 500 inspection fee was opened, paid with Stripe's synthetic test card and re-read through the Stripe API: livemode false, complete, paid, EUR 500. No real money moved. This does not update a ScrapIntel booking; webhook integration remains a release gate. Subscription test is pending.
- PostHog Nexora free plan permits one project. Operator approved reserving the existing Default project (ID 430062) for ScrapIntel sandbox; no other product data should be sent there. SDK telemetry and secure token setup still pending.
- An additional local, not-yet-merged patch would permit the direct Render sandbox hostname only for the authenticated dedicated fixture database, while forbidding that hostname for the invited pilot. Publishing the patch did not complete; the GitHub main branch still has its original origin restrictions.
- Restricted runtime CRUD check could not run: Supabase management SQL identity cannot `SET ROLE scrapintel_runtime` (SQLSTATE 42501). The runtime remains NOLOGIN. Actual network authentication and CRUD still require securely provisioned role credentials; no privilege escalation attempted.
