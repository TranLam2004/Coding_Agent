# Chunking, File Ownership & Impact Analysis Playbook (`LamT1*`)

> **On-demand reference for `gate2-planner`.** Nạp khi lập `04-gate2-implementation-plan.json` cho task nhiều module, task `Medium`/`High`, hoặc task động đến database/interface dùng chung.

## 1. Schema Chuẩn `04-gate2-implementation-plan.json`

```json
{
  "task_id": "TASK-001",
  "approved_by": "",
  "approved_at": "",
  "risk_level": "High",
  "max_loc_per_chunk": 300,
  "forbidden_paths": [
    "backend/shared common module/**",
    "frontend/src/shared/**",
    ".github/**"
  ],
  "chunks": [
    {
      "chunk_id": "chunk-1-db",
      "domain": "database",
      "execution_order": 1,
      "parallel_group": "contract",
      "estimated_loc": 110,
      "requirement_ids": ["REQ-ORD-001", "REQ-ORD-004"],
      "allowed_files": [
        "backend/app/src/main/resources/db/migration/V202612201000__create_orders_tables.sql"
      ]
    }
  ]
}
```

- **Bắt buộc** có field `domain` thuộc đúng tập: `"database"` | `"backend"` | `"frontend"` | `"testing"` | `"fullstack-low-risk"`.
- **Cấm** đặt bất kỳ file nào thuộc `forbidden_paths` khai báo trong `permission-matrix` & `04-gate2-implementation-plan.json` (VD: shared common module BE/FE), `.github/**`, `.env*`, hoặc keystore (`.p12`/`.pfx`/`.jks`) vào `allowed_files`.
- **Không** tạo chunk DB trống khi task không có `07-db-changes.md`.

## 2. Nguyên Tắc Chia Chunk (≤ 300 Production LOC / Chunk)
1. **Ước tính dòng production thật** (không tính file auto-generated `api-types.ts`/`api-client.ts`, import thừa, hoặc test fixtures). Mục tiêu **≤ 300 LOC**; ngưỡng cứng **`permission_guard` reject > 350 LOC**.
2. **File Ownership tách biệt (Orthogonal):** Không để 2 chunk cùng sở hữu 1 file. Nếu BE và FE cùng phụ thuộc contract → đặt OpenAPI + generated TS ở Wave 1 (`execution_order: 1`), sau đó mới chạy song song Wave 2 (`execution_order: 2`).
3. **Thứ tự tách chuẩn cho feature BE lớn (> 300 LOC):**
   - `chunk-be-1-domain`: Enums + Entities + Repositories + DTOs + MapStruct Mapper.
   - `chunk-be-2-service`: Service interface + `ServiceImpl` + Unit Tests (TDD).
   - `chunk-be-3-api`: Controller + security annotations + error mappings.
4. **Thứ tự tách chuẩn cho feature FE lớn (> 300 LOC):**
   - `chunk-fe-1-data`: API wrapper + TanStack Query hooks + Zod schema + i18n `vi.json`/`en.json`.
   - `chunk-fe-2-ui`: Form/Table/Detail/List pages + Component Unit Tests.
5. **Tách riêng `chunk-test-w3` (`domain: "testing"`, `execution_order: 3`):** Chỉ chạy hậu merge trên code thật (Testcontainers `*IT` + B1 Gap-Fill + FE Screen Tests).

## 3. Phân Tích Blast-Radius Với `LamT1CodeMapEngine` & `LamT1SchemaGraph`
Trước khi chốt `allowed_files`, đọc 3 thông tin đã được bơm vào JIT Packet khi có `--repo-root`:
1. **Java/TS Interface Polymorphic Dispatch:** Khi sửa `OrderServiceImpl`, bắt buộc rà ngược lên interface `OrderService` và mọi Controller/Scheduler đang gọi đúng arity (`via_locations`).
2. **Louvain Domain Communities & Bridges:** Nếu 1 chunk chạm vào nhiều hơn 2 bounded contexts hoặc đi xuyên bridge node có `in_degree` cao → tách chunk hoặc gắn cảnh báo rủi ro `High`.
3. **`LamT1SchemaGraph` (`@Entity` ↔ PostgreSQL FK):** Khi sửa cột/constraint của 1 bảng (VD: `customers`), kiểm tra toàn bộ bảng con tham chiếu FK (`orders`) và `@Entity` liên quan để đảm bảo không vỡ query hoặc serialization.

## 4. Artifact DAG Chuẩn (`LamT1ArtifactGraph`)
```
gate1-qa → gate2-plan → contract-lock (DB nếu có + OpenAPI TS Codegen)
                              ├── [Med/High] b1-scenarios → test-fixtures
                              ├── wave2-be (chunks ≤ 300 LOC + Unit TDD)
                              └── wave2-fe (chunks ≤ 300 LOC + Component Unit)
                                           ↓
                   verify-inner → adversarial-review → wave3-qa-it → pre-mr → output-report
```
- Task **`Low` risk:** Bỏ qua `b1-scenarios`, có thể gộp BE/FE/Unit trong 1 chunk `fullstack-low-risk` nếu tổng ước tính `≤ 200` prod LOC.

## 5. Checklist Trước Khi Xin Tech Lead Duyệt Gate 2
- [ ] Mọi `REQ-XX-NNN` của task được phân bổ cho ít nhất 1 chunk code và 1 chunk test.
- [ ] Mọi chunk đều `estimated_loc <= 300` và không chồng chéo `allowed_files`.
- [ ] Thay đổi phá vỡ schema cũ đã được tách theo `references/expand-contract-migration.md`.
- [ ] Đã kiểm tra dependency mới (nếu có) có nằm trong `docs/A1-architecture/04-allowed-dependencies.json`.
