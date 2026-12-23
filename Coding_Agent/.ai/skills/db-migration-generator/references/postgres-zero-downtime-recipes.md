# PostgreSQL 16 + Flyway Zero-Downtime Recipes (27 `LamT1SqlGuard` Rules)

> **On-demand reference for `db-migration-generator`.** Nạp khi viết file `VYYYYMMDDHHMM__*.sql` có sửa bảng cũ, thêm constraint/index, hoặc gặp vi phạm từ `LamT1SqlGuardEngine`.

## 1. Template Chuẩn Khi `CREATE TABLE` Mới (Database Conventions (từ JIT Context Packet))

```sql
-- @req(REQ-ORD-001, REQ-ORD-005)
CREATE TABLE orders (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    po_number               VARCHAR(32)     NOT NULL,
    supplier_id             UUID            NOT NULL,
    status                  VARCHAR(30)     NOT NULL DEFAULT 'DRAFT',
    total_amount            NUMERIC(18, 2)  NOT NULL DEFAULT 0.00,
    expected_delivery_date  DATE            NOT NULL,
    -- 6 cột Audit & Soft Delete bắt buộc (AuditableEntity)
    version                 BIGINT          NOT NULL DEFAULT 0,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    created_by              VARCHAR(64)     NOT NULL,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_by              VARCHAR(64)     NOT NULL,
    deleted_at              TIMESTAMPTZ,
    CONSTRAINT fk_orders_supplier FOREIGN KEY (supplier_id) REFERENCES customers (id),
    CONSTRAINT chk_orders_status CHECK (status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'CANCELLED')),
    CONSTRAINT chk_orders_amount CHECK (total_amount >= 0)
);

-- Bắt buộc tên tường minh idx_* / uq_*, partial unique cho bảng soft-delete, index mọi FK
CREATE UNIQUE INDEX uq_orders_po_number
    ON orders (po_number)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_orders_supplier_id
    ON orders (supplier_id);

-- ROLLBACK PLAN:
-- DROP INDEX IF EXISTS idx_orders_supplier_id;
-- DROP INDEX IF EXISTS uq_orders_po_number;
-- DROP TABLE IF EXISTS orders;
```

## 2. Công Thức An Toàn Khi Sửa Bảng Đã Có Dữ Liệu (Zero-Downtime)

### A. Timeout bắt buộc chống Lock Queue (`LAMT1-SQL-014`)
```sql
SET lock_timeout = '2s';
SET statement_timeout = '10s';
```
**Cấm** đặt `SET lock_timeout = '0'` hoặc `SET statement_timeout = '0'`.

### B. Tạo/Xóa Index `CONCURRENTLY` Không Crash Flyway (`LAMT1-SQL-013`)
Flyway mặc định bọc mọi `V*.sql` trong 1 transaction → `CONCURRENTLY` **sẽ crash** (`cannot run inside a transaction block`). Phải tách thành file riêng gồm **1 cặp**:
- `V202612211030__idx_orders_status.sql`:
  ```sql
  -- @req(REQ-ORD-002)
  CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_status
      ON orders (status)
      WHERE deleted_at IS NULL;
  -- ROLLBACK PLAN: chạy DROP INDEX CONCURRENTLY idx_orders_status; trong migration non-tx riêng.
  ```
- `V202612211030__idx_orders_status.sql.conf`:
  ```properties
  executeInTransaction=false
  ```

### C. Thêm `FOREIGN KEY` / `CHECK` 2 Pha (`LAMT1-SQL-008`, `LAMT1-SQL-015`)
- **Migration 1 (chỉ lấy lock metadata rất ngắn):**
  ```sql
  SET lock_timeout = '2s';
  SET statement_timeout = '10s';
  ALTER TABLE orders
      ADD CONSTRAINT fk_orders_warehouse
      FOREIGN KEY (warehouse_id) REFERENCES warehouses (id) NOT VALID;
  ```
- **Migration 2 (riêng file khác — tuyệt đối KHÔNG chung file/tx với Migration 1):**
  ```sql
  SET lock_timeout = '2s';
  SET statement_timeout = '30s';
  ALTER TABLE orders VALIDATE CONSTRAINT fk_orders_warehouse;
  ```

### D. `SET NOT NULL` Không Khóa Toàn Bảng trên PG 12+ (`LAMT1-SQL-016`)
1. Migration 1: `ADD CONSTRAINT chk_po_note_nn CHECK (note IS NOT NULL) NOT VALID;`
2. Migration 2: `VALIDATE CONSTRAINT chk_po_note_nn;`
3. Migration 3: `ALTER TABLE orders ALTER COLUMN note SET NOT NULL; ALTER TABLE orders DROP CONSTRAINT chk_po_note_nn;`

### E. `ADD COLUMN` Tránh Rewrite Toàn Bảng (`LAMT1-SQL-003`, `LAMT1-SQL-017`)
- **An toàn (metadata-only PG 11+):** `DEFAULT 0`, `DEFAULT false`, `DEFAULT 'DRAFT'`, `DEFAULT NOW()`.
- **Cấm trên bảng cũ (rewrite under `ACCESS EXCLUSIVE`):** `DEFAULT gen_random_uuid()`, `DEFAULT uuid_generate_v4()`, `DEFAULT random()`, `SERIAL`/`BIGSERIAL`, `GENERATED ALWAYS AS (...) STORED`.

### F. `UNIQUE` / `PRIMARY KEY` Trên Bảng Cũ (`LAMT1-SQL-018`)
1. Migration non-tx (`.conf` `executeInTransaction=false`): `CREATE UNIQUE INDEX CONCURRENTLY uq_t_code ON t (code);`
2. Migration sau: `ALTER TABLE t ADD CONSTRAINT uq_t_code UNIQUE USING INDEX uq_t_code;`

## 3. Bảng Tra Nhanh Các Lỗi Thường Gặp Của `LamT1SqlGuardEngine`
| Rule ID | Lỗi | Cách sửa nhanh |
| --- | --- | --- |
| `001` | Tên file sai chuẩn | Đổi thành `V<YYYYMMDDHHMM>__<snake_case>.sql`. |
| `002` / `009` / `012` / `020` | `DROP`, `ALTER TYPE`, `RENAME`, `DROP NOT NULL`, `TRUNCATE CASCADE` | Chuyển sang Expand & Contract (`gate2-planner/references/expand-contract-migration.md`). |
| `010` / `011` | `CHAR(n)` / `TIMESTAMP` thiếu múi giờ | Đổi thành `VARCHAR(n)` / `TEXT` và `TIMESTAMPTZ`. |
| `019` | Tên bảng/cột/index/constraint > 63 bytes | Rút ngắn định danh để tránh PostgreSQL tự cắt tên. |
| `DB-01`..`DB-07` | Thiếu `-- ROLLBACK PLAN:`, thiếu 6 cột audit, dùng `FLOAT`/`DOUBLE`, Postgres `ENUM`, thiếu `WHERE deleted_at IS NULL`, thiếu index FK, có `INSERT INTO` dummy | Bổ sung đủ theo template Mục 1; dùng `NUMERIC(18,2)` và `VARCHAR(30) + CHECK`. |
| `LAMT1-SQL-IGN` | `-- lamt1-sql-ignore` sai mã luật / thiếu lý do / không còn tác dụng | Gỡ ignore thừa hoặc ghi rõ `-- lamt1-sql-ignore <RULE_ID> -- <lý do>`. |
