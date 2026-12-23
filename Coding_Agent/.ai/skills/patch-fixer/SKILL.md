---
name: patch-fixer
registry_key: patch-fixer
command: /patch
phase: on-demand
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Platform
project_agnostic: true
git_policy: human-owned
description: >-
  Apply surgical root-cause patches for verify failures (Structured XML/JSON
  Caused-by + Log Recall), Two-Stage Review findings, or MR Feedback (Fast-Path
  /patch skipping Gate 1/2) using hierarchical symbol edits, RelativeIndenter,
  4-Layer Defense-in-Depth, AST Human-Edit Locks, and Floor Guard.
---

# Skill: Debugger & Fast-Path Patcher (`/patch`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Sửa phẫu thuật đúng **1 nguyên nhân gốc** cho lỗi verify/review/MR feedback trong giới hạn tối đa 5 vòng, bảo vệ tuyệt đối symbol do con người khóa và Floor Guard.
- **Dùng khi:** (1) `verify_runner.py` FAIL; (2) `two-stage-reviewer` trả `REQUEST_CHANGES` với finding `actionable`; (3) Fast-Path `/patch` khi có MR review comments (`11-previous-round-feedback.md`, bỏ qua Gate 1 & Gate 2).
- **Không dùng khi:** Thay đổi yêu cầu nghiệp vụ mới hoàn toàn (phải quay lại `/qa` → `/plan`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Cấm sửa/xóa symbol trong `human-edits.lock.json` trừ khi MR comment chỉ định đích danh; cấm tắt rule (`@SuppressWarnings`, `NOSONAR`, `@ts-ignore`, `eslint-disable`), skip test, hay xóa assertion; không đọc `design-reading-guideline`.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| BE/FE Coding Guidelines, Anti-patterns, Known Issues, Permission Matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `04-gate2-implementation-plan.json`, `08-current-source-context.md`, `11-previous-round-feedback.md` (hoặc structured error report) | Task workspace inputs | **Bắt buộc** |
| `human-edits.lock.json` (build từ `git merge-base`) & archived full logs | Task workspace | Tùy chọn |
| `01-design-reading-guideline.md` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu MR comment mâu thuẫn `03-gate1-qa-resolved.md` hoặc ép sửa `forbidden_paths` → **DỪNG NGAY**, báo **`NEEDS_CONTEXT`** kèm bằng chứng `file:line`.

## 3. Execution Workflow
1. **Khóa sửa tay & Nạp JIT Patch Packet:** Chạy `human_edit_lock.py` (từ `git merge-base`) và `context_compiler.py --skill patch-fixer --task <TASK-ID> --optional`.
2. **Truy vết ngược 5 bước (`[RULE-01]`):** Recall log nếu bị nén, tái hiện bằng minimal failing test **trước** khi vá.
3. **Cô lập nguyên nhân & kiểm Defense-in-Depth (`[RULE-02]`):** Đánh giá cả 4 tầng bảo vệ + thực hiện Anti-Sycophancy check với review comments.
4. **Vá phẫu thuật theo AST Symbol (`[RULE-03]`):** Xác nhận vùng sửa không nằm trong `human-edits.lock.json`, dùng `LamT1CodeMapEngine` / `LamT1RelativeIndenter`.
5. **Bounded Fix Loop & Kiểm chứng tươi (`[GATE-01]`):** Chạy `verify_runner.py --mode inner` + `permission_guard.py --mode post`. Vòng 1–3 targeted fix; vòng 4–5 fresh context reset; vượt ngưỡng → xuất `escalation-report.md`, đặt `state.json = ESCALATED`, báo **`BLOCKED`**.

```text
[Lock + Log Recall] -> [5-Step Backward Trace] -> [Reproduce Test] -> [Surgical AST Patch]
                                                                               │
                         ┌── exit code = 0 ──┐                                └── fail ──┐
                         ▼                                                                ▼
                    Status: DONE                                      R1–3 Retry | R4–5 Fresh Reset
                                                                         > Cap -> ESCALATED (BLOCKED)
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` 5-Step Backward Root-Cause Tracing & Log Recall
1. **Observe & Recall Full Evidence:** Đọc deepest `Caused by:` trong Structured XML/JSON. Nếu có `[full log archived: <path>]`, gọi:
   ```python
   hits = LamT1LogCompactor.recall_log(
       ".ai/workspace/TASK-001/logs/mvn-test.log",
       pattern=r"Caused by:|com\.example\.app",
       context_lines=4,
   )
   ```
2. **Find Immediate Cause** → **3. Backward Trace:**
   ```text
   Repository.save()                  <- Nơi nổ PSQLException (triệu chứng)
     ← ServiceImpl.approve()          <- Không gán entity.setApprovedBy(...) hoặc gọi sai
       ← Controller.approve()         <- Request đi vào / SecurityContext
         ← IntegrationTest / Client   <- Kiểm tra @WithMockUser / payload đầu vào
   ```
4. **Reproduce Before Patching:** Viết minimal failing test tái hiện lỗi trước khi chạm code production.
5. **Pinpoint Original Trigger:** Sửa đúng 1 nguyên nhân gốc (cấm symptom-masking `try/catch` hay `if (x != null)` vá tạm) và chạy regression tươi.

### `[RULE-02]` 4-Layer Defense-in-Depth & Anti-Sycophancy
| Tầng | Vị trí triển khai | Ví dụ kiểm soát |
| :---: | --- | --- |
| **L1** | Entry Point Validation | Controller `@Valid` + Zod schema chặn input rỗng/sai kiểu ngay ở biên |
| **L2** | Business Invariant | Service kiểm tra `supplier.status == ACTIVE`, `creator != approver`, state transition |
| **L3** | DB / Environment Guard | PostgreSQL `NOT NULL` / `CHECK` / `FK` / partial unique / `@Version` |
| **L4** | Forensics / Observability | Log `@Slf4j` kèm `orderId`, `status`, `actor`, `traceId` (không log secret/PII) |

- [ ] **Anti-Sycophancy:** Kiểm chứng nhận định reviewer trên code thật & `03-gate1-qa-resolved.md`; xác nhận không vi phạm `forbidden_paths` và không sinh bug mới; nếu mâu thuẫn → phản biện bằng `file:line`, báo `NEEDS_CONTEXT`.

### `[RULE-03]` Surgical Symbol Patching (`LamT1CodeMapEngine` & `LamT1RelativeIndenter`)
```python
target = code_map.find_symbol(file_path, "OrderServiceImpl/approve[0]")  # overload-safe
code_map.replace_symbol_body(file_path, target, new_body)
```
- Dùng `insert_before_symbol` / `insert_after_symbol` giữ nguyên 100% các hàm không liên quan; dùng `LamT1RelativeIndenter.apply_patch_indent_tolerant(...)` khi lệch indent 2/4 space.

### `[GATE-01]` Bounded Fix Loop (Tối Đa 5 Vòng)
| Vòng | Chiến lược bắt buộc | Điều kiện chuyển tiếp |
| :---: | --- | --- |
| **1–3** | **Targeted Fix:** 1 giả thuyết → 1 thay đổi nhỏ nhất → verify tươi | PASS → `DONE`; lỗi lặp → vòng tiếp |
| **4–5** | **Fresh Context Reset** *(khi `max_verify_retries >= 4`):* Xóa giả thuyết cũ, đọc lại spec + full log | PASS → `DONE`; fail sau vòng 5 → `ESCALATED` (`BLOCKED`) |

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Thêm `if (x == null) return null;` ngay dòng NPE | Truy ngược nguồn làm `x` bị `null` & chặn tại nguồn | Chống che giấu triệu chứng |
| Chạm/refactor hàm Dev sửa tay bị khóa | Giữ nguyên 100% AST hash dù số dòng dịch chuyển | `human-edits.lock.json` hard reject |
| Tắt `@SuppressWarnings` / `@ts-ignore` / xóa assert | Sửa đúng nguyên nhân gốc để mọi guard xanh | `LamT1FloorGuard` |
| Vá 2–3 chỗ đoán mò cùng lúc | 1 giả thuyết → 1 diff nhỏ nhất → 1 verify tươi | Khoanh vùng chính xác |
| Làm theo review comment mâu thuẫn spec | Kiểm chứng `file:line`; phản biện hoặc `NEEDS_CONTEXT` | Anti-Sycophancy rule |

## 6. Output Contract & Verification Gate

### A. Artifacts & Mẫu `escalation-report.md` (Khi Vượt Retry Cap)
```markdown
# Escalation Report (`<TASK-ID>`)
- **Trigger:** Vượt quá `<N>` vòng tự sửa ở pha `<verify-inner | pre-mr | review>`
- **Deepest Root Cause:** `<Caused by: ...>`
- **Attempts Made:** 1. Vòng 1: <...> | 2. Vòng 2: <...> | 3. Vòng 3: <...> | 4. Vòng 4–5 (Fresh reset): <...>
- **Protected Symbols Untouched:** `<danh sách trong human-edits.lock.json>`
- **Recommended Human Action:** <đề xuất cụ thể cho Dev>
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/human_edit_lock.py --repo <repo> --base-branch develop --out .ai/workspace/<TASK-ID>/human-edits.lock.json
python .ai/scripts/context_compiler.py --skill patch-fixer --task <TASK-ID> --optional
python .ai/scripts/verify_runner.py --mode inner --repo-dir <repo>
python .ai/scripts/permission_guard.py --mode post --plan <gate2-plan.json> --lock-file <lock.json> --repo-dir <repo>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Đã đọc deepest `Caused by:` (và recall full log nếu nén); đã tái hiện bằng failing test trước khi vá.
- [ ] `lock_violations: []`; 0 suppression / `.skip()` / weakened assertion; exit code = 0.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Đoạn người sửa tay trông dài, tiện tay dọn luôn"* | **CẤM.** AST Symbol-Hash Lock sẽ HARD REJECT ngay. |
| *"Chỉ sửa 1 dòng theo comment, khỏi chạy lại test"* | **CẤM.** Mọi bản vá đều bắt buộc verify tươi exit code = 0. |
| *"Thử sửa cách thứ 6, 7… đến khi hết lỗi"* | **CẤM.** Tôn trọng Bounded Fix Loop; xuất `escalation-report.md`. |
| *"Reviewer bảo làm vậy thì cứ làm dù sai spec"* | **CẤM.** Xác minh kỹ thuật; mâu thuẫn spec thì báo `NEEDS_CONTEXT`. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/root-cause-and-defense-in-depth.md` — Playbook mở rộng truy vết ngược & escalation.
- `../backend-generator/references/spring-boot-patterns.md` — Tra cứu nhanh khi vá lỗi BE/JPA.
- `../frontend-generator/references/react-antd-query-patterns.md` — Tra cứu nhanh khi vá lỗi FE/AST.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Platform` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
