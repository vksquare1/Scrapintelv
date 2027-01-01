-- Generated from the current engineer-owned Alembic revisions 0001 through 0005 (PostgreSQL dialect).
-- Dedicated sandbox only; no customer or account records.
create schema scrapintel_app;
revoke all on schema scrapintel_app from public, anon, authenticated, service_role;
set local search_path = scrapintel_app, pg_catalog;
CREATE TABLE email_outbox (
    id VARCHAR(36) NOT NULL, 
    recipient VARCHAR(254) NOT NULL, 
    subject VARCHAR(200) NOT NULL, 
    body TEXT NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_email_outbox PRIMARY KEY (id)
);

CREATE INDEX ix_email_outbox_created_at ON email_outbox (created_at);

CREATE INDEX ix_email_outbox_recipient ON email_outbox (recipient);

CREATE TABLE login_throttles (
    key VARCHAR(64) NOT NULL, 
    failures INTEGER NOT NULL, 
    window_started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    locked_until TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_login_throttles PRIMARY KEY (key)
);

CREATE TABLE organisations (
    id VARCHAR(36) NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    city VARCHAR(100) NOT NULL, 
    country VARCHAR(60) NOT NULL, 
    registration VARCHAR(160) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_organisations PRIMARY KEY (id)
);

CREATE TABLE users (
    id VARCHAR(36) NOT NULL, 
    organisation_id VARCHAR(36) NOT NULL, 
    email VARCHAR(254) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    name VARCHAR(100) NOT NULL, 
    phone VARCHAR(40) NOT NULL, 
    email_verified_at TIMESTAMP WITHOUT TIME ZONE, 
    last_login_at TIMESTAMP WITHOUT TIME ZONE, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_users PRIMARY KEY (id), 
    CONSTRAINT ck_users_role CHECK (role IN ('buyer', 'seller', 'inspector', 'admin')), 
    CONSTRAINT ck_users_status CHECK (status IN ('active', 'suspended')), 
    CONSTRAINT fk_users_organisation_id FOREIGN KEY(organisation_id) REFERENCES organisations (id), 
    CONSTRAINT uq_users_email UNIQUE (email)
);

CREATE INDEX ix_users_organisation_id ON users (organisation_id);

CREATE TABLE applications (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    details TEXT NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    reason TEXT, 
    submitted_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    reviewed_at TIMESTAMP WITHOUT TIME ZONE, 
    reviewed_by VARCHAR(36), 
    CONSTRAINT pk_applications PRIMARY KEY (id), 
    CONSTRAINT ck_applications_status CHECK (status IN ('pending', 'approved', 'rejected')), 
    CONSTRAINT fk_applications_reviewed_by FOREIGN KEY(reviewed_by) REFERENCES users (id), 
    CONSTRAINT fk_applications_user_id FOREIGN KEY(user_id) REFERENCES users (id), 
    CONSTRAINT uq_applications_user_id UNIQUE (user_id)
);

CREATE INDEX ix_applications_status_submitted ON applications (status, submitted_at);

