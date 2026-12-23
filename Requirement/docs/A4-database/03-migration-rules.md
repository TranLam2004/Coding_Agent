# A4.3 — Quy tắc DB Migration (Flyway)

> **Owner:** DBA | **Version:** 1.0.0

## 1. Quy tắc đặt tên & Version
* Thư mục: `backend/geo-erp-app/src/main/resources/db/migration/`
* Định dạng file bắt buộc: `VYYYYMMDDHHMM__<action>_<object>.sql`
  - Ví dụ đúng: `V202612201000__create_purchase_orders_tables.sql`
* **CẤM tuyệt đối** sửa đổi file migration cũ đã merge vào `develop`/`main` (gây lệch Flyway checksum).

## 2. Chính sách Rollback
* Mỗi file `V...sql` phải đi kèm comment block `-- ROLLBACK PLAN:` ở cuối file mô tả câu lệnh đảo ngược an toàn (hoặc file `U...sql` tương ứng khi cần).
* Ưu tiên chiến lược **Expand & Contract** (backward-compatible) để không gây downtime khi rolling deploy.

## 3. Các thao tác BỊ CẤM (SQLFluff / DBA Guard chặn cứng)
1. **CẤM** `DROP TABLE`, `DROP COLUMN`, `TRUNCATE` trên bảng đang có dữ liệu nếu chưa có ticket DBA duyệt riêng.
2. **CẤM** `ALTER TABLE ... ADD COLUMN ... NOT NULL` mà không có `DEFAULT` trên bảng đã có dữ liệu (gây lock & lỗi).
3. **CẤM** chèn dữ liệu test/dummy vào file migration production (dữ liệu test chỉ nằm ở `src/test/resources/`).
4. **CẤM** tạo index không có tên tường minh (phải đặt `idx_*` / `uq_*`).
