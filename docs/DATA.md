# Logical data schema
All IDs stable UUID except explicit synthetic seed IDs. SQLite fixture repository schema: fixture_records(collection,id,position,data CHECK json_valid), primary key(collection,id), index(collection,position), fixture_sessions(hash PRIMARY KEY,uid,expires). Schema user_version 1. Application transactions replace ordered product collections atomically, read filters at domain layer. Local small-volume design only. Normalized production migrations, foreign keys at record level, locking/scale and backup automation remain open.
| Collection | Fields / ownership |
|---|---|
| users | id, org, role, name, city, country, email, phone, verified, available, metals; organisation IDs separate from mutable names |
| applications | id, user, role, name, contact, registration, details, status, account, at; applicant/admin |
| lots | id, seller, metal, hs, grade, qty, price cents EUR/t, city, spec, photo, status, version, updated; published public data, draft/withdrawn seller/admin |
| revisions | id, lot, snapshot/version, seller; internal history |
| draftHistory | id, lot, seller, undo/redo; seller only |
| contacts | id, lot, buyer, seller, status, at, responded; participants/admin; contact info only consented participants |
| bookings | id, lot, lotSnapshot, buyer, seller, inspector, site/date/scope, status, fee, at; participants, assigned inspector, admin |
| reports | id, booking, inspector, declared, observed, qty, contamination, method, findings, photo, verdict, status, submitted; draft inspector/admin, submitted participants according to booking access |
| payments | id, buyer, booking?, type, amount, currency, status, fixture, at; own buyer/admin |
| subscriptions | id,buyer,status,until; own buyer, entitlement server-side |
| saved | id,user,lot; only user |
| notices | id,user,key,ref,read,at; only user |
| audit | id,actor,action,ref,at; admin |
| privacy | id,user,type,status,at; own user/admin |
No real customer data. Seed reset restores all collections and revokes sessions. Browser offline uses independent product storage keys. Real storage/retention/export/deletion, actual memberships/invitations, normalised schema, object storage, audit retention and jurisdiction review pending.
