---
name: db-migration-generator
registry_key: db-migration-generator
command: /gen-db
phase: wave-1
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Database
project_agnostic: true
git_policy: human-owned
description: >-
  Generate zero-downtime Flyway PostgreSQL 16 migrations strictly following
  project Database Conventions, 27 LamT1SqlGuardEngine rules (Flyway tx-state,
  lock_timeout, NOT VALID split, audit columns, partial unique indexes,
  rollback plan), and 0-token OpenAPI TS codegen + breaking diff. Use at Wave 1
  ONLY when task has 07-db-changes.md.
---

# Skill: DB Migration Generator (Wave 1 — `/gen-db`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Sinh Flyway PostgreSQL 16 migration zero-downtime, chạy OpenAPI TS codegen 0-token và kiểm tra breaking-change contract ở Wave 1.
- **Dùng khi:** Wave 1 của task có `07-db-changes.md` (nếu không đổi schema DB, chỉ chạy OpenAPI codegen).
- **Không dùng khi:** Task không thay đổi schema DB hoặc yêu cầu viết seed dữ liệu test (`test-data-generator`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Cấm sửa migration cũ đã merge (phá Flyway checksum); cấm `DROP TABLE`/`DROP COLUMN`/`TRUNCATE CASCADE`/`RENAME`/`DROP NOT NULL`/`INSERT INTO` dữ liệu test trong migration production; cấm đọc tài liệu FE/UI.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git tag`, `git merge`, `git rebase`, hay `git push`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Current schema SQL, DB conventions, migration rules, Golden Sample SQL, permission matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `04-gate2-implementation-plan.json` (chunk DB), `07-db-changes.md` | Task workspace inputs | **Bắt buộc** |
| `--base-openapi <old-openapi.yaml>` (để kiểm tra breaking diff) | CLI flag | Tùy chọn |
| FE coding guideline, FE shared components, `06-ui-spec.md` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu `07-db-changes.md` mâu thuẫn schema hiện hành hoặc yêu cầu thao tác phá hủy chưa có phê duyệt DBA → **DỪNG NGAY**, báo **`NEEDS_CONTEXT`** hoặc **`BLOCKED`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** `python .ai/scripts/context_compiler.py --skill db-migration-generator --task <TASK-ID> --chunk <chunk-id>`.
2. **Đánh giá tác động bảng (`LamT1SchemaGraph`):** Bảng mới → dùng Golden Template (`[RULE-01]`); sửa bảng cũ → áp dụng đủ 6 công thức Zero-Downtime (`[RULE-02]`) hoặc Expand & Contract 5 pha.
3. **Sinh file migration:** `VYYYYMMDDHHMM__<action>_<object>.sql` (đầu file có `-- @req(REQ-XX-NNN)`, cuối file bắt buộc có `-- ROLLBACK PLAN:`).
4. **Kiểm chứng OpenAPI Contract (0-token):** Chạy `LamT1ContractEngine` sinh `generated/api-types.ts` & `api-client.ts` + kiểm tra Direction × Effect breaking changes khi có `--base-openapi`.
5. **Chạy SQL Guard 27 luật (`[GATE-01]`):** `verify_runner.py --mode pre-mr --sql-file <migration.sql>` phải đạt `error_count == 0` và `passed == true`.
6. **Bàn giao:** Để nguyên working tree sạch cho DBA/Dev review và kết thúc bằng 4-State Worker Status.

```text
[JIT Packet] -> [LamT1SchemaGraph] -> [Write V*.sql (+ .conf)] -> [OpenAPI Codegen & Diff]
                                                                          │
                          ┌── 0 SQL errors & clean diff ──┐              └── violation ──┐
                          ▼                                                               ▼
                Bàn giao DBA / Dev Review                                     Sửa theo Rule ID (Mục 4)
                      Status: DONE                                                Status: BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Golden SQL Template — `CREATE TABLE` Mới
```sql
-- @req(REQ-ORD-001, REQ-ORD-005)
CREATE TABLE orders (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    order_number            VARCHAR(32)     NOT NULL,
    supplier_id             UUID            NOT NULL,
    status                  VARCHAR(30)     NOT NULL DEFAULT 'DRAFT',
    total_amount            NUMERIC(18, 2)  NOT NULL DEFAULT 0.00,
    expected_delivery_date  DATE            NOT NULL,
    -- 6 cột Audit & Soft Delete bắt buộc (đọc tên chuẩn từ DB Conventions trong JIT Packet)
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
CREATE UNIQUE INDEX uq_orders_order_number ON orders (order_number) WHERE deleted_at IS NULL;
CREATE INDEX idx_orders_supplier_id ON orders (supplier_id);
-- ROLLBACK PLAN:
-- DROP INDEX IF EXISTS idx_orders_supplier_id;
-- DROP INDEX IF EXISTS uq_orders_order_number;
-- DROP TABLE IF EXISTS orders;
```
- Tiền tệ: `NUMERIC(18,2)` (cấm `FLOAT`/`DOUBLE`/`MONEY`) · Thời gian: `TIMESTAMPTZ` (cấm `TIMESTAMP` không múi giờ) · Enum: `VARCHAR(30) + CHECK` (cấm `CREATE TYPE ... AS ENUM`) · Định danh `<= 63` bytes.

### `[RULE-02]` 6 Công Thức Zero-Downtime PostgreSQL 16 + Flyway
1. **Preamble Timeout (`LAMT1-SQL-014`):** Đặt `SET lock_timeout = '2s'; SET statement_timeout = '10s';` trước mọi `ALTER TABLE` trên bảng cũ (cấm `'0'`).
2. **`CONCURRENTLY` + Flyway `.conf` (`LAMT1-SQL-013`):** Tách file riêng 1 câu DDL (cấm `BEGIN`/`COMMIT`) kèm file sidecar `.conf` chứa `executeInTransaction=false`:
   ```sql
   -- V202612211030__idx_orders_status.sql (+ V202612211030__idx_orders_status.sql.conf)
   -- @req(REQ-ORD-002)
   CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_status ON orders (status) WHERE deleted_at IS NULL;
   -- ROLLBACK PLAN: DROP INDEX CONCURRENTLY idx_orders_status; trong migration non-tx riêng.
   ```
3. **`FOREIGN KEY` / `CHECK` 2 Pha (`008`, `015`):** V_N chạy `ALTER TABLE orders ADD CONSTRAINT fk_orders_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses (id) NOT VALID;` · V_{N+1} (file riêng) chạy `ALTER TABLE orders VALIDATE CONSTRAINT fk_orders_warehouse;`.
4. **Lock-Free `SET NOT NULL` PG 12+ (`016`):** (1) `ADD CONSTRAINT chk_nn CHECK (note IS NOT NULL) NOT VALID;` → (2) `VALIDATE CONSTRAINT chk_nn;` → (3) `ALTER COLUMN note SET NOT NULL; DROP CONSTRAINT chk_nn;`.
5. **Non-Volatile vs Volatile `DEFAULT` (`003`, `017`):** An toàn (metadata-only PG 11+): `DEFAULT 0`, `false`, `'DRAFT'`, `NOW()`. **Cấm trên bảng cũ:** `gen_random_uuid()`, `uuid_generate_v4()`, `random()`, `clock_timestamp()`, `SERIAL`/`BIGSERIAL`, `GENERATED ALWAYS AS (...) STORED`. Nới rộng `VARCHAR(n → m)` (`m > n`) an toàn.
6. **`UNIQUE` / `PK` Qua `USING INDEX` (`018`):** (1) non-tx `.conf`: `CREATE UNIQUE INDEX CONCURRENTLY uq_t_code ON t (code);` → (2) migration sau: `ALTER TABLE t ADD CONSTRAINT uq_t_code UNIQUE USING INDEX uq_t_code;`.

### `[GATE-01]` Bảng Tra Nhanh 27 Luật `LamT1SqlGuardEngine`
| Rule ID | Vi phạm bị chặn | Cách sửa chuẩn |
| --- | --- | --- |
| `001` | Tên file sai chuẩn | Đổi thành `V<YYYYMMDDHHMM>__<snake_case>.sql`. |
| `002` / `009` / `012` / `020` | `DROP`, `ALTER TYPE`, `RENAME`, `DROP NOT NULL`, `TRUNCATE CASCADE` | Expand & Contract 5 pha (MR riêng sau khi 0 consumer). |
| `003` / `017` | Volatile default / `SERIAL` / `STORED` | Thêm cột nullable trước, backfill batch, gắn constraint sau. |
| `008` / `015` / `016` / `018` | FK/CHECK thiếu `NOT VALID`, `SET NOT NULL` / `UNIQUE` trực tiếp | Áp dụng Recipe 3, 4, 6 (tách file theo pha). |
| `010` / `011` / `019` | `CHAR(n)`, `TIMESTAMP`, định danh `> 63` bytes | `VARCHAR(n)`/`TEXT`, `TIMESTAMPTZ`, rút ngắn tên. |
| `013` / `014` | `CONCURRENTLY` trong tx; thiếu/bằng `'0'` timeout | Sidecar `.conf` `executeInTransaction=false`; đặt `2s`/`10s`. |
| `DB-01`..`DB-07` | Thiếu rollback plan / 6 cột audit / `FLOAT` / `ENUM` / `WHERE deleted_at IS NULL` / index FK / có `INSERT INTO` dummy | Bổ sung theo Golden Template `[RULE-01]`; xóa dummy data. |
| `LAMT1-SQL-IGN` | `-- lamt1-sql-ignore` sai mã / thiếu lý do / không còn tác dụng | Gỡ ignore thừa hoặc ghi `<RULE_ID> -- <lý do DBA duyệt>`. |

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Sửa file migration cũ đã merge | Tạo file `V<timestamp>__*.sql` mới | Bảo toàn Flyway checksum |
| Gộp `CONCURRENTLY` chung file `CREATE TABLE` | Tách file riêng + `.conf` `executeInTransaction=false` | `LAMT1-SQL-013` (tránh crash tx) |
| Đặt `NOT VALID` & `VALIDATE` chung 1 file | Tách 2 file migration riêng biệt | `LAMT1-SQL-015` (giảm lock) |
| Chèn `INSERT INTO` dữ liệu test trong Flyway | Đặt seed test trong `src/test/resources/` | `LAMT1-SQL-DB-07` |

## 6. Output Contract & Verification Gate

### A. Artifacts & Cặp File Non-Tx
- `VYYYYMMDDHHMM__*.sql` (kèm `-- @req(...)` đầu file và `-- ROLLBACK PLAN:` cuối file) + `.conf` (nếu có `CONCURRENTLY`).
- Báo cáo JSON từ `LamT1SqlGuardEngine` (`error_count: 0`, `passed: true`) + OpenAPI TS codegen/breaking diff sạch.

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/verify_runner.py --mode pre-mr --sql-file <path-to-migration.sql>
python -m lamt1_agent_coding.cli gen-db --task <TASK-ID> --base-openapi <old-openapi.yaml>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] `LamT1SqlGuardEngine` trả `error_count: 0`, `passed: true`.
- [ ] Bảng mới đủ cột audit/soft-delete theo DB Conventions trong JIT Packet; mọi FK có index `idx_*`.
- [ ] Breaking diff OpenAPI đã được kiểm tra khi có `--base-openapi`.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Sửa thẳng file migration cũ cho đỡ nhiều file"* | **CẤM TUYỆT ĐỐI.** Phá vỡ Flyway checksum trên mọi môi trường. |
| *"Gom `CREATE INDEX CONCURRENTLY` chung file `CREATE TABLE`"* | **CẤM.** Crash transaction Flyway (`LAMT1-SQL-013`). |
| *"Chèn sẵn vài dòng `INSERT` mẫu để test cho dễ"* | **CẤM.** Dữ liệu test chỉ thuộc `src/test/resources/`. |
| *"Thêm `-- lamt1-sql-ignore` để vượt nhanh"* | **CẤM** nếu không có lý do DBA duyệt tường minh. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/postgres-zero-downtime-recipes.md` — Công thức SQL mở rộng cho migration phức tạp.
- `../gate2-planner/references/expand-contract-migration.md` — Quy trình Expand/Contract đa release.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Database` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