CREATE TABLE audit_log (
    id SERIAL NOT NULL, 
    actor_id VARCHAR(36), 
    action VARCHAR(60) NOT NULL, 
    target_id VARCHAR(36), 
    data JSON, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_audit_log PRIMARY KEY (id), 
    CONSTRAINT fk_audit_log_actor_id FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_audit_log_actor_id ON audit_log (actor_id);

CREATE INDEX ix_audit_log_created_at ON audit_log (created_at);

CREATE TABLE email_tokens (
    token_hash VARCHAR(64) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    purpose VARCHAR(20) NOT NULL, 
    expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_email_tokens PRIMARY KEY (token_hash), 
    CONSTRAINT ck_email_tokens_purpose CHECK (purpose IN ('verify', 'reset')), 
    CONSTRAINT fk_email_tokens_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_email_tokens_user_id ON email_tokens (user_id);

CREATE TABLE sessions (
    token_hash VARCHAR(64) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    last_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_sessions PRIMARY KEY (token_hash), 
    CONSTRAINT fk_sessions_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_sessions_expires_at ON sessions (expires_at);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE TABLE photos (
    id VARCHAR(36) NOT NULL, 
    owner_id VARCHAR(36) NOT NULL, 
    attached BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_photos PRIMARY KEY (id), 
    CONSTRAINT fk_photos_owner_id FOREIGN KEY(owner_id) REFERENCES users (id)
);

CREATE INDEX ix_photos_owner_id ON photos (owner_id);

CREATE TABLE lots (
    id VARCHAR(36) NOT NULL, 
    seller_id VARCHAR(36) NOT NULL, 
    metal VARCHAR(20) NOT NULL, 
    grade VARCHAR(100) NOT NULL, 
    quantity_kg INTEGER NOT NULL, 
    price_cents INTEGER NOT NULL, 
    city VARCHAR(100) NOT NULL, 
    spec TEXT NOT NULL, 
    photo_id VARCHAR(36), 
    status VARCHAR(20) NOT NULL, 
    version INTEGER NOT NULL, 
    search_text TEXT NOT NULL, 
    draft_first INTEGER NOT NULL, 
    draft_step INTEGER NOT NULL, 
    draft_last INTEGER NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    published_at TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_lots PRIMARY KEY (id), 
    CONSTRAINT ck_lots_metal CHECK (metal IN ('Copper', 'Aluminium', 'Zinc')), 
    CONSTRAINT ck_lots_status CHECK (status IN ('draft', 'published', 'withdrawn')), 
    CONSTRAINT ck_lots_amounts CHECK (quantity_kg > 0 AND price_cents > 0), 
    CONSTRAINT fk_lots_photo_id FOREIGN KEY(photo_id) REFERENCES photos (id), 
    CONSTRAINT fk_lots_seller_id FOREIGN KEY(seller_id) REFERENCES users (id)
);

CREATE INDEX ix_lots_photo_id ON lots (photo_id);

CREATE INDEX ix_lots_seller_updated ON lots (seller_id, updated_at);

CREATE INDEX ix_lots_status_published ON lots (status, published_at);

CREATE TABLE contact_requests (
    id VARCHAR(36) NOT NULL, 
    lot_id VARCHAR(36) NOT NULL, 
    buyer_id VARCHAR(36) NOT NULL, 
    seller_id VARCHAR(36) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    responded_at TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_contact_requests PRIMARY KEY (id), 
    CONSTRAINT ck_contact_requests_status CHECK (status IN ('requested', 'accepted', 'declined')), 
    CONSTRAINT fk_contact_requests_buyer_id FOREIGN KEY(buyer_id) REFERENCES users (id), 
    CONSTRAINT fk_contact_requests_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id), 
    CONSTRAINT fk_contact_requests_seller_id FOREIGN KEY(seller_id) REFERENCES users (id)
);

CREATE INDEX ix_contact_requests_buyer ON contact_requests (buyer_id, created_at);

CREATE INDEX ix_contact_requests_seller ON contact_requests (seller_id, created_at);

CREATE UNIQUE INDEX uq_contact_requests_open ON contact_requests (lot_id, buyer_id) WHERE status IN ('requested', 'accepted');

CREATE TABLE lot_draft_steps (
    lot_id VARCHAR(36) NOT NULL, 
    step INTEGER NOT NULL, 
    data JSON NOT NULL, 
    CONSTRAINT pk_lot_draft_steps PRIMARY KEY (lot_id, step), 
    CONSTRAINT fk_lot_draft_steps_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id)
);

CREATE TABLE lot_revisions (
    lot_id VARCHAR(36) NOT NULL, 
    version INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    data JSON NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_lot_revisions PRIMARY KEY (lot_id, version), 
    CONSTRAINT fk_lot_revisions_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id)
);

CREATE TABLE saved_lots (
    user_id VARCHAR(36) NOT NULL, 
    lot_id VARCHAR(36) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_saved_lots PRIMARY KEY (user_id, lot_id), 
    CONSTRAINT fk_saved_lots_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id), 
    CONSTRAINT fk_saved_lots_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE inspector_profiles (
    user_id VARCHAR(36) NOT NULL, 
    available BOOLEAN NOT NULL, 
    metals JSON NOT NULL, 
    CONSTRAINT pk_inspector_profiles PRIMARY KEY (user_id), 
    CONSTRAINT fk_inspector_profiles_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE bookings (
    id VARCHAR(36) NOT NULL, 
    lot_id VARCHAR(36) NOT NULL, 
    buyer_id VARCHAR(36) NOT NULL, 
    seller_id VARCHAR(36) NOT NULL, 
    inspector_id VARCHAR(36), 
    lot JSON NOT NULL, 
    photo_id VARCHAR(36), 
    site VARCHAR(200) NOT NULL, 
    visit_date DATE NOT NULL, 
    scope TEXT NOT NULL, 
    fee_cents INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    decline_reason TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_bookings PRIMARY KEY (id), 
    CONSTRAINT ck_bookings_status CHECK (status IN ('paymentPending', 'paymentFailed', 'paid', 'assigned', 'accepted', 'declined', 'submitted', 'cancelled')), 
    CONSTRAINT fk_bookings_buyer_id FOREIGN KEY(buyer_id) REFERENCES users (id), 
    CONSTRAINT fk_bookings_inspector_id FOREIGN KEY(inspector_id) REFERENCES users (id), 
    CONSTRAINT fk_bookings_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id), 
    CONSTRAINT fk_bookings_photo_id FOREIGN KEY(photo_id) REFERENCES photos (id), 
    CONSTRAINT fk_bookings_seller_id FOREIGN KEY(seller_id) REFERENCES users (id)
);

