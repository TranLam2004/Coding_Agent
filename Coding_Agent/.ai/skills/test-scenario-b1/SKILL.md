---
name: test-scenario-b1
registry_key: test-scenario-b1
command: /gen-scenario
phase: wave-1
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: QA
project_agnostic: true
git_policy: human-owned
description: >-
  Ingest Tester-authored B1 test scenarios without overwriting, or draft B1
  scenarios from Acceptance Criteria, Design MD, and OpenAPI specs mapped to
  [REQ-ID] while preventing Delta-Spec scenario loss. Use in Wave 1 for
  Medium/High risk tasks. Not required for Low risk tasks.
---

# Skill: Test Scenario Assistant (B1 — `/gen-scenario`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Nhập (read-only) hoặc soạn nháp bộ kịch bản kiểm thử B1 phủ đủ 5 nhóm ERP, Delta-Spec và mapping `[REQ-XX-NNN]` trước khi sinh fixture/integration test.
- **Dùng khi:** Wave 1 cho task **`Medium`/`High`** risk.
- **Không dùng khi:** Task `Low` risk (`b1_required: false`, orchestrator tự bỏ qua).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Ở chế độ `ingest` tuyệt đối **không ghi đè** `09-b1-test-scenarios.md` của Tester; ở chế độ `draft` chỉ xuất nháp vào `.ai/workspace/<TASK-ID>/b1-test-scenarios.md` và dừng chờ QA ký duyệt; cấm đọc source code chi tiết hoặc migration rules.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Business glossary, REQ-ID rules, Test guideline | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `01-design-spec.md`, `02-acceptance-criteria.md`, `03-gate1-qa-resolved.md`, `05-api-spec-openapi.yaml`, `06-ui-spec.md` | Task workspace inputs | **Bắt buộc** |
| `09-b1-test-scenarios.md` (chọn `ingest` nếu tồn tại, `draft` nếu chưa có) | Task workspace inputs | Tùy chọn |
| Migration rules (`03-migration-rules.md`) & production source code | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu phát hiện AC mơ hồ/mâu thuẫn chưa có trong Q&A Gate 1 → ghi mục **"Cần xác nhận"**, báo **`NEEDS_CONTEXT`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** `python .ai/scripts/context_compiler.py --skill test-scenario-b1 --task <TASK-ID>`.
2. **Xác định chế độ (`auto` / `ingest` / `draft`):** Có `09-b1-test-scenarios.md` → `INGEST_AND_VALIDATE` (read-only); chưa có → `DRAFT_B1`.
3. **Kiểm tra Delta-Spec (`[RULE-02]`):** Bảo toàn 100% scenario nền trên `MODIFIED` và sinh **Inverted Check** cho `REMOVED`.
4. **Rà soát / Sinh đủ 5 nhóm ERP (`[RULE-03]`)** qua cửa khẩu *Name-the-Break* + *Hand-Derived Literals* (`[RULE-01]`).
5. **Cổng quyết định (`[GATE-01]`):** `draft` → đặt `state.json = AWAITING_B1_APPROVAL` chờ QA duyệt (**chặn `/gen-fixture`**), báo `DONE`; `ingest` → xuất bảng phủ `REQ-ID → TC-ID` + danh sách gap, báo `DONE` / `DONE_WITH_CONCERNS`.

