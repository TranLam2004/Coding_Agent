---
name: gate1-qa-analyzer
registry_key: gate1-qa-analyzer
command: /qa
phase: phase-1a
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Architecture
project_agnostic: true
git_policy: human-owned
description: >-
  Analyze Design Markdown, Acceptance Criteria, OpenAPI and UI Specs/Wireframes
  using Socratic gap questioning and structured Delta-Specs
  (ADDED/MODIFIED/REMOVED/RENAMED) to uncover ambiguities, missing edge cases,
  or contradictions and emit Gate 1 'Cần xác nhận' questions. Use at Phase 1A
  before planning. Do NOT read production source code or write code.
---

# Skill: Gate 1 — QA & Delta-Spec Analyzer (`/qa`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Rà soát chéo toàn bộ đặc tả nghiệp vụ/API/UI bằng chất vấn Socratic và xác thực Delta-Spec trước khi lập kế hoạch kỹ thuật.
- **Dùng khi:** Bắt đầu task mới ở Phase 1A (`Medium`/`High`, hoặc task `Low` khi bật `--strict`).
- **Không dùng khi:** Đã có `03-gate1-qa-resolved.md` chốt đủ hoặc khi chạy Fast-Path `/patch`.
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ tạo `gate1-qa.md` và cập nhật `state.json`. Tuyệt đối không sửa đặc tả gốc, không tự quyết định default nghiệp vụ, không đọc source code hay guideline BE/FE/Test.
- **Human-Owned Git:** Tuyệt đối không chạy bất kỳ lệnh ghi Git nào (`git commit`, `git push`, `git merge`, `git rebase`, `git worktree add`).

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Architecture overview, Design reading guideline, Business glossary, REQ-ID rules, Stop-and-ask rules | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `01-design-spec.md`, `02-acceptance-criteria.md`, `05-api-spec-openapi.yaml`, `06-ui-spec.md` | Task workspace inputs | **Bắt buộc** |
| Wireframe images (multimodal) / `--base-spec <baseline.md>` | Task workspace attachments / CLI flag | Tùy chọn |
| BE/FE Coding Guidelines, Test Guideline, production source code | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Thiếu đầu vào **Bắt buộc** hoặc phát hiện mâu thuẫn chưa chốt → **DỪNG NGAY**, lưu `state.json = PAUSED_FOR_CONFIRMATION`, báo **`NEEDS_CONTEXT`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:**
   ```powershell
   python .ai/scripts/context_compiler.py --skill gate1-qa-analyzer --task <TASK-ID>
   ```
2. **Xác thực Brownfield Delta-Spec (`[RULE-03]`):** Khi có spec nền, chạy `python -m lamt1_agent_coding.cli qa --task <TASK-ID> --base-spec <baseline.md>` để `LamT1SpecEngine` kiểm tra thứ tự `RENAMED → REMOVED → MODIFIED → ADDED`. Gặp lỗi → dừng đưa vào `gate1-qa.md`.
3. **Đối chiếu chéo 4 nguồn sự thật theo từng `REQ-XX-NNN`:** `01-design-spec.md` ↔ `02-acceptance-criteria.md` ↔ `05-api-spec-openapi.yaml` ↔ `06-ui-spec.md` (+ Wireframe). Bắt mọi lệch tên trường, kiểu dữ liệu, bắt buộc/tùy chọn, độ dài, enum, `ErrorCode`, và quyền truy cập.
4. **Thực thi Phản biện Socratic 5 bước (`[RULE-01]`) + 7 trục rủi ro + STRIDE (`[RULE-02]`).**
5. **Cổng quyết định (`[GATE-01]`):**
   - *≥ 1 câu hỏi chặn:* Xuất `gate1-qa.md`, lưu `state.json = PAUSED_FOR_CONFIRMATION`, báo **`NEEDS_CONTEXT`**.
   - *0 câu hỏi chặn (hoặc đã có `03-gate1-qa-resolved.md` chốt đủ):* Đánh dấu Gate 1 PASS, báo **`DONE`**.

