# A4.2 — Quy ước Database (PostgreSQL 16)

> **Owner:** DBA | **Version:** 1.0.0

## 1. Quy tắc đặt tên
* Toàn bộ tên bảng, cột, constraint, index dùng `snake_case` chữ thường.
* Tên bảng ở **số nhiều** (`purchase_orders`, `purchase_order_items`).
* Khóa chính luôn là `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`.
* Khóa ngoại đặt tên `<parent_singular>_id` kèm constraint `fk_<table>_<parent>`.
* Unique index: `uq_<table>_<cols>`; Non-unique index: `idx_<table>_<cols>`; Check constraint: `chk_<table>_<col>`.

## 2. Kiểu dữ liệu chuẩn
* Tiền tệ / tổng tiền: `NUMERIC(18, 2)` (tuyệt đối cấm `FLOAT`/`DOUBLE PRECISION`).
* Số lượng: `NUMERIC(15, 3)` hoặc `INTEGER` tùy đơn vị tính.
* Thời gian: `TIMESTAMPTZ` (lưu UTC).
* Trạng thái / Enum: `VARCHAR(30)` kèm `CHECK` constraint (không dùng Postgres `ENUM` type để dễ tiến hóa schema).

## 3. Cột Audit & Soft Delete bắt buộc (trên mọi bảng nghiệp vụ chính)
Mọi bảng kế thừa `BaseAuditableEntity` bắt buộc có đủ 6 cột sau:
* `version BIGINT NOT NULL DEFAULT 0`
* `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
* `created_by VARCHAR(64) NOT NULL`
* `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
* `updated_by VARCHAR(64) NOT NULL`
* `deleted_at TIMESTAMPTZ` (NULL = đang hoạt động; NOT NULL = đã xóa mềm)

## 4. Quy tắc Index
* Mọi cột khóa ngoại (`supplier_id`, `warehouse_id`, `purchase_order_id`, `product_id`) **bắt buộc có index**.
* Unique constraint trên bảng có soft delete **bắt buộc dùng partial unique index** với `WHERE deleted_at IS NULL`.
