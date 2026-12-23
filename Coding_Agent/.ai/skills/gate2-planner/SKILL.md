---
name: gate2-planner
registry_key: gate2-planner
command: /plan
phase: phase-1b
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Architecture
project_agnostic: true
git_policy: human-owned
description: >-
  Create a Gate 2 Implementation Plan (04-gate2-implementation-plan.json)
  splitting work into orthogonal chunks (<=300 prod LOC each) with explicit
  domain, allowed_files, execution waves, and Expand/Contract phases using
  LamT1CodeMapEngine and LamT1SchemaGraph. Use at Phase 1B after Gate 1.
---

# Skill: Gate 2 — Architect & Implementation Planner (`/plan`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Chuyển đặc tả đã chốt tại Gate 1 thành kế hoạch chia chunk trực giao (`<= 300` prod LOC/chunk), khóa `allowed_files` và lập lộ trình migration an toàn trước khi sinh code.
- **Dùng khi:** Sau khi Gate 1 PASS (hoặc đã có `03-gate1-qa-resolved.md`).
- **Không dùng khi:** Task `Medium`/`High` còn câu hỏi `OPEN` ở Gate 1, hoặc khi đang chạy Fast-Path `/patch`.
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Cấm đưa bất kỳ path nào thuộc `forbidden_paths` (shared BE/FE common modules, `.github/**`, `.env*`, keystores `.p12`/`.pfx`/`.jks`) vào `allowed_files`; không đọc golden sample BE hay test-data convention.
- **Human-Owned Git:** Chỉ xuất kế hoạch JSON; tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Architecture overview, folder structure, tech stack versions, Common API/release notes, FE shared components, current schema SQL, DoD, permission matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `01-design-spec.md`, `02-acceptance-criteria.md`, `03-gate1-qa-resolved.md`, `05-api-spec-openapi.yaml`, `06-ui-spec.md`, `07-db-changes.md` | Task workspace inputs | **Bắt buộc** |
| `LamT1CodeMapEngine` + `LamT1SchemaGraph` + `human-edits.lock.json` | `--repo-root` & Workspace | Tùy chọn |
| Golden sample BE & test-data convention | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu còn câu hỏi `OPEN` từ Gate 1 hoặc dependency mới nằm ngoài whitelist → **DỪNG NGAY**, báo **`NEEDS_CONTEXT`** hoặc **`BLOCKED`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:**
   ```powershell
   python .ai/scripts/context_compiler.py --skill gate2-planner --task <TASK-ID> [--repo-root <repo>]
   ```
2. **Phân tích Blast-Radius & `StackManifest` (`[RULE-02]`):** Đối chiếu `StackManifest`, `LamT1CodeMapEngine` (Java Interface Dispatch, 2-hop `via_locations`, Louvain communities), `LamT1SchemaGraph` (`@Entity` ↔ FK), và `human-edits.lock.json`.
3. **Chọn chiến lược Migration (`[RULE-03]`):** Chỉ thêm bảng/cột nullable/index → 1 chunk Wave 1; đổi tên/xóa/đổi kiểu cột trên bảng cũ → bắt buộc đa pha **Expand → Contract**.
4. **Chia chunk theo 2-Wave DAG (`[RULE-01]`):** Khóa Wave 1 (`database` + OpenAPI TS codegen), tách Wave 2 song song (`backend` / `frontend`, mỗi chunk `<= 300` prod LOC), và Wave 3 (`testing`).
5. **Kiểm tra dependency mới:** Xác nhận 100% thư viện dự kiến nằm trong dependency whitelist của dự án (`allowed-dependencies.json`).
6. **Cổng duyệt người (`[GATE-01]`):** Xuất `04-gate2-implementation-plan.json`, đặt `state.json = AWAITING_PLAN_APPROVAL`, kết thúc với **`DONE`**.

