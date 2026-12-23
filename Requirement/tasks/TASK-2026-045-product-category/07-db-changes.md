# Thay đổi Database — `TASK-2026-045`

* **Migration cần tạo:** `backend/geo-erp-app/src/main/resources/db/migration/V202612201400__add_category_to_products.sql`
* **Nội dung:**
  - `ALTER TABLE products ADD COLUMN category VARCHAR(50) NOT NULL DEFAULT 'GENERAL';`
  - `ALTER TABLE products ADD CONSTRAINT chk_products_category CHECK (category IN ('GENERAL', 'RAW_MATERIAL', 'FINISHED_GOOD', 'PACKAGING'));`
  - `CREATE INDEX idx_products_category_active ON products (category) WHERE deleted_at IS NULL;`
  - Kèm comment `-- ROLLBACK PLAN:` ở cuối file theo quy tắc `A4/03-migration-rules.md`.