```text
[JIT Packet] ─┬─ B1 exists ──> [INGEST (Read-Only)] -> [Coverage & Gap Report] -> DONE / CONCERNS
              └─ no B1 ──────> [DRAFT 5-Cat + Delta] -> [AWAITING_B1_APPROVAL] -> Wait QA Sign-off
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Name-the-Break, Hand-Derived Literals & No Change Detectors
- **Name-the-Break:** Chỉ rõ lỗi production cụ thể sẽ bị bắt (quên check `creator != approver`, quên `deleted_at IS NULL`, quên `HALF_UP`, bỏ sót `@Version`). Cấm mô tả mơ hồ (*"hoạt động đúng"*).
- **Hand-Derived Literals:** Tự tính độc lập — VD: `qty=3 × unitPrice=125000.50 = 375001.50` + `10% VAT (37500.15)` = **`412501.65`** (`HALF_UP`).
- **No Change Detectors:** Kiểm hành vi phụ thuộc thay vì hằng số nội bộ (*"gửi 101 dòng hàng bị từ chối HTTP `400`"*).

### `[RULE-02]` Delta-Spec Alignment (`MODIFIED` / `REMOVED`)
```markdown
# Ví dụ giữ đủ scenario khi requirement chuyển sang MODIFIED (`REQ-ORD-004`):
- [KEPT]   TC-ORD-05: Manager có `ORDER_APPROVE` duyệt đơn `SUBMITTED` -> `200 APPROVED` + audit log
- [KEPT]   TC-ORD-06: Creator tự duyệt đơn của mình -> `403 ERR_FORBIDDEN`
- [ADDED]  TC-ORD-09: Duyệt với `version` cũ -> `409 ERR_OPTIMISTIC_LOCK`
# Ví dụ Inverted Verification khi requirement bị REMOVED:
- [INVERT] TC-ORD-15: Gọi endpoint cũ `/api/v1/orders/export-csv` -> `404` / `410`
```

### `[RULE-03]` 5-Category Enterprise ERP B1 Matrix
| # | Nhóm kịch bản | Điểm kiểm tra bắt buộc |
| :---: | --- | --- |
| 1 | **Happy Path & State Transitions** | Luồng chuẩn (`DRAFT → SUBMITTED → APPROVED`), `@AuditLog`, tăng `@Version`. |
| 2 | **Boundary & Precision** | `0`, âm, rỗng/whitespace, `maxLength`, `minItems=1`/`maxItems=100`, `.005` `HALF_UP`, biên UTC. |
| 3 | **Negative & Security** | `400`, `401`, `403` (self-approval / IDOR), `404`, `409` (`@Version`), `422` (invalid state). |
| 4 | **Soft-Delete & Native-Query** | `deleted_at IS NOT NULL` bị loại khỏi GET/list & `nativeQuery=true`; tái sử dụng partial unique key. |
| 5 | **Frontend UX, WCAG 2.2 AA & i18n** | 4 UX states, double-submit guard, `vi.json`/`en.json` parity, `aria-label`, `role="alert"`. |

### `[GATE-01]` Tiêu Chí Nghiệm Thu Trước `/gen-fixture`
- [ ] 100% `REQ-XX-NNN` có `>= 1` Happy + `>= 1` Negative/Boundary với expected literal cụ thể.
- [ ] 100% `MODIFIED` giữ nguyên scenario nền; 100% `REMOVED` có **Inverted Check**.
- [ ] Có case Soft-Delete Isolation (kể cả `nativeQuery`), Security/RBAC/IDOR và Concurrency (`@Version`).

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Ghi đè file B1 của Tester ở chế độ `ingest` | Chỉ đọc và xuất Gap Report riêng | Bảo toàn kịch bản QA |
| Mỗi REQ chỉ viết 1 happy path | Tối thiểu 1 Happy + 1 Negative/Boundary | `[GATE-01]` coverage |
| Expected mơ hồ *"xử lý hợp lý"* | Ghi HTTP status, `ErrorCode` & literal chính xác | Hand-Derived Literals |
| Bỏ qua chờ QA duyệt bản nháp B1 | Dừng đúng tại `AWAITING_B1_APPROVAL` | Hard Gate |

## 6. Output Contract & Verification Gate

### A. Artifacts & Bảng Mẫu B1 / Gap Report
| Scenario ID | REQ-ID | Layer | Category | Precondition & Input | Expected Exact Output/Status | Bug Caught |
| --- | --- | :---: | :---: | --- | --- | --- |
| `TC-ORD-01` | `[REQ-ORD-001]` | BE+IT | Happy | Supplier `ACTIVE`, 2 items (`qty=3, price=125000.50`, VAT 10%) | `201`, `DRAFT`, `totalAmount=412501.65` | Sai VAT / `HALF_UP` |
| `TC-ORD-04` | `[REQ-ORD-001]` | BE+IT | Boundary | Supplier `ACTIVE`, `101` line items | `400`, `ERR_VALIDATION` | Thiếu chặn `maxItems=100` |
| `TC-ORD-06` | `[REQ-ORD-003]` | BE+IT | Negative/Sec | `creator=u1` gọi `POST /approve` đơn `SUBMITTED` | `403`, `ERR_FORBIDDEN` | Lọt self-approval |
| `TC-ORD-08` | `[REQ-ORD-003]` | BE+IT | Security/IDOR | User `tenant-A` gọi `GET /{id}` của `tenant-B` | `404`/`403` | Thiếu tenant predicate |
| `TC-ORD-09` | `[REQ-ORD-005]` | IT | Concurrency | DB `version=1`, gửi `version=0` | `409`, `ERR_OPTIMISTIC_LOCK` | Ghi đè mất cập nhật |
| `TC-ORD-11` | `[REQ-ORD-006]` | IT | Soft-Delete | Đơn `ORD-01` xóa mềm → list + `nativeQuery` + tạo lại | Ẩn cũ; tạo mới `201` | Thiếu `deleted_at IS NULL` |
| `TC-ORD-14` | `[REQ-ORD-002]` | FE | UX/WCAG/i18n | Double-click Submit khi form rỗng | Disabled khi `isPending`; `role="alert"` | Double-submit / thiếu ARIA |
| `TC-ORD-15` | `[REQ-ORD-999]` | IT | Inverted | `GET /api/v1/orders/export-csv` | `404` / `410` | Lọt endpoint đã `REMOVED` |

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python -m lamt1_agent_coding.cli gen-scenario --task <TASK-ID> --mode auto
python -m lamt1_agent_coding.cli gen-scenario --task <TASK-ID> --mode ingest
python -m lamt1_agent_coding.cli gen-scenario --task <TASK-ID> --mode draft
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Artifact `.ai/workspace/<TASK-ID>/b1-test-scenarios.md` (draft) hoặc B1 Coverage Gap Report (ingest).
- [ ] Không ghi đè file gốc của QA; thỏa mãn `[GATE-01]`.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Sửa thẳng vào file B1 của Tester cho đẹp"* | **CẤM TUYỆT ĐỐI.** Chế độ `ingest` chỉ đọc và báo gap. |
| *"Mỗi REQ viết 1 happy path là đủ rồi"* | **CẤM.** Bắt buộc ≥ 1 Happy + ≥ 1 Negative/Boundary. |
| *"Xóa bớt scenario cũ của yêu cầu `MODIFIED`"* | **CẤM.** Giữ nguyên 100% scenario nền còn hiệu lực. |
| *"Bỏ qua chờ QA duyệt bản nháp B1"* | **CẤM.** Dừng đúng tại `AWAITING_B1_APPROVAL`. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `../test-generator/references/writing-good-tests.md` — Nguyên lý *Name the Break* & *Hand-Derived Literals*.
- `../gate1-qa-analyzer/references/delta-spec-format.md` — Quy tắc Delta-Spec `MODIFIED`/`REMOVED`.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `QA` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
