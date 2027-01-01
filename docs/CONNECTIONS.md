# ScrapIntel connection / ownership register
Owner: vksquare1; maintainers: founder-approved GitHub collaborators. All code belongs in the shared project repository, never in private developer-only repositories. Deployment and secrets must be controlled by the product owner, with scoped access for collaborators. No credentials in Git, chat, source or frontend.
 
| Component | Existing architecture | Current work / acceptance | Next |
|---|---|---|---|
| Source + tests | GitHub main | previous Supabase integration merged, CI passed | review shared-hosting PR; green CI before merge |
| UI / website | React + existing Vercel deployment config | unchanged | verify actual deployed commit under authorized Vercel project |
| Server | FastAPI / existing Render service config | opt-in hosted sandbox code, demo auth and simulated payment guard retained | Render owner grants founder access; set secure environment and deploy |
| Data | dedicated Supabase Frankfurt | private PostgreSQL schema; Alembic migration 0006 adds persistent photo bytes | runtime access approval, credential configuration and live health test |
| Photos | local files (SQLite); database bytes (Supabase) | capped private sandbox storage with server access controls | later approve private object storage and retention |
| Email | local outbox | delivery deliberately not live | choose approved transactional email provider and test domain, templates, bounce handling |
| Payments and subscription | simulated in server/domain | no real charges | approve test-mode provider, webhook/idempotency and tax/refund review; no live billing |
| Market intelligence | fictional example prices + manual admin entries | no live market feed | choose licensed commodity and trade data providers, verify pricing and rights |
| Auth | Python login + approved demo roles | shared demo requires distinct strong trader/admin credentials, registration closed | real onboarding/security, tenant boundary review and recovery before production |
| Backups | SQLite local backup tool | cloud backup/restore still pending | verify free-tier backup options and restore rehearsal before production |
| Legal and production | draft / release guards | production start remains blocked | G0–G10 evidence and sign-off; no customer data before approval |

Hosted demo must use fictional data only. Do not copy real data or credentials to testers. Collaborators can see the code, documentation, tests, and approved demo link. Access to Supabase / Render / Vercel is separate from GitHub access and must be granted by each account owner as needed.
