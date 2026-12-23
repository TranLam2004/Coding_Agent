-- Deterministic SQL Test Seed for SCR-GRN-001 (GoodsReceiptListPage)
-- TEST DATA ONLY — never include in production Flyway migrations.
-- Order: Parent -> Child (customers, warehouses, products, grn_number_sequences, goods_receipts, goods_receipt_items)

-- 1. Suppliers (customers)
INSERT INTO customers (id, customer_code, name, tax_code, customer_type, status, version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES
    ('11111111-1111-1111-1111-111111111101', 'SUP-TEST-01', 'Acme Supply', '0100000001', 'SUPPLIER', 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL),
    ('11111111-1111-1111-1111-111111111102', 'SUP-TEST-02', 'Global Tech', '0100000002', 'SUPPLIER', 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL);

-- 2. Warehouses
INSERT INTO warehouses (id, warehouse_code, name, status, version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES
    ('22222222-2222-2222-2222-222222222201', 'WH-HCM-01', 'Kho HCM', 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL),
    ('22222222-2222-2222-2222-222222222202', 'WH-HN-01', 'Kho HN', 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL);

-- 3. Products
INSERT INTO products (id, sku, name, unit, unit_price, status, version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES
    ('33333333-3333-3333-3333-333333333301', 'SKU-TEST-01', 'Synthetic Widget A', 'PCS', 1250000.55, 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL),
    ('33333333-3333-3333-3333-333333333302', 'SKU-TEST-02', 'Synthetic Widget B', 'BOX', 820000.45, 'ACTIVE', 0,
     '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-01T00:00:00Z', 'seed-bot', NULL);

-- 4. GRN Number Sequences
INSERT INTO grn_number_sequences (year_month, last_seq, version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES
    ('202612', 6, 0, '2026-12-01T00:00:00Z', 'seed-bot', '2026-12-22T02:00:00Z', 'seed-bot', NULL);

-- 5. Goods Receipts (aligned with B1 TC-GRN-01, TC-GRN-07, TC-GRN-10, TC-GRN-11)
-- Expected active KPI in 2026-12 UTC:
--   totalCount = 5, draftCount = 1, confirmedCount = 3, cancelledCount = 1
--   confirmedValueThisMonth = 12500000.55 + 8200000.45 = 20700001.00
INSERT INTO goods_receipts (
    id, grn_number, reference_doc_no, supplier_id, warehouse_id, receipt_date,
    status, total_amount, note, cancel_reason, confirmed_by, confirmed_at,
    version, created_at, created_by, updated_at, updated_by, deleted_at
)
VALUES
    ('44444444-4444-4444-4444-444444444401', 'GRN-202612-0001', 'PO-202612-001',
     '11111111-1111-1111-1111-111111111101', '22222222-2222-2222-2222-222222222201', '2026-12-22',
     'DRAFT', 5000000.00, 'Synthetic draft receipt', NULL, NULL, NULL,
     0, '2026-12-22T01:30:00Z', 'warehouse-test-01', '2026-12-22T01:30:00Z', 'warehouse-test-01', NULL),
    ('44444444-4444-4444-4444-444444444402', 'GRN-202612-0002', 'PO-202612-002',
     '11111111-1111-1111-1111-111111111101', '22222222-2222-2222-2222-222222222201', '2026-12-21',
     'CONFIRMED', 12500000.55, 'Confirmed in Dec UTC', NULL, 'manager-test-01', '2026-12-21T08:00:00Z',
     1, '2026-12-21T07:00:00Z', 'warehouse-test-01', '2026-12-21T08:00:00Z', 'manager-test-01', NULL),
    ('44444444-4444-4444-4444-444444444403', 'GRN-202612-0003', 'PO-202612-003',
     '11111111-1111-1111-1111-111111111102', '22222222-2222-2222-2222-222222222202', '2026-12-18',
     'CONFIRMED', 8200000.45, 'Confirmed in Dec UTC', NULL, 'manager-test-01', '2026-12-18T10:30:00Z',
     1, '2026-12-18T09:00:00Z', 'warehouse-test-01', '2026-12-18T10:30:00Z', 'manager-test-01', NULL),
    ('44444444-4444-4444-4444-444444444404', 'GRN-202612-0004', 'PO-202611-099',
     '11111111-1111-1111-1111-111111111102', '22222222-2222-2222-2222-222222222202', '2026-12-01',
     'CONFIRMED', 9999999.00, 'Confirmed in Nov UTC boundary', NULL, 'manager-test-01', '2026-11-30T23:59:59Z',
     1, '2026-11-30T22:00:00Z', 'warehouse-test-01', '2026-11-30T23:59:59Z', 'manager-test-01', NULL),
    ('44444444-4444-4444-4444-444444444405', 'GRN-202612-0005', 'PO-202612-005',
     '11111111-1111-1111-1111-111111111101', '22222222-2222-2222-2222-222222222201', '2026-12-10',
     'CANCELLED', 3000000.00, 'Cancelled receipt', 'Synthetic cancellation', NULL, NULL,
     1, '2026-12-10T06:00:00Z', 'warehouse-test-01', '2026-12-10T07:00:00Z', 'manager-test-01', NULL),
    ('44444444-4444-4444-4444-444444444406', 'GRN-202612-0006', 'PO-202612-006',
     '11111111-1111-1111-1111-111111111102', '22222222-2222-2222-2222-222222222202', '2026-12-15',
     'CONFIRMED', 7000000.00, 'Soft-deleted confirmed receipt', NULL, 'manager-test-01', '2026-12-15T05:00:00Z',
     2, '2026-12-15T04:00:00Z', 'warehouse-test-01', '2026-12-15T06:00:00Z', 'manager-test-01', '2026-12-15T06:00:00Z');

-- 6. Goods Receipt Items
INSERT INTO goods_receipt_items (
    id, goods_receipt_id, product_id, ordered_qty, received_qty, rejected_qty,
    unit_price, line_total, lot_number, expiry_date,
    version, created_at, created_by, updated_at, updated_by, deleted_at
)
VALUES
    ('55555555-5555-5555-5555-555555555501', '44444444-4444-4444-4444-444444444401',
     '33333333-3333-3333-3333-333333333301', 5.000, 5.000, 0.000, 1000000.00, 5000000.00, 'LOT-202612-A', '2027-12-31',
     0, '2026-12-22T01:30:00Z', 'warehouse-test-01', '2026-12-22T01:30:00Z', 'warehouse-test-01', NULL),
    ('55555555-5555-5555-5555-555555555502', '44444444-4444-4444-4444-444444444402',
     '33333333-3333-3333-3333-333333333301', 10.000, 10.000, 0.000, 1250000.06, 12500000.55, 'LOT-202612-B', '2027-12-31',
     0, '2026-12-21T07:00:00Z', 'warehouse-test-01', '2026-12-21T07:00:00Z', 'warehouse-test-01', NULL),
    ('55555555-5555-5555-5555-555555555503', '44444444-4444-4444-4444-444444444403',
     '33333333-3333-3333-3333-333333333302', 10.000, 10.000, 0.000, 820000.05, 8200000.45, 'LOT-202612-C', '2027-06-30',
     0, '2026-12-18T09:00:00Z', 'warehouse-test-01', '2026-12-18T09:00:00Z', 'warehouse-test-01', NULL);

-- CLEANUP (Child -> Parent order for @Sql / @BeforeEach teardown):
-- DELETE FROM goods_receipt_items WHERE created_by IN ('seed-bot', 'warehouse-test-01');
-- DELETE FROM goods_receipts WHERE id IN ('44444444-4444-4444-4444-444444444401','44444444-4444-4444-4444-444444444402','44444444-4444-4444-4444-444444444403','44444444-4444-4444-4444-444444444404','44444444-4444-4444-4444-444444444405','44444444-4444-4444-4444-444444444406');
-- DELETE FROM grn_number_sequences WHERE year_month = '202612';
-- DELETE FROM products WHERE id IN ('33333333-3333-3333-3333-333333333301','33333333-3333-3333-3333-333333333302');
-- DELETE FROM warehouses WHERE id IN ('22222222-2222-2222-2222-222222222201','22222222-2222-2222-2222-222222222202');
-- DELETE FROM customers WHERE id IN ('11111111-1111-1111-1111-111111111101','11111111-1111-1111-1111-111111111102');
