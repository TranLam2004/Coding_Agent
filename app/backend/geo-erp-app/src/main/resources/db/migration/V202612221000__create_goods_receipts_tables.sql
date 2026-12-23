-- @req(REQ-GRN-001, REQ-GRN-002, REQ-GRN-003)
-- Migration: V202612221000__create_goods_receipts_tables.sql
-- Task: SCR-GRN-001 (GoodsReceiptListPage + Schema initialization)
-- Module: inventory

CREATE TABLE grn_number_sequences (
    year_month  VARCHAR(6)   PRIMARY KEY,
    last_seq    INTEGER      NOT NULL DEFAULT 0,
    version     BIGINT       NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    created_by  VARCHAR(64)  NOT NULL DEFAULT 'system',
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_by  VARCHAR(64)  NOT NULL DEFAULT 'system',
    deleted_at  TIMESTAMPTZ,
    CONSTRAINT chk_grn_number_sequences_last_seq CHECK (last_seq >= 0)
);

CREATE TABLE goods_receipts (
    id                UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    grn_number        VARCHAR(32)     NOT NULL,
    reference_doc_no  VARCHAR(64),
    supplier_id       UUID            NOT NULL,
    warehouse_id      UUID            NOT NULL,
    receipt_date      DATE            NOT NULL,
    status            VARCHAR(30)     NOT NULL DEFAULT 'DRAFT',
    total_amount      NUMERIC(18, 2)  NOT NULL DEFAULT 0.00,
    note              VARCHAR(500),
    cancel_reason     VARCHAR(300),
    confirmed_by      VARCHAR(64),
    confirmed_at      TIMESTAMPTZ,
    version           BIGINT          NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    created_by        VARCHAR(64)     NOT NULL,
    updated_at        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_by        VARCHAR(64)     NOT NULL,
    deleted_at        TIMESTAMPTZ,
    CONSTRAINT fk_goods_receipts_supplier FOREIGN KEY (supplier_id) REFERENCES customers (id),
    CONSTRAINT fk_goods_receipts_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses (id),
    CONSTRAINT chk_goods_receipts_status CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    CONSTRAINT chk_goods_receipts_total_amount CHECK (total_amount >= 0)
);

CREATE UNIQUE INDEX uq_goods_receipts_grn_number_active
    ON goods_receipts (grn_number)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_goods_receipts_supplier_id
    ON goods_receipts (supplier_id);

CREATE INDEX idx_goods_receipts_warehouse_id
    ON goods_receipts (warehouse_id);

CREATE INDEX idx_goods_receipts_status_date
    ON goods_receipts (status, receipt_date)
    WHERE deleted_at IS NULL;

CREATE TABLE goods_receipt_items (
    id                UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    goods_receipt_id  UUID            NOT NULL,
    product_id        UUID            NOT NULL,
    ordered_qty       NUMERIC(15, 3)  NOT NULL,
    received_qty      NUMERIC(15, 3)  NOT NULL,
    rejected_qty      NUMERIC(15, 3)  NOT NULL DEFAULT 0,
    unit_price        NUMERIC(18, 2)  NOT NULL,
    line_total        NUMERIC(18, 2)  NOT NULL,
    lot_number        VARCHAR(64),
    expiry_date       DATE,
    version           BIGINT          NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    created_by        VARCHAR(64)     NOT NULL,
    updated_at        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_by        VARCHAR(64)     NOT NULL,
    deleted_at        TIMESTAMPTZ,
    CONSTRAINT fk_goods_receipt_items_receipt FOREIGN KEY (goods_receipt_id) REFERENCES goods_receipts (id) ON DELETE CASCADE,
    CONSTRAINT fk_goods_receipt_items_product FOREIGN KEY (product_id) REFERENCES products (id),
    CONSTRAINT chk_grn_items_ordered_qty CHECK (ordered_qty > 0),
    CONSTRAINT chk_grn_items_received_qty CHECK (received_qty >= 0),
    CONSTRAINT chk_grn_items_rejected_qty CHECK (rejected_qty >= 0),
    CONSTRAINT chk_grn_items_unit_price CHECK (unit_price >= 0),
    CONSTRAINT chk_grn_items_line_total CHECK (line_total >= 0),
    CONSTRAINT chk_grn_items_qty_balance CHECK (received_qty + rejected_qty <= ordered_qty),
    CONSTRAINT uq_grn_items_receipt_product UNIQUE (goods_receipt_id, product_id)
);

CREATE INDEX idx_grn_items_grn_id
    ON goods_receipt_items (goods_receipt_id);

CREATE INDEX idx_grn_items_product_id
    ON goods_receipt_items (product_id);

-- ROLLBACK PLAN:
-- DROP INDEX IF EXISTS idx_grn_items_product_id;
-- DROP INDEX IF EXISTS idx_grn_items_grn_id;
-- DROP TABLE IF EXISTS goods_receipt_items;
-- DROP INDEX IF EXISTS idx_goods_receipts_status_date;
-- DROP INDEX IF EXISTS idx_goods_receipts_warehouse_id;
-- DROP INDEX IF EXISTS idx_goods_receipts_supplier_id;
-- DROP INDEX IF EXISTS uq_goods_receipts_grn_number_active;
-- DROP TABLE IF EXISTS goods_receipts;
-- DROP TABLE IF EXISTS grn_number_sequences;
