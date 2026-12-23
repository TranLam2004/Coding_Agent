-- Golden Sample Flyway Migration: V202501151000__create_customers_table.sql
-- Owner: DBA | Module: customer

CREATE TABLE customers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_code   VARCHAR(32)  NOT NULL,
    name            VARCHAR(200) NOT NULL,
    tax_code        VARCHAR(32),
    status          VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    version         BIGINT       NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    created_by      VARCHAR(64)  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_by      VARCHAR(64)  NOT NULL,
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT chk_customers_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE UNIQUE INDEX uq_customers_code_active
    ON customers (customer_code)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_customers_status_created
    ON customers (status, created_at DESC)
    WHERE deleted_at IS NULL;