```text
[JIT Packet] -> [Delta-Spec Validate] -> [Cross-Check 4 Docs] -> [5-Step Socratic + 7 Axes + STRIDE]
                                                                        │
                        ┌── có câu hỏi chặn ──┐                        └── 0 câu hỏi chặn ──┐
                        ▼                                                                   ▼
         Xuất gate1-qa.md + PAUSED_FOR_CONFIRMATION                            Đánh dấu Gate 1 PASS
             Worker Status: NEEDS_CONTEXT                                       Worker Status: DONE
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Quy Trình Phản Biện Socratic 5 Bước
1. **Liệt kê giả định ẩn:** Đánh dấu mọi câu mơ hồ (*"tùy trường hợp"*, *"xử lý hợp lý"*, *"theo chuẩn chung"*, *"tự động cập nhật"*). Tối đa **5 câu hỏi ưu tiên cao nhất** mỗi lượt.
2. **Kiểm tra giả định ngầm:** Đối chiếu từng giả định với `business-glossary` và `stop-and-ask-rules`.
3. **Làm rõ điều kiện biên:** `0`, âm, rỗng/whitespace, `min`/`max`, timezone UTC vs địa phương, làm tròn tiền tệ, `@Version`.
4. **Truy vết lạm dụng & thất bại:** Request lặp, tự duyệt, IDOR, vượt giới hạn phân trang.
5. **Tổng hợp & xác nhận:** Mỗi câu hỏi phải nêu rõ **2 phương án A vs B** với tác động khác nhau. Cần BA/Tech Lead/DBA chốt → **không tự đặt default**.

### `[RULE-02]` 7-Axis Ambiguity Checklist & STRIDE Abuse Cases

| # | Trục kiểm tra | Câu hỏi Socratic cốt lõi |
| :---: | --- | --- |
| 1 | **Validation & Biên** | Giá trị `0`, âm, rỗng, whitespace, `maxLength`, `min=1`/`max=100` dòng hàng, Unicode/emoji xử lý ra sao? |
| 2 | **HTTP & `ErrorCode`** | Mỗi rule fail trả HTTP code nào (`400`/`401`/`403`/`404`/`409`/`422`) và mã `ErrorCode` cụ thể? Fail-fast hay gom lỗi? |
| 3 | **RBAC & State Machine** | Scope nào (`ORDER_READ`/`WRITE`/`APPROVE`) được phép? Có cấm creator tự duyệt (`403`)? Ma trận `DRAFT → SUBMITTED → APPROVED`? |
| 4 | **Tiền tệ & Thời gian (UTC)** | `BigDecimal` `HALF_UP` theo dòng hay tổng? Scale `2`? Ngày so sánh theo `TIMESTAMPTZ` UTC hay múi giờ doanh nghiệp? |
| 5 | **Đồng thời & Idempotency** | Optimistic Locking `@Version` (`409`) cho mọi update/approve/cancel? Sinh mã (`ORD-YYYYMM-NNNN`) an toàn đồng thời & reset tháng? |
| 6 | **Soft-Delete & FK** | Loại `deleted_at IS NULL` khỏi list/unique/dropdown? Xử lý ra sao khi bản ghi cha chuyển `INACTIVE`? |
| 7 | **Khớp UI ↔ API ↔ DB** | Đủ mọi field/nút bấm giữa Wireframe, OpenAPI & DB changes? Empty/loading/error state & key i18n `vi`/`en` rõ chưa? |

- [ ] **Spoofing / Auth:** Endpoint gắn `security: [{ bearerAuth: ["SCOPE"] }]`, không lọt anonymous ngoài ý muốn.
- [ ] **Tampering / Mass Assignment:** Request không nhận trường hệ thống (`status`, `approvedBy`, `totalAmount`, `createdBy`).
- [ ] **Repudiation / Audit:** Thao tác nhạy cảm (duyệt, hủy, đổi giá) yêu cầu `@AuditLog` và `cancelReason` bắt buộc.
- [ ] **Info Disclosure / DoS / IDOR:** Không lộ dữ liệu tenant khác/stacktrace; list API ép `size <= 100`; chặn đổi `{id}` ở tầng Service.

### `[RULE-03]` Brownfield Delta-Spec Format (`LamT1SpecEngine`)
Thứ tự hợp nhất deterministic: **`RENAMED` → `REMOVED` → `MODIFIED` → `ADDED`**.

```markdown
## RENAMED Requirements
- FROM: Legacy Draft Cancel
- TO: Order Cancellation Flow

## REMOVED Requirements
### Requirement: Legacy CSV Export
- **Lý do gỡ:** Thay bằng API xuất Excel bất đồng bộ từ Q1/2026.
- **Dấu hiệu cần kiểm tra ngược:** `/api/v1/orders/export-csv`, `exportLegacyCsv`

## MODIFIED Requirements
### Requirement: Order Approval (`REQ-ORD-004`)
#### Scenario: Manager approves submitted order
- Khi user có quyền `ORDER_APPROVE` gọi approve trên đơn `SUBMITTED`, trạng thái chuyển `APPROVED` và ghi `@AuditLog`.
#### Scenario: Creator cannot self-approve
- Khi `approvedBy == createdBy`, trả HTTP `403` (`ERR_FORBIDDEN`).

