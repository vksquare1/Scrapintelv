-- Additive migrations 0007–0009, generated from reviewed Alembic source.
-- Dedicated fictional sandbox; role remains NOLOGIN until secure provisioning.
SET LOCAL search_path = scrapintel_app, pg_catalog;
SELECT pg_advisory_xact_lock(518170240);
DO $$ BEGIN
 IF (SELECT version_num FROM alembic_version) IS DISTINCT FROM '0006' THEN
   RAISE EXCEPTION 'Expected ScrapIntel revision 0006';
 END IF;
END $$;
CREATE TABLE public_lots (
    lot_id VARCHAR(36) NOT NULL, 
    version INTEGER NOT NULL, 
    confirmed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    CONSTRAINT pk_public_lots PRIMARY KEY (lot_id), 
    CONSTRAINT fk_public_lots_lot_id FOREIGN KEY(lot_id) REFERENCES lots (id) ON DELETE CASCADE
);

CREATE TABLE buyer_requirements (
    id VARCHAR(36) NOT NULL, 
    buyer_id VARCHAR(36) NOT NULL, 
    metal VARCHAR(20) NOT NULL, 
    grade VARCHAR(100) NOT NULL, 
    quantity_kg INTEGER NOT NULL, 
    contamination VARCHAR(100) NOT NULL, 
    destination VARCHAR(100) NOT NULL, 
    needed_by DATE NOT NULL, 
    target_cents INTEGER, 
    status VARCHAR(20) NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    version INTEGER NOT NULL, 
    public BOOLEAN NOT NULL, 
    CONSTRAINT pk_buyer_requirements PRIMARY KEY (id), 
    CONSTRAINT ck_buyer_requirements_status CHECK (status IN ('open', 'paused', 'closed')), 
    CONSTRAINT ck_buyer_requirements_quantity CHECK (quantity_kg > 0), 
    CONSTRAINT fk_buyer_requirements_buyer_id FOREIGN KEY(buyer_id) REFERENCES users (id), 
    CONSTRAINT fk_buyer_requirements_metal FOREIGN KEY(metal) REFERENCES metals (code)
);

CREATE INDEX ix_requirements_buyer ON buyer_requirements (buyer_id);

CREATE INDEX ix_requirements_status_updated ON buyer_requirements (status, updated_at);

ALTER TABLE public_lots ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public_lots FROM PUBLIC, anon, authenticated, service_role;

ALTER TABLE buyer_requirements ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE buyer_requirements FROM PUBLIC, anon, authenticated, service_role;

CREATE TABLE trade_observations (
    hs VARCHAR(4) NOT NULL, 
    period DATE NOT NULL, 
    net_weight_kg INTEGER NOT NULL, 
    estimated BOOLEAN NOT NULL, 
    imported_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    imported_by VARCHAR(36) NOT NULL, 
    CONSTRAINT pk_trade_observations PRIMARY KEY (hs, period), 
    CONSTRAINT ck_trade_observations_weight CHECK (net_weight_kg >= 0), 
    CONSTRAINT ck_trade_observations_hs CHECK (hs IN ('7404', '7602', '7902')), 
    CONSTRAINT fk_trade_observations_imported_by FOREIGN KEY(imported_by) REFERENCES users (id)
);

ALTER TABLE trade_observations ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE trade_observations FROM PUBLIC, anon, authenticated, service_role;

ALTER TABLE email_outbox ADD COLUMN delivery_state VARCHAR(20) DEFAULT 'pending' NOT NULL;

ALTER TABLE email_outbox ADD COLUMN delivery_attempts INTEGER DEFAULT '0' NOT NULL;

ALTER TABLE email_outbox ADD COLUMN next_attempt_at TIMESTAMP WITHOUT TIME ZONE;

ALTER TABLE email_outbox ADD COLUMN lease_until TIMESTAMP WITHOUT TIME ZONE;

ALTER TABLE email_outbox ADD COLUMN delivered_at TIMESTAMP WITHOUT TIME ZONE;

ALTER TABLE email_outbox ADD COLUMN last_error VARCHAR(32);

CREATE INDEX ix_email_outbox_delivery ON email_outbox (delivery_state, next_attempt_at, lease_until);


GRANT SELECT, INSERT, UPDATE, DELETE ON public_lots TO scrapintel_runtime;
CREATE POLICY runtime_access ON public_lots FOR ALL TO scrapintel_runtime USING (true) WITH CHECK (true);
GRANT SELECT, INSERT, UPDATE, DELETE ON buyer_requirements TO scrapintel_runtime;
CREATE POLICY runtime_access ON buyer_requirements FOR ALL TO scrapintel_runtime USING (true) WITH CHECK (true);
GRANT SELECT, INSERT, UPDATE, DELETE ON trade_observations TO scrapintel_runtime;
CREATE POLICY runtime_access ON trade_observations FOR ALL TO scrapintel_runtime USING (true) WITH CHECK (true);

UPDATE alembic_version SET version_num='0009' WHERE version_num='0006';