CREATE INDEX ix_bookings_buyer_id ON bookings (buyer_id);

CREATE INDEX ix_bookings_inspector_id ON bookings (inspector_id);

CREATE INDEX ix_bookings_lot_id ON bookings (lot_id);

CREATE INDEX ix_bookings_photo_id ON bookings (photo_id);

CREATE INDEX ix_bookings_seller_id ON bookings (seller_id);

CREATE INDEX ix_bookings_status ON bookings (status, visit_date);

CREATE UNIQUE INDEX uq_bookings_inspector_day ON bookings (inspector_id, visit_date) WHERE status IN ('assigned', 'accepted');

CREATE TABLE payments (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    booking_id VARCHAR(36), 
    kind VARCHAR(20) NOT NULL, 
    amount_cents INTEGER NOT NULL, 
    currency VARCHAR(3) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    provider VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    refunded_at TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_payments PRIMARY KEY (id), 
    CONSTRAINT ck_payments_kind CHECK (kind IN ('inspection')), 
    CONSTRAINT ck_payments_status CHECK (status IN ('paid', 'failed', 'refunded')), 
    CONSTRAINT fk_payments_booking_id FOREIGN KEY(booking_id) REFERENCES bookings (id), 
    CONSTRAINT fk_payments_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_payments_user ON payments (user_id, created_at);

CREATE UNIQUE INDEX uq_payments_booking_paid ON payments (booking_id) WHERE status IN ('paid', 'refunded');

CREATE TABLE reports (
    id VARCHAR(36) NOT NULL, 
    booking_id VARCHAR(36) NOT NULL, 
    observed TEXT NOT NULL, 
    quantity_kg INTEGER, 
    contamination TEXT NOT NULL, 
    method TEXT NOT NULL, 
    findings TEXT NOT NULL, 
    verdict VARCHAR(20), 
    status VARCHAR(20) NOT NULL, 
    version INTEGER NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    submitted_at TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_reports PRIMARY KEY (id), 
    CONSTRAINT ck_reports_status CHECK (status IN ('draft', 'submitted')), 
    CONSTRAINT ck_reports_verdict CHECK (verdict IN ('conforms', 'variance', 'inconclusive')), 
    CONSTRAINT fk_reports_booking_id FOREIGN KEY(booking_id) REFERENCES bookings (id), 
    CONSTRAINT uq_reports_booking_id UNIQUE (booking_id)
);

CREATE TABLE report_photos (
    report_id VARCHAR(36) NOT NULL, 
    position INTEGER NOT NULL, 
    photo_id VARCHAR(36) NOT NULL, 
    CONSTRAINT pk_report_photos PRIMARY KEY (report_id, position), 
    CONSTRAINT fk_report_photos_photo_id FOREIGN KEY(photo_id) REFERENCES photos (id), 
    CONSTRAINT fk_report_photos_report_id FOREIGN KEY(report_id) REFERENCES reports (id)
);

CREATE INDEX ix_report_photos_photo_id ON report_photos (photo_id);

ALTER TABLE payments DROP CONSTRAINT ck_payments_kind;

ALTER TABLE payments ADD CONSTRAINT ck_payments_kind CHECK (kind IN ('inspection', 'subscription'));

CREATE TABLE market_prices (
    id VARCHAR(36) NOT NULL, 
    metal VARCHAR(20) NOT NULL, 
    price_cents INTEGER NOT NULL, 
    observed_on DATE NOT NULL, 
    source VARCHAR(200) NOT NULL, 
    created_by VARCHAR(36) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_market_prices PRIMARY KEY (id), 
    CONSTRAINT ck_market_prices_metal CHECK (metal IN ('Copper', 'Aluminium', 'Zinc')), 
    CONSTRAINT ck_market_prices_amount CHECK (price_cents > 0), 
    CONSTRAINT fk_market_prices_created_by FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_market_prices_metal_day ON market_prices (metal, observed_on);

CREATE TABLE notices (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    kind VARCHAR(40) NOT NULL, 
    detail VARCHAR(200) NOT NULL, 
    link VARCHAR(200) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    read_at TIMESTAMP WITHOUT TIME ZONE, 
    CONSTRAINT pk_notices PRIMARY KEY (id), 
    CONSTRAINT fk_notices_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_notices_user ON notices (user_id, created_at);

CREATE TABLE privacy_requests (
    id VARCHAR(36) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    reason TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    handled_at TIMESTAMP WITHOUT TIME ZONE, 
    handled_by VARCHAR(36), 
    CONSTRAINT pk_privacy_requests PRIMARY KEY (id), 
    CONSTRAINT ck_privacy_requests_status CHECK (status IN ('pending', 'completed', 'rejected', 'withdrawn')), 
    CONSTRAINT fk_privacy_requests_handled_by FOREIGN KEY(handled_by) REFERENCES users (id), 
    CONSTRAINT fk_privacy_requests_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_privacy_requests_pending ON privacy_requests (user_id) WHERE status = 'pending';

CREATE TABLE subscriptions (
    user_id VARCHAR(36) NOT NULL, 
    until TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    renews BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_subscriptions PRIMARY KEY (user_id), 
    CONSTRAINT fk_subscriptions_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);

ALTER TABLE users ADD COLUMN deleted_at TIMESTAMP WITHOUT TIME ZONE;

CREATE TABLE metals (
    code VARCHAR(20) NOT NULL, 
    hs VARCHAR(10) NOT NULL, 
    name_en VARCHAR(60) NOT NULL, 
    name_de VARCHAR(60) NOT NULL, 
    name_hi VARCHAR(60) NOT NULL, 
    synonyms VARCHAR(200) NOT NULL, 
    active BOOLEAN NOT NULL, 
    position INTEGER NOT NULL, 
    version INTEGER NOT NULL, 
    CONSTRAINT pk_metals PRIMARY KEY (code)
);

INSERT INTO metals (code, hs, name_en, name_de, name_hi, synonyms, active, position, version) VALUES ('Copper', '7404', 'Copper', 'Kupfer', 'तांबा', '', true, 1, 1);

INSERT INTO metals (code, hs, name_en, name_de, name_hi, synonyms, active, position, version) VALUES ('Aluminium', '7602', 'Aluminium', 'Aluminium', 'एल्युमिनियम', 'aluminum एल्यूमीनियम', true, 2, 1);

INSERT INTO metals (code, hs, name_en, name_de, name_hi, synonyms, active, position, version) VALUES ('Zinc', '7902', 'Zinc', 'Zink', 'जिंक', 'जस्ता', true, 3, 1);

CREATE TABLE platform_settings (
    id SERIAL NOT NULL, 
    inspection_fee_cents INTEGER NOT NULL, 
    plan_cents INTEGER NOT NULL, 
    usd_rate FLOAT NOT NULL, 
    inr_rate FLOAT NOT NULL, 
    rates_date DATE NOT NULL, 
    version INTEGER NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_platform_settings PRIMARY KEY (id), 
    CONSTRAINT ck_platform_settings_single CHECK (id = 1), 
    CONSTRAINT ck_platform_settings_amounts CHECK (inspection_fee_cents > 0 AND plan_cents > 0 AND usd_rate > 0 AND inr_rate > 0)
);

INSERT INTO platform_settings (id, inspection_fee_cents, plan_cents, usd_rate, inr_rate, rates_date, version, updated_at) VALUES (1, 50000, 5000, 1.04, 90.0, '2026-12-31', 1, '2026-12-31 00:00:00');

ALTER TABLE lots DROP CONSTRAINT ck_lots_metal;

ALTER TABLE lots ADD CONSTRAINT fk_lots_metal FOREIGN KEY(metal) REFERENCES metals (code);

ALTER TABLE market_prices DROP CONSTRAINT ck_market_prices_metal;

ALTER TABLE market_prices ADD CONSTRAINT fk_market_prices_metal FOREIGN KEY(metal) REFERENCES metals (code);


CREATE TABLE alembic_version (version_num varchar(32) NOT NULL PRIMARY KEY);
INSERT INTO alembic_version VALUES ('0005');
-- Private, not exposed to the Data API. Existing backend connects over PostgreSQL TLS.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='scrapintel_app' LOOP
    EXECUTE format('ALTER TABLE scrapintel_app.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    EXECUTE format('REVOKE ALL ON TABLE scrapintel_app.%I FROM PUBLIC, anon, authenticated, service_role', t.tablename);
  END LOOP;
END $$;
revoke all on all sequences in schema scrapintel_app from public, anon, authenticated, service_role;
