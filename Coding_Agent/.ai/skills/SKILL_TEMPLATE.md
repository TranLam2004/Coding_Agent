---
name: <skill-id>
registry_key: <skill-id>
command: /<cmd>
phase: <phase-1a | phase-1b | wave-1 | wave-2 | wave-3 | on-demand>
model_tier: pro
version: 1.0.0
last_updated: YYYY-MM-DD
owner: <Architecture | Backend | Frontend | QA | Platform>
project_agnostic: true
git_policy: human-owned
description: >-
  <Action verb + what this skill produces + key technical methods.
  Use when <exact trigger condition>.
  Do NOT use when <exact exclusion condition>.>
---

# Skill: <Human-Readable Skill Title> (`/<cmd>`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** <!-- 1–2 câu ngắn gọn mô tả giá trị đầu ra cốt lõi. -->
- **Dùng khi:** <!-- Điều kiện kích hoạt cụ thể (pha nào, artifact nào đã sẵn sàng). -->
- **Không dùng khi:** <!-- Trường hợp cấm dùng hoặc phải chuyển sang skill khác. -->
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** <!-- Chỉ đọc phạm vi input ở Mục 2; liệt kê rõ tài liệu bị cấm đọc. -->
- **Human-Owned Git:** Tuyệt đối không chạy bất kỳ lệnh ghi Git nào (`git commit`, `git push`, `git merge`, `git rebase`, `git worktree add`).

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| `<project-guideline-doc>` | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `<task-artifact-1>` | `.ai/workspace/<TASK-ID>/...` | **Bắt buộc** |
| `<optional-artifact>` | `.ai/workspace/<TASK-ID>/...` | Tùy chọn |
| `<out-of-scope-doc>` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu thiếu bất kỳ đầu vào **Bắt buộc** nào hoặc phát hiện mâu thuẫn chưa được giải quyết → **DỪNG NGAY**, ghi rõ lý do và kết thúc với **`NEEDS_CONTEXT`**.

## 3. Execution Workflow

1. **Nạp JIT Packet:**
   ```powershell
   python .ai/scripts/context_compiler.py --skill <skill-id> --task <TASK-ID>
   ```
2. **<Bước phân tích / chuẩn bị>:** <!-- Điều kiện kiểm tra trước khi thực thi. -->
3. **<Bước thực thi cốt lõi>:** <!-- Áp dụng `[RULE-XX]` / `[GATE-XX]` từ Mục 4. -->
4. **<Bước tự kiểm / mutation / đối chiếu>:** <!-- Xác nhận không vi phạm Mục 5. -->
5. **Cổng quyết định (Hard Gate):**
   - *Nếu đạt toàn bộ tiêu chí:* Xuất artifact đúng Mục 6, kết thúc với **`DONE`**.
   - *Nếu vướng blocker hoặc cần người quyết định:* Chuyển trạng thái tương ứng (`PAUSED_FOR_CONFIRMATION` / `AWAITING_*_APPROVAL` / `ESCALATED`), kết thúc với **`NEEDS_CONTEXT`** hoặc **`BLOCKED`**.

```text
[JIT Packet] -> [Validate Inputs] -> [Core Execution] -> [Self-Check / Gate]
                                                               │
                            ┌── đạt 100% ──┐                   └── thiếu / lỗi ──┐
                            ▼                                                    ▼
                    [Output + Verify]                                 [Stop & Escalate]
                      Status: DONE                             Status: NEEDS_CONTEXT | BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` <Tên quy tắc cốt lõi thứ nhất>
- <!-- Viết mệnh lệnh trực tiếp, có điều kiện kiểm chứng rõ ràng. -->
- [ ] <!-- Checklist item 1 -->
- [ ] <!-- Checklist item 2 -->

### `[RULE-02]` <Tên quy tắc cốt lõi thứ hai>
```text
<!-- Snippet code / SQL / JSON minh họa generic (Order*, DomainException, ErrorCode, REQ-ORD-001) -->
<!-- Ghi language tag đúng thực tế: java | ts | tsx | sql | json | yaml | powershell -->
```

### `[GATE-01]` <Tên cổng kiểm tra bắt buộc>
- <!-- Nêu rõ câu hỏi cửa khẩu hoặc tiêu chí Pass/Fail nhị phân. -->

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| `<anti-pattern 1>` | `<pattern chuẩn 1>` | `<LamT1* Engine / lý do kỹ thuật>` |
| `<anti-pattern 2>` | `<pattern chuẩn 2>` | `<LamT1* Engine / lý do kỹ thuật>` |
| `<anti-pattern 3>` | `<pattern chuẩn 3>` | `<LamT1* Engine / lý do kỹ thuật>` |

## 6. Output Contract & Verification Gate

### A. Artifacts & Schema Đầu Ra
- **File đầu ra:** <!-- VD: `.ai/workspace/<TASK-ID>/<output-file>` hoặc code trong `allowed_files`. -->
- **Mẫu / Schema tối thiểu:**
  ```markdown
  <!-- Đặt template Markdown hoặc JSON schema chuẩn tại đây -->
  ```

### B. Lệnh Kiểm Chứng Bắt Buộc (Fresh Evidence — Exit Code = 0)
```powershell
# Thay bằng lệnh kiểm chứng thực tế của skill này (không chạy lệnh ghi Git)
python .ai/scripts/verify_runner.py --mode <inner|pre-mr> --repo-dir <repo>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Đã đáp ứng đủ mọi `[RULE-XX]` và `[GATE-XX]` ở Mục 4.
- [ ] 0 vi phạm Guardrails (Mục 5) và 0 chạm `forbidden_paths` / `human-edits.lock.json`.
- [ ] Có bằng chứng tươi `exit code = 0` từ lệnh kiểm chứng (không dựa vào suy đoán).
- **Worker Status cuối báo cáo (chọn đúng 1):** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"<Lý do bỏ qua quy tắc 1>"* | **CẤM.** `<Hành động bắt buộc cụ thể>.` |
| *"<Lý do bỏ qua bước kiểm chứng>"* | **CẤM.** `<Hành động bắt buộc cụ thể>.` |
| *"<Lý do tự đoán nghiệp vụ / tự chạy Git write>"* | **CẤM.** `<Hành động bắt buộc cụ thể>.` |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/<playbook-name>.md` — <!-- Khi nào cần nạp thêm file này. -->

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `1.0.0` | `YYYY-MM-DD` | `<role>` | Khởi tạo theo chuẩn `SKILL_FORMAT_STANDARD.md` (project-agnostic). |