## ADDED Requirements
### Requirement: Optimistic Locking (`REQ-ORD-007`)
#### Scenario: Stale version rejected
- Khi `request.version != entity.version`, trả HTTP `409` (`ERR_OPTIMISTIC_LOCK`).
```

| Lỗi `LamT1SpecEngine` | Nguyên nhân | Cách sửa đúng |
| --- | --- | --- |
| `SCENARIO_LOSS_DETECTED` | `MODIFIED` bỏ quên scenario cũ | Chép nguyên mọi `#### Scenario:` cũ còn hiệu lực (hoặc BA xác nhận gỡ). |
| `MODIFIED_NOT_FOUND` | Sai chính tả tiêu đề hoặc thiếu `RENAMED` | Kiểm tra tiêu đề gốc baseline hoặc thêm mục `RENAMED`. |
| `ADDED_ALREADY_EXISTS` | Yêu cầu đã có trong baseline | Chuyển mục từ `ADDED` sang `MODIFIED`. |
| `DELTA_COLLISION` | 1 requirement xuất hiện ở 2 section | Giữ đúng 1 thao tác duy nhất mỗi requirement. |

### `[GATE-01]` Hard Gate Chốt Đặc Tả
- PASS khi **0** câu hỏi `OPEN` chặn, Delta-Spec hợp lệ (`delta_validation.passed == true`), và đủ 4 nguồn sự thật đã đối chiếu.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Tự đặt giá trị default nghiệp vụ khi spec mơ hồ | Ghi `[Q-NN]` kèm 2 phương án A/B vào `gate1-qa.md` | Stop-and-ask rules / Gate 1 |
| Bỏ rơi scenario cũ khi sửa `MODIFIED` | Giữ nguyên 100% `#### Scenario:` nền còn hiệu lực | `LamT1SpecEngine` (`SCENARIO_LOSS_DETECTED`) |
| Đọc thêm code nguồn BE/FE cho chắc nghiệp vụ | Chỉ đọc docs Gate 1 trong JIT Context Packet | Zero Context Bleed (`blocked_docs`) |
| Gửi 15 câu hỏi vụn không nêu tác động | Gom tối đa 5 câu ưu tiên cao nhất kèm tác động A vs B | Hiệu quả chốt yêu cầu với BA |

## 6. Output Contract & Verification Gate

### A. Artifacts & Schema Đầu Ra
- **File đầu ra:** `.ai/workspace/<TASK-ID>/gate1-qa.md` + cập nhật `state.json` (`PAUSED_FOR_CONFIRMATION` nếu còn câu hỏi chặn).
```markdown
# Gate 1 — Danh Sách Điểm Cần Xác Nhận (`<TASK-ID>`)
- **Risk Level:** `High | Medium | Low` | **Tổng số câu hỏi chặn:** `<N>`
- **Delta-Spec Summary:** `ADDED: X | MODIFIED: Y | REMOVED: Z | RENAMED: W`
- **Token cần kiểm tra ngược (REMOVED):** `<route/symbol list hoặc "Không có">`

### [Q-01] <Tóm tắt ngắn vấn đề>
- **Trục rủi ro:** Validation & Biên | Tiền tệ & UTC | RBAC & State | Concurrency | Soft-Delete | UI/API/DB | STRIDE
- **Nguồn phát hiện:** `01-design-spec.md#REQ-ORD-001` vs `05-api-spec-openapi.yaml`
- **Điểm chưa rõ / Tác động nếu đoán sai:** <...>
- **Phương án đề xuất:** A: <...> | B: <...>
- **Người cần chốt:** BA / Tech Lead / DBA | **Trạng thái:** `OPEN`

### Proposed Defaults (Chỉ áp dụng khi BA xác nhận) & STRIDE Abuse Risks
- `<Không có — hoặc liệt kê chi tiết kèm REQ-ID>`
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python -m lamt1_agent_coding.cli qa --task <TASK-ID> --base-spec <path-to-baseline-spec.md>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Mọi `REQ-XX-NNN` đã đối chiếu xuyên suốt 4 tài liệu + STRIDE abuse cases.
- [ ] Delta-Spec pass `LamT1SpecEngine` (không mất scenario, ghi rõ token `REMOVED`).
- [ ] Không tự suy diễn bất kỳ default nghiệp vụ nào chưa được xác nhận.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Điểm này nhỏ, tự chọn default cho nhanh"* | **CẤM.** Ghi `[Q-NN]` vào `gate1-qa.md` và dừng ở `PAUSED_FOR_CONFIRMATION`. |
| *"Sửa yêu cầu cũ nên bỏ bớt scenario cũ cho gọn"* | **CẤM.** `LamT1SpecEngine` chặn cứng `SCENARIO_LOSS_DETECTED`. |
| *"Chưa thấy spec nói, để vào BE code đoán sau"* | **CẤM.** Sai lệch ở Gate 1 gây làm lại cả DB, BE, FE và Test. |
| *"Câu hỏi này BA tự hiểu, không cần nêu tác động"* | **CẤM.** Nêu rõ rủi ro & 2 phương án A/B để BA chốt dứt khoát 1 lần. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/socratic-gap-checklist.md` — Checklist mở rộng cho task `Medium`/`High` & template đầy đủ.
- `references/delta-spec-format.md` — Đặc tả chi tiết & bảng lỗi `LamT1SpecEngine`.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Architecture` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
