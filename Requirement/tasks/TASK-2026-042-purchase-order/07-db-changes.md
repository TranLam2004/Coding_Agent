# Thay đổi Database — `TASK-2026-042`

* **Migration cần tạo:** `backend/geo-erp-app/src/main/resources/db/migration/V202612201000__create_purchase_orders_tables.sql`
* **Owner:** Dev / DBA

## 1. Bảng mới `po_number_sequences` (Hỗ trợ Q-01 sinh mã `PO-YYYYMM-NNNN` không trùng)
* `year_month VARCHAR(6) PRIMARY KEY` (VD: `202612`)
* `last_seq INTEGER NOT NULL DEFAULT 0`

## 2. Bảng mới `purchase_orders`
* Kế thừa đủ 6 cột audit + soft delete theo `A4/02-db-conventions.md` (`id`, `version`, `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at`).
* `po_number VARCHAR(32) NOT NULL` (Partial unique index `uq_purchase_orders_po_number_active WHERE deleted_at IS NULL`).
* `supplier_id UUID NOT NULL REFERENCES customers(id)` + index `idx_purchase_orders_supplier_id`.
* `warehouse_id UUID NOT NULL REFERENCES warehouses(id)` + index `idx_purchase_orders_warehouse_id`.
* `expected_delivery_date DATE NOT NULL`.
* `status VARCHAR(30) NOT NULL DEFAULT 'DRAFT'` (`CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','CANCELLED'))`).
* `total_amount NUMERIC(18, 2) NOT NULL DEFAULT 0` (`CHECK (total_amount >= 0)`).
* `note VARCHAR(500)`, `cancel_reason VARCHAR(300)`, `approved_by VARCHAR(64)`, `approved_at TIMESTAMPTZ`.

## 3. Bảng mới `purchase_order_items`
* `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
* `purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE` + index `idx_po_items_po_id`
* `product_id UUID NOT NULL REFERENCES products(id)` + index `idx_po_items_product_id`
* `quantity NUMERIC(15, 3) NOT NULL CHECK (quantity > 0)`
* `unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)`
* `line_total NUMERIC(18, 2) NOT NULL CHECK (line_total >= 0)`
* Unique constraint `uq_po_items_order_product UNIQUE (purchase_order_id, product_id)` (cấm trùng sản phẩm trong cùng 1 đơn).
