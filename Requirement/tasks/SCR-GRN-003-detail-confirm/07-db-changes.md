# Thay đổi Database — `SCR-GRN-003` (Bảng Tồn Kho & Sổ Cái Biến Động)

* **Migration cần tạo:** `backend/geo-erp-app/src/main/resources/db/migration/V202612221100__create_warehouse_stock_tables.sql`
* **Owner:** Dev / DBA
* **Liên kết bảng hiện có:** `warehouses(id)`, `products(id)`

## 1. Bảng mới `warehouse_stocks` (Tồn kho hiện hành theo Kho × Sản phẩm)
* Đủ 6 cột audit + soft-delete chuẩn `A4/02-db-conventions.md` (`version`, `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at`).
* `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
* `warehouse_id UUID NOT NULL REFERENCES warehouses(id)` + index `idx_warehouse_stocks_warehouse_id`.
* `product_id UUID NOT NULL REFERENCES products(id)` + index `idx_warehouse_stocks_product_id`.
* `on_hand_qty NUMERIC(15, 3) NOT NULL DEFAULT 0.000 CHECK (on_hand_qty >= 0)`
* `reserved_qty NUMERIC(15, 3) NOT NULL DEFAULT 0.000 CHECK (reserved_qty >= 0)`
* Partial unique index `uq_warehouse_stocks_wh_product_active ON warehouse_stocks (warehouse_id, product_id) WHERE deleted_at IS NULL`.

## 2. Bảng mới `stock_movements` (Sổ cái biến động tồn kho — Append-only)
* Đủ 6 cột audit + soft-delete chuẩn `A4/02-db-conventions.md`.
* `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
* `warehouse_id UUID NOT NULL REFERENCES warehouses(id)` + index `idx_stock_movements_wh_id`.
* `product_id UUID NOT NULL REFERENCES products(id)` + index `idx_stock_movements_product_id`.
* `movement_type VARCHAR(30) NOT NULL` (`CHECK (movement_type IN ('RECEIPT_IN', 'ISSUE_OUT', 'ADJUST_IN', 'ADJUST_OUT'))`).
* `qty_delta NUMERIC(15, 3) NOT NULL` (`CHECK (qty_delta <> 0)`).
* `balance_after NUMERIC(15, 3) NOT NULL CHECK (balance_after >= 0)`.
* `ref_doc_type VARCHAR(30) NOT NULL` (VD: `'GOODS_RECEIPT'`).
* `ref_doc_id UUID NOT NULL`, `ref_doc_no VARCHAR(32) NOT NULL`.
* Index truy vấn lịch sử: `idx_stock_movements_wh_prod_created (warehouse_id, product_id, created_at DESC)`.

## 3. Yêu cầu bắt buộc
* Đính kèm `-- @req(REQ-GRN-007, REQ-GRN-008)` ở đầu file và `-- ROLLBACK PLAN:` ở cuối file.
* Cấm dùng `FLOAT`/`DOUBLE`/`MONEY`, `TIMESTAMP` thiếu múi giờ, hay PostgreSQL `ENUM`.
