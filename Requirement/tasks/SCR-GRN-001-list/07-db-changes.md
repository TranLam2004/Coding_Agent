# Thay đổi Database — `SCR-GRN-001` (Khởi tạo Schema Phiếu Nhập Kho)

* **Migration cần tạo:** `backend/geo-erp-app/src/main/resources/db/migration/V202612221000__create_goods_receipts_tables.sql`
* **Owner:** Dev / DBA
* **Liên kết bảng hiện có:** `customers(id)`, `warehouses(id)`, `products(id)`

## 1. Bảng mới `grn_number_sequences` (Sinh mã `GRN-YYYYMM-NNNN` an toàn đồng thời)
* `year_month VARCHAR(6) PRIMARY KEY` (VD: `202612`)
* `last_seq INTEGER NOT NULL DEFAULT 0`

## 2. Bảng mới `goods_receipts`
* Đủ 6 cột audit + soft-delete chuẩn `A4/02-db-conventions.md` (`version`, `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at`).
* `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
* `grn_number VARCHAR(32) NOT NULL` — Partial unique index `uq_goods_receipts_grn_number_active ON goods_receipts (grn_number) WHERE deleted_at IS NULL`.
* `reference_doc_no VARCHAR(64)` (VD: mã PO liên quan).
* `supplier_id UUID NOT NULL REFERENCES customers(id)` + index `idx_goods_receipts_supplier_id`.
* `warehouse_id UUID NOT NULL REFERENCES warehouses(id)` + index `idx_goods_receipts_warehouse_id`.
* `receipt_date DATE NOT NULL` + index `idx_goods_receipts_status_date (status, receipt_date) WHERE deleted_at IS NULL`.
* `status VARCHAR(30) NOT NULL DEFAULT 'DRAFT'` (`CHECK (status IN ('DRAFT','CONFIRMED','CANCELLED'))`).
* `total_amount NUMERIC(18, 2) NOT NULL DEFAULT 0.00` (`CHECK (total_amount >= 0)`).
* `note VARCHAR(500)`, `cancel_reason VARCHAR(300)`, `confirmed_by VARCHAR(64)`, `confirmed_at TIMESTAMPTZ`.

## 3. Bảng mới `goods_receipt_items`
* `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
* `goods_receipt_id UUID NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE` + index `idx_grn_items_grn_id`.
* `product_id UUID NOT NULL REFERENCES products(id)` + index `idx_grn_items_product_id`.
* `ordered_qty NUMERIC(15, 3) NOT NULL CHECK (ordered_qty > 0)`
* `received_qty NUMERIC(15, 3) NOT NULL CHECK (received_qty >= 0)`
* `rejected_qty NUMERIC(15, 3) NOT NULL DEFAULT 0 CHECK (rejected_qty >= 0)`
* `unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)`
* `line_total NUMERIC(18, 2) NOT NULL CHECK (line_total >= 0)`
* `lot_number VARCHAR(64)`, `expiry_date DATE`.
* `CONSTRAINT chk_grn_items_qty_balance CHECK (received_qty + rejected_qty <= ordered_qty)`
* `CONSTRAINT uq_grn_items_receipt_product UNIQUE (goods_receipt_id, product_id)`

## 4. Yêu cầu bắt buộc
* Đính kèm `-- @req(REQ-GRN-001, REQ-GRN-002, REQ-GRN-003)` ở đầu file và `-- ROLLBACK PLAN:` ở cuối file.
* Tuyệt đối không dùng `FLOAT`/`DOUBLE`/`MONEY`, `TIMESTAMP` thiếu múi giờ, hay PostgreSQL `ENUM`.
