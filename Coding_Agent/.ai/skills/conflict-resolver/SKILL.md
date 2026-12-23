---
name: conflict-resolver
registry_key: conflict-resolver
command: internal
phase: on-demand
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Platform
project_agnostic: true
git_policy: human-owned
description: >-
  Resolve semantic 3-way Git merge conflicts outside Human-Edit Lock regions
  under Human-Owned Git when integrating parallel BE/FE changes. Escalate
  immediately if any conflict touches a locked human-edited symbol or fails
  post-merge verification. Do NOT run git commit or git merge commands.
---

# Skill: Semantic Conflict Resolver (`internal`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Hợp nhất ngữ nghĩa các hunk conflict 3-way bên ngoài vùng khóa `human-edits.lock.json`, bảo toàn đủ invariants/REQ-ID của cả hai nhánh và xác minh sạch bằng `verify_runner.py`.
- **Dùng khi:** Working tree chứa conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) sau khi Dev khởi tạo merge theo kế hoạch từ `merge_queue.py --plan-only`.
- **Không dùng khi:** Không có conflict markers, hoặc lỗi là bug runtime thông thường (`patch-fixer`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ đọc `architecture-overview`, `permission-matrix`, `04-gate2-implementation-plan.json`, `human-edits.lock.json`, và đúng các file bị conflict; cấm đọc `test-data-convention`.
- **Human-Owned Git:** AI **CHỈ** sửa nội dung file conflict ngoài vùng khóa; cấm tuyệt đối chạy `git commit`, `git push`, `git merge`, `git merge --continue`, `git merge --abort`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Architecture overview, Permission Matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `04-gate2-implementation-plan.json`, `08-current-source-context.md`, files có conflict markers | Task workspace / Repo | **Bắt buộc** |
| `human-edits.lock.json` (bắt buộc kiểm trước khi chạm bất kỳ file nào) | Task workspace | **Bắt buộc** |
| `03-test-data-convention.md` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu **bất kỳ** file/symbol conflict nào chạm `human-edits.lock.json` → **DỪNG NGAY**, đặt `state.json = ESCALATED`, báo **`BLOCKED`** kèm báo cáo escalation.

## 3. Execution Workflow
1. **Hard-Stop Lock Check (`[GATE-01]`):** Đối chiếu toàn bộ file/symbol conflict với `human-edits.lock.json`. Chạm vùng khóa → dừng ngay, xuất Conflict Escalation Report.
2. **Nạp JIT Packet & Đọc intent 2 nhánh:** `context_compiler.py --skill conflict-resolver --task <TASK-ID>` + `04-gate2-implementation-plan.json` để xác định `[REQ-XX-NNN]` mỗi nhánh.
3. **Phân loại từng hunk (`[RULE-01]`):** Import/Config · i18n JSON · Sequential method · Overlapping business logic · Generated contract artifact.
4. **Tổng hợp hợp nhất ngữ nghĩa (`[RULE-02]`):** Giữ đủ invariants của cả hai nhánh; mâu thuẫn nghiệp vụ trực tiếp → dừng báo **`NEEDS_CONTEXT`**; file generated → sinh lại từ OpenAPI bằng `LamT1ContractEngine`.
5. **Làm sạch markers & Kiểm chứng tươi:** Xác nhận 0 marker (`<<<<<<<`, `=======`, `>>>>>>>`), chạy `verify_runner.py --mode inner` + `permission_guard.py --mode post` + `req_trace_checker.py`.

```text
[Lock Check] ─┬─ overlaps locked symbol ──> ESCALATED (BLOCKED) -> Human Triage
              └─ safe ──> [Classify Hunks] -> [Semantic Merge / Regen TS] -> [0 Markers + Verify]
                                                                                     │
                                                  ┌── exit code = 0 ──┐             └── fail ──┐
                                                  ▼                                             ▼
                                            Status: DONE                                 Status: BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` 5-Step Semantic 3-Way Merge Protocol
1. Xếp từng hunk vào đúng 1 trong 5 nhóm conflict.
2. Đọc Base vs Ours vs Theirs và `[REQ-XX-NNN]` tương ứng trong Gate 2 Plan.
3. Hợp nhất bảo toàn hành vi, validation, Javadoc và thẻ `// @req(...)` từ cả hai phía (mâu thuẫn công thức nghiệp vụ → báo `NEEDS_CONTEXT`).
4. Không gộp tay derived artifacts (`generated/api-types.ts`, `api-client.ts`) — regen 0-token từ OpenAPI.
5. Quét 0 marker còn sót và chạy kiểm chứng tươi trước khi bàn giao.

### `[RULE-02]` 4 Worked Merge Recipes
- **Recipe A — Import Java / TS:** Giữ đầy đủ cả 2 import (kèm annotation), sắp xếp alpha theo Checkstyle/ESLint, cấm wildcard `.*`:
  ```java
  <<<<<<< HEAD
  import com.example.app.order.dto.request.CreateOrderRequest;
  =======
  import com.example.app.order.dto.response.OrderResponse;
  >>>>>>> ai/TASK-001/be
  ```
- **Recipe B — i18n JSON (`vi.json` / `en.json`):** Gộp giữ đủ key, sắp xếp alpha, kiểm tra dấu phẩy và parity 1-1:
  ```json
  {
    "actions": {
      "addItem": "Thêm dòng hàng",
      "create": "Tạo đơn hàng"
    }
  }
  ```
- **Recipe C — Overlapping Service Method:** Ghép đủ invariants của cả hai nhánh theo thứ tự: (1) Input validation (`@Valid`) → (2) Tồn tại & trạng thái (`ACTIVE`, `deleted_at IS NULL`) → (3) Concurrency (`@Version` → `409`) → (4) Business calculation (`BigDecimal` `HALF_UP`) → (5) Save + `@AuditLog` (đúng public Spring-bean boundary).
- **Recipe D — Auto-Generated OpenAPI TS:** Tuyệt đối không gỡ marker tay; thống nhất `05-api-spec-openapi.yaml` rồi chạy `LamT1ContractEngine.generate_typescript()` và `tsc --noEmit`.

### `[GATE-01]` `human-edits.lock.json` Hard-Stop Guard
- [ ] Đã kiểm tra 100% file/symbol conflict với `human-edits.lock.json` trước khi sửa bất kỳ ký tự nào.
- [ ] Nếu chạm khóa → giữ nguyên file, đặt `state.json = ESCALATED`, xuất mẫu Option A/B (Mục 6).

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Chọn mù `ours` hoặc `theirs` cho hết conflict | Hợp nhất giữ đủ hành vi & `REQ-ID` cả 2 nhánh | Chống âm thầm mất code/tính năng |
| Sửa conflict nằm trong symbol bị khóa | Dừng ngay, `ESCALATED`, báo `BLOCKED` cho Dev | `human-edits.lock.json` / Permission matrix |
| Gộp tay conflict trong `generated/api-types.ts` | Regen bằng `LamT1ContractEngine.generate_typescript()` | Đảm bảo 0 lệch OpenAPI |
| Xóa bớt test bị conflict cho build pass | Giữ nguyên & hợp nhất đủ assertions | `LamT1FloorGuard` (`LAMT1-FG-005`) |

## 6. Output Contract & Verification Gate

### A. Artifacts & Bảng Bàn Giao / Escalation Template
| File | Hunk | Intent nhánh A | Intent nhánh B | Kết quả hợp nhất | Lock Check |
| --- | :---: | --- | --- | --- | :---: |
| `<path>` | `#1` | `<...>` | `<...>` | Giữ đủ cả 2 | `UNTOUCHED` |

```markdown
# Conflict Escalation Report (`<TASK-ID>`)   # Chỉ xuất khi chạm human-edits.lock.json
- **Reason:** Conflict overlaps `human-edits.lock.json`
- **Locked Symbol:** `<ClassName.methodName>` tại `<file_path>`
- **Option A (Ours):** <tóm tắt intent & REQ-ID> | **Option B (Theirs):** <tóm tắt intent & REQ-ID>
- **Recommended Human Action:** Dev chọn/gộp thủ công và chạy verify lại
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/merge_queue.py --repo <repo> --target-branch feature/<TASK-ID> --branches <br1> <br2> --task <TASK-ID> --lock-file <lock.json>
python .ai/scripts/verify_runner.py --mode inner --repo-dir <repo>
python .ai/scripts/permission_guard.py --mode post --plan <gate2-plan.json> --lock-file <lock.json> --repo-dir <repo>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] 0 symbol thuộc `human-edits.lock.json` bị sửa; 0 conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
- [ ] `LamT1StaticScanner` + `LamT1FloorGuard` + compile + unit test + trace trả exit code = 0.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Chọn đại `ours` hoặc `theirs` cho hết conflict"* | **CẤM.** Âm thầm xóa mất code & yêu cầu của nhánh kia. |
| *"Conflict nằm trong hàm Dev sửa tay nhưng nhỏ, giải luôn"* | **CẤM TUYỆT ĐỐI.** Phải `ESCALATED` và báo `BLOCKED`. |
| *"Chạy luôn lệnh ghi Git sau khi gỡ markers"* | **CẤM.** Human-Owned Git Policy — để Dev tự hoàn tất. |
| *"Chỉ conflict import, khỏi chạy lại verify"* | **CẤM.** Duplicate import hoặc thiếu dấu phẩy JSON vẫn vỡ build. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/semantic-merge-playbook.md` — Playbook mở rộng & ví dụ xử lý conflict nâng cao.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Platform` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
