# Local API v14
Base http://127.0.0.1:4183. Transport is loopback-only HTTP. JSON body and response. Host and Origin checks, body size limit 1 MB, fixture rate limit, prepared SQL, hashed bearer sessions expiring after 1 h; no external calls. Production startup blocked.
- GET /api/health: version, fixture mode.
- POST /api/session {account}: explicit fictional ID (from seed or approved fictional application) returns {token,state}; not authentication of real identity.
- GET /api/state: Bearer token required, returns actor-specific projection.
- POST /api/action {action,payload}: Bearer token required. Server resolves user ID from session and enforces role, target ownership, transitions and constraints; returns {result,state}. One domain command per transaction.
- POST /api/logout: revokes current token.
- POST /api/reset {confirm:"RESET SCRAPINTEL FIXTURE"}: authenticated fixture-only, destructive to all fictional product data and fixture sessions; UI confirms. No production endpoint.
- Errors {error:key}, 400 invalid input, 401 missing/expired session, 403 forbidden, 404 target, 409 state/duplicate, 413 body size, 415 JSON, 429 rate.
## Command contracts
profile {name,city,email,phone,available?,metals?}; email .invalid only.
apply {role,name,city,email,phone,registration,details}; reviewApplication (admin) {id,status:approved|rejected}
createLot / editLot (seller) {id?,version?,metal,hs,grade,qty,price,city,spec,photo,status}; price integer EUR cents/t (rounded in domain), qty tonnes, exact metal/HS enum. edit requires current version. undoLot/redoLot/withdrawLot {id}; draft-only history; no undo payments/reports.
saveLot / requestContact (buyer) {id:lot}; respondContact (seller) {id:contact,status:accepted|declined}. Contact fields revealed only to buyer and seller after acceptance.
createBooking (buyer) {lot,site,date,scope}; payInspection {id,outcome:success|failure} server charges fictional fixed 50000 cents; duplicate successful payment returns existing record. cancelBooking {id} buyer/admin permitted before accepted; refund fixture status. assign (admin) {id,inspector}; qualification, availability, same-day conflict and eligible state. respondJob (assigned inspector) {id,status:accepted|declined}.
saveReport / submitReport (assigned inspector after acceptance) {id:booking,observed,qty,contamination,method,findings,photo,verdict:conforms|variance|inconclusive}; draft private from buyer, submitted immutable. Evidence JPEG/PNG/WebP data URI or bundled photo, limited length; real storage, content scan and signature validation pending.
subscribe {outcome}, cancelSubscription {} (buyer); server entitlement and fixture €50/30 days. readNotice {id}; privacyRequest {type:export|delete}. Privacy requests recorded for operator handling, no automated deletion.
## External interface
Exact V4 provider contract in src/providers.mjs. No bindings activated. Production must implement managed auth, private storage, hosted checkout/verified webhook SDK, provider idempotency/reconciliation, email/market feeds subject to license/approval, migrations and independent security review. No raw card data.