```text
gate1-qa → gate2-plan → contract-lock (DB nếu có + OpenAPI TS Codegen)
                              ├── [Med/High] b1-scenarios → test-fixtures
                              ├── wave2-be (chunks ≤ 300 LOC + Unit TDD)
                              └── wave2-fe (chunks ≤ 300 LOC + Component Unit)
                                           ↓
                   verify-inner → adversarial-review → wave3-qa-it → pre-mr → output-report
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Domain-Based Chunking & File Ownership (`<= 300` Prod LOC)
- **Không tính auto-generated `api-types.ts`/`api-client.ts`, import thừa, hoặc test fixtures**; hard cap `permission_guard` là `350` LOC.
- **Feature BE lớn (> 300 prod LOC):** `chunk-be-1-domain` (Enums/Entities/Repos/DTOs/Mapper) · `chunk-be-2-service` (Service/Impl + Unit TDD) · `chunk-be-3-api` (Controller + `@PreAuthorize` + error mapping).
- **Feature FE lớn (> 300 prod LOC):** `chunk-fe-1-data` (API wrapper/Query hooks/Zod/i18n `vi.json`/`en.json`) · `chunk-fe-2-ui` (Pages/Forms/Tables + Component Unit Tests).
- **Task `Low` risk:** Có thể bỏ qua `b1-scenarios` và gộp 1 chunk `domain: "fullstack-low-risk"` nếu tổng `<= 200` prod LOC.
- **Wave 3 Testing:** `chunk-test-w3` (`domain: "testing"`, `execution_order: 3`) — chỉ chạy hậu merge trên code thật.
- **0 file trùng giữa 2 chunk;** `backend` và `frontend` tuyệt đối không chia sẻ file.

### `[RULE-02]` Blast-Radius Analysis (`LamT1CodeMapEngine` & `LamT1SchemaGraph`)
- [ ] **Interface Polymorphic Dispatch:** Sửa `OrderServiceImpl` → rà ngược lên `OrderService` và mọi Controller/Scheduler đang gọi đúng arity (`via_locations`).
- [ ] **Louvain Communities & Bridges:** Chạm `> 2` bounded contexts hoặc xuyên bridge node `in_degree` cao → tách chunk hoặc gắn `risk_level: "High"`.
- [ ] **`LamT1SchemaGraph` (`@Entity` ↔ FK):** Sửa cột/constraint bảng cha (`customers`) → rà toàn bộ bảng con (`orders`) và `@Entity` liên quan.

### `[RULE-03]` Zero-Downtime Expand → Contract (5 Pha Bắt Buộc)
Trong rolling deploy, pod cũ (**v1**) và pod mới (**v2**) **luôn chạy song song**. Đổi tên cột hoặc `DROP COLUMN` trong 1 release gây outage ngay lập tức (`column does not exist`).

```text
[1. EXPAND]  ──→  [2. DUAL-WRITE]  ──→  [3. BACKFILL]  ──→  [4. SWITCH READS]  ──→  [5. CONTRACT]
Thêm cột mới      App ghi cả cũ+mới    Cập nhật theo lô     Đọc từ cột mới,        Dừng ghi cũ, sau đó
(nullable)        trên mọi INSERT/UPD   nhỏ (tránh lock)    vẫn ghi cả 2 cột       DROP cột cũ ở MR riêng
```

- **Ví dụ `supplier_code` → `vendor_code` trên `orders`:**
  1. **Expand:** `ALTER TABLE orders ADD COLUMN vendor_code VARCHAR(32);` (nullable, metadata-only PG 11+).
  2. **Dual-Write:** `OrderEntity` giữ cả 2 cột; Service ghi đồng thời trên mọi `INSERT`/`UPDATE`.
  3. **Backfill:** Batch `WHERE vendor_code IS NULL` theo lô `1,000–5,000` dòng/tx (tránh phình WAL).
  4. **Switch Reads + Bake:** Đọc `vendor_code` (fallback `COALESCE(vendor_code, supplier_code)`), giữ dual-write để rollback code tức thì.
  5. **Contract (MR riêng sau khi 0 consumer đọc cũ):** Kiểm chứng bằng `find_referencing_symbols` + query log, sau đó `DROP COLUMN` kèm duyệt DBA + `-- lamt1-allow-destructive` + `-- ROLLBACK PLAN:`.
- **Di chuyển API/Service:** Strangler Pattern (`0% → 10% → 50% → 100%`) · Adapter Pattern · Feature Flag Cutover · OpenAPI `deprecated: true` trước khi xóa (`LamT1ContractEngine`).

### `[GATE-01]` Checklist Phê Duyệt Kế Hoạch
- [ ] `domain` thuộc đúng tập: `"database"` | `"backend"` | `"frontend"` | `"testing"` | `"fullstack-low-risk"`.
- [ ] 100% `REQ-XX-NNN` phân bổ vào `>= 1` chunk code và `>= 1` chunk test.
- [ ] 0 path trùng lặp và 0 path thuộc `forbidden_paths`.
- [ ] Thay đổi phá vỡ schema đã tách đa pha Expand/Contract; không tạo chunk DB trống khi thiếu `07-db-changes.md`.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Gộp BE thành 1 chunk 650 prod LOC | Tách `domain` / `service` / `api` `<= 300` LOC | `permission_guard` reject `> 350` LOC |
| Đổi tên/xóa cột DB trong 1 migration | Chia 5 pha Expand → Dual-Write → Backfill → Switch → Contract | Chống sập pod v1 khi rolling deploy |
| Backfill 1 câu `UPDATE` toàn bảng | Chạy batch `1,000–5,000` dòng ngoài hot path | Tránh lock dài & phình WAL |
| Đưa shared common module vào `allowed_files` | Ghi đề xuất cho Framework Team & báo `BLOCKED` | `forbidden_paths` hard block |

## 6. Output Contract & Verification Gate

### A. Artifacts & Schema `04-gate2-implementation-plan.json`
```json
{
  "task_id": "TASK-001",
  "approved_by": "",
  "approved_at": "",
  "risk_level": "High",
  "max_loc_per_chunk": 300,
  "forbidden_paths": ["<shared-be-common-glob>", "<shared-fe-common-glob>", ".github/**"],
  "chunks": [
    {
      "chunk_id": "chunk-1-db",
      "domain": "database",
      "execution_order": 1,
      "parallel_group": "contract",
      "depends_on": [],
      "estimated_loc": 110,
      "risk_level": "High",
      "requirement_ids": ["REQ-ORD-001", "REQ-ORD-004"],
      "verification_cmd": "python .ai/scripts/verify_runner.py --mode pre-mr --sql-file <migration.sql>",
      "allowed_files": ["backend/app/src/main/resources/db/migration/V202612201000__create_orders_tables.sql"]
    }
  ]
}
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python -m lamt1_agent_coding.cli plan --task <TASK-ID> --max-loc 300
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Bảng tóm tắt chunks (ID, domain, LOC, wave, `depends_on`) + `via_locations` bị ảnh hưởng.
- [ ] Ghi chú đa pha Expand/Contract (nếu có) và xác nhận dependency hợp lệ whitelist.
- [ ] Đặt `state.json = AWAITING_PLAN_APPROVAL` chờ Tech Lead duyệt trước Wave 1/2.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Gộp hết BE vào 1 chunk 650 dòng cho tiện"* | **CẤM.** Tách chunk `<= 300` prod LOC theo domain. |
| *"Đổi tên cột DB thẳng trong 1 migration"* | **CẤM.** Bắt buộc Expand/Contract 5 pha. |
| *"Không đổi DB nhưng vẫn tạo chunk DB trống"* | **CẤM.** Bỏ qua chunk DB nếu không có `07-db-changes.md`. |
| *"Bỏ qua chờ Tech Lead duyệt, chạy code luôn"* | **CẤM.** Dừng đúng tại `AWAITING_PLAN_APPROVAL`. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/chunking-and-impact-playbook.md` — Hướng dẫn chi tiết phân tích `LamT1CodeMapEngine` & `LamT1SchemaGraph`.
- `references/expand-contract-migration.md` — Playbook mở rộng cho di chuyển schema/API zero-downtime.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Architecture` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
