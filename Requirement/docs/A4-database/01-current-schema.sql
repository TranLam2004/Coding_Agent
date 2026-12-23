-- A4.1 Current Database Schema Snapshot (PostgreSQL 16)
-- Owner: DBA / Tech Lead | Database: PostgreSQL 16 (GEO-ERP)

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Customers / Suppliers (Master Data)
CREATE TABLE customers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_code   VARCHAR(32)  NOT NULL,
    name            VARCHAR(200) NOT NULL,
    tax_code        VARCHAR(32),
    customer_type   VARCHAR(20)  NOT NULL DEFAULT 'CUSTOMER', -- CUSTOMER | SUPPLIER | BOTH
    status          VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    version         BIGINT       NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    created_by      VARCHAR(64)  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_by      VARCHAR(64)  NOT NULL,
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT chk_customers_type CHECK (customer_type IN ('CUSTOMER', 'SUPPLIER', 'BOTH')),
    CONSTRAINT chk_customers_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);
CREATE UNIQUE INDEX uq_customers_code_active ON customers (customer_code) WHERE deleted_at IS NULL;

-- 2. Warehouses
CREATE TABLE warehouses (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_code  VARCHAR(32)  NOT NULL,
    name            VARCHAR(150) NOT NULL,
    status          VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    version         BIGINT       NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    created_by      VARCHAR(64)  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_by      VARCHAR(64)  NOT NULL,
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT chk_warehouses_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);
CREATE UNIQUE INDEX uq_warehouses_code_active ON warehouses (warehouse_code) WHERE deleted_at IS NULL;

-- 3. Products
CREATE TABLE products (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sku             VARCHAR(64)    NOT NULL,
    name            VARCHAR(200)   NOT NULL,
    unit            VARCHAR(20)    NOT NULL,
    unit_price      NUMERIC(18, 2) NOT NULL DEFAULT 0,
    status          VARCHAR(20)    NOT NULL DEFAULT 'ACTIVE',
    version         BIGINT         NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    created_by      VARCHAR(64)    NOT NULL,
    updated_at      TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    updated_by      VARCHAR(64)    NOT NULL,
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT chk_products_price CHECK (unit_price >= 0),
    CONSTRAINT chk_products_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);
CREATE UNIQUE INDEX uq_products_sku_active ON products (sku) WHERE deleted_at IS NULL;
