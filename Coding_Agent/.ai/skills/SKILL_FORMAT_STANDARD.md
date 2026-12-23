# Chuẩn Định Dạng `SKILL.md` (`LamT1_Agent_Coding` — Human & AI Friendly)

> Tài liệu chuẩn hóa cấu trúc cho toàn bộ `SKILL.md` trong `.ai/skills/<skill-id>/SKILL.md`, tối ưu đồng thời cho **con người đọc/audit/cập nhật qua Git diff** và **LLM tuân thủ chính xác ngay trong System Prompt**.

---

## 1. Triết Lý Thiết Kế: Tách Bạch 3 Tầng

| Tầng | Nơi lưu trữ | Chứa gì? | Cách nạp |
| --- | --- | --- | --- |
| **HOW** *(Quy trình & Kỹ thuật chung)* | `.ai/skills/<id>/SKILL.md` | Phương pháp luận, workflow, checklist, gate functions, code/SQL/JSON recipes chuẩn ngành (**100% project-agnostic**) | Nạp trực tiếp làm System Prompt (`LLMAdapter.invoke()`) |
| **WHAT** *(Ngữ cảnh động của dự án)* | `project_root_rel` (`Requirement/`) | Architecture, Coding/DB/Test Guidelines, Common Stubs, OpenAPI, DDL, mã lỗi, `forbidden_paths`, Known Issues | `context_compiler.py` cắt động thành JIT Context Packet |
| **DEEP-DIVE** *(Tra cứu mở rộng)* | `.ai/skills/<id>/references/*.md` | Bảng tra dài, biến thể hiếm gặp, ví dụ phụ trợ | Nạp thêm on-demand qua `context_compiler.py --ref <file>` |

**Vì sao khung cố định có lợi cho cả Người & AI?**
- **Với Người (Audit trong 10 giây):** Mọi skill đều có đúng vị trí cho Trigger, Inputs, Rules, Guardrails, Output Contract và Change Log — nhìn Git diff biết ngay thay đổi nằm ở đâu và có phá contract hay không.
- **Với AI (Độ tuân thủ cao + Prompt Caching):** Header nhất quán, nhãn `[RULE-XX]`/`[GATE-XX]`, bảng quyết định và checklist `- [ ]` giúp giảm hallucination, tránh bỏ sót điều kiện và tận dụng tối đa Prompt Cache.

---

## 2. Chuẩn YAML Frontmatter (11 Trường Bắt Buộc)

```yaml
---
name: <skill-id>                  # Trùng tên thư mục & key trong .ai/registry.json
registry_key: <skill-id>          # Khóa ánh xạ doc_linter.py
command: /<cmd>                   # Lệnh CLI/slash tương ứng (VD: /qa, /plan, /gen-be)
phase: <wave-or-phase>            # VD: phase-1a | phase-1b | wave-1 | wave-2 | wave-3 | on-demand
model_tier: <pro|sonnet|flash>    # Tier model khuyến nghị trong .ai/registry.json
version: 1.0.0                    # SemVer để audit & theo dõi thay đổi
last_updated: YYYY-MM-DD          # Ngày cập nhật gần nhất
owner: <role>                     # VD: Architecture | Backend | Frontend | QA | Platform
project_agnostic: true            # Khẳng định 0 hardcoding tên class/bảng/error code dự án
git_policy: human-owned           # Khẳng định AI không tự chạy lệnh ghi Git
description: >-                   # Tối đa 3–4 câu: LÀM GÌ + DÙNG KHI NÀO + KHÔNG DÙNG KHI NÀO
  <Concise English summary of purpose, trigger condition, and hard exclusion.>
---
```

> **Gợi ý:** Viết `description` bằng tiếng Anh ngắn gọn để router/search của các IDE & CLI agent match chính xác; phần thân dùng tiếng Việt kết hợp thuật ngữ kỹ thuật gốc (hoặc song ngữ nhất quán).

---

## 3. Khung 8 Mục Cố Định (Canonical 8-Section Skeleton)

Mọi `SKILL.md` bắt buộc tuân thủ **đúng 8 tiêu đề `##` theo thứ tự cố định** (không đổi tên, không đảo thứ tự, không gộp mục):

| # | Tiêu đề `##` bắt buộc | Mục đích & Nội dung bắt buộc |
| :---: | --- | --- |
| **1** | `## 1. Mission, Trigger & Hard Boundaries` | Mục tiêu 1–2 câu · Dùng khi / Không dùng khi · **Nguồn sự thật động (JIT Packet luôn thắng ví dụ minh họa)** · Zero Context Bleed · Human-Owned Git |
| **2** | `## 2. Inputs & Context Contract` | Bảng 3 cột: `Nguồn đầu vào` · `Vị trí (JIT Packet / Workspace)` · `Bắt buộc / Tùy chọn / Bị chặn` |
| **3** | `## 3. Execution Workflow` | Các bước đánh số `1..N`, sơ đồ luồng ASCII ngắn (≤ 8 dòng), và điểm dừng Hard Gate (`PAUSED_FOR_CONFIRMATION`, `AWAITING_*_APPROVAL`, `ESCALATED`) |
| **4** | `## 4. Core Playbook & Technical Standards` | "Trái tim chuyên môn": công thức, checklist `- [ ]`, code/SQL/JSON snippets chuẩn **đánh nhãn `[RULE-01]` / `[GATE-01]`** để dễ dẫn chiếu khi review & patch |
| **5** | `## 5. Do vs Don't Guardrails` | Bảng 3 cột: `❌ Sai (Bị chặn)` · `✅ Đúng (Chuẩn)` · `Lý do / Engine Guard` (VD: `LamT1StaticScanner`, `LamT1SqlGuardEngine`, `LamT1FloorGuard`) |
| **6** | `## 6. Output Contract & Verification Gate` | Danh sách artifacts + template/schema đầu ra · Lệnh verify bắt buộc exit code = 0 · **4-State Worker Status:** `DONE` \| `DONE_WITH_CONCERNS` \| `BLOCKED` \| `NEEDS_CONTEXT` |
| **7** | `## 7. Anti-Rationalization (Red Flags)` | Bảng 2 cột: `Lý do AI hay tự biện minh` · `Hành động bắt buộc` (chặn lối tắt phổ biến nhất) |
| **8** | `## 8. Companion References & Change Log` | Link tương đối tới `references/*.md` (kèm khi nào cần `--ref`) + Bảng lịch sử `Version \| Date \| Owner \| Summary` |

---

## 4. Quy Tắc Viết Cho Người & Cho AI (Writing Ergonomics)

### A. Độ dài & Cấu trúc
- **Ngưỡng cứng:** `130 <= số dòng <= 350` (kiểm tra tự động bởi `doc_linter.py` & test suite).
- **Điểm ngọt:** `150–250` dòng/file — đủ tự chứa (không mất nội dung quan trọng) nhưng đủ gọn để người đọc xong trong 2 phút.
- **Đánh nhãn luật cứng:** Gắn mã ngắn `[RULE-01]`, `[GATE-01]` ở Mục 4 để `two-stage-reviewer`, `patch-fixer` và con người dẫn chiếu chính xác khi audit.
- **Mỗi khối code phải có language tag** (`java`, `ts`, `tsx`, `sql`, `json`, `yaml`, `powershell`, `markdown`, `text`).
- **Ví dụ minh họa phải generic:** Dùng `Order*`, `orders`, `DomainException`, `ErrorCode`, `SecurityContext`, `AuditableEntity`, `@AuditLog`, `REQ-ORD-001`, `TASK-001` — tuyệt đối không hardcode tên class/bảng/version của một dự án cụ thể.

### B. So sánh: Viết Kém vs Viết Chuẩn

| ❌ Viết kém (mơ hồ, khó audit) | ✅ Viết chuẩn (sắc bén, AI tuân thủ cao) |
| --- | --- |
| *"Hãy xử lý validation và lỗi một cách hợp lý."* | *"`[RULE-02]` Trả RFC 7807 `ProblemDetail` kèm `errorCode` từ JIT Packet; map đủ `400/401/403/404/409/422`."* |
| *"Cố gắng viết test đầy đủ nếu có thời gian."* | *"`[GATE-01]` Bắt buộc ≥ 1 Happy + ≥ 1 Negative/Boundary cho mỗi `REQ-XX-NNN`; cấm `@Disabled`/`.skip()`."* |
| *"Không nên sửa các thư mục quan trọng của hệ thống."* | *"Cấm ghi bất kỳ path nào khớp `forbidden_paths` trong `permission-matrix` & `04-gate2-implementation-plan.json`."* |
| Đoạn văn xuôi 12 dòng mô tả 5 nhánh xử lý | Bảng quyết định hoặc sơ đồ ASCII 5 dòng + checklist `- [ ]` kiểm tra từng ý |

### C. Từ cấm trong văn phong chỉ thị
Tránh dùng: *"nếu có thể"*, *"cố gắng"*, *"tùy trường hợp"*, *"xử lý hợp lý"*, *"theo thông lệ chung"*, *"đại khái"*. Thay bằng điều kiện kiểm chứng được (`nếu X -> làm Y; ngược lại -> dừng báo Z`).

---

## 5. Quy Tắc Đánh Version (SemVer) Khi Cập Nhật Skill

| Mức tăng | Khi nào áp dụng | Ví dụ |
| --- | --- | --- |
| **`PATCH`** (`1.0.x`) | Sửa diễn đạt, typo, bổ sung ví dụ minh họa không đổi hành vi | Làm rõ snippet `Awaitility` trong Mục 4 |
| **`MINOR`** (`1.x.0`) | Thêm rule, checklist, recipe hoặc companion reference mới (tương thích ngược) | Thêm `[RULE-08]` về kiểm tra SSRF allowlist |
| **`MAJOR`** (`x.0.0`) | Thay đổi Trigger, Inputs, Hard Gate, hoặc Output Contract | Đổi schema JSON đầu ra hoặc thêm pha bắt buộc mới |

---

## 6. Quy Trình Update & Audit Checklist (5 Bước)

1. **Sao chép từ [`SKILL_TEMPLATE.md`](./SKILL_TEMPLATE.md)** (khi tạo skill mới) hoặc giữ nguyên khung 8 mục (khi cập nhật skill sẵn có).
2. **Viết & tự rà 10 điểm bắt buộc trước khi bàn giao:**
   - [ ] YAML frontmatter đủ **11 trường** chuẩn (`name` khớp tên thư mục & `registry.json`).
   - [ ] Đủ đúng **8 mục `##`** theo thứ tự cố định (không thiếu, không đổi tên).
   - [ ] Có dòng **Nguồn sự thật động** khẳng định tài liệu dự án trong JIT Packet luôn thắng ví dụ minh họa.
   - [ ] **0 project hardcoding** (không tên class/bảng/error code/version/Known Issue riêng của dự án mẫu).
   - [ ] **0 external OSS brand leak** (chỉ dùng tên nội bộ `LamT1*`).
   - [ ] **0 lệnh ghi Git** do AI thực thi (`git commit`, `git push`, `git merge`, `git rebase`, `git worktree add`).
   - [ ] Mọi link `references/*.md` tồn tại và đủ chiều sâu (`>= 35` dòng).
   - [ ] Độ dài `SKILL.md` nằm trong **`130–350` dòng** (mục tiêu `150–250` dòng).
   - [ ] Đã tăng `version`, cập nhật `last_updated`, và thêm dòng mới vào **Change Log** (Mục 8).
   - [ ] Chạy xanh toàn bộ lệnh kiểm chứng ở Bước 3.
3. **Chạy kiểm chứng tự động:**
   ```powershell
   python .ai/scripts/doc_linter.py --registry .ai/registry.json --check-skills --check-scripts
   python -m unittest discover -s tests -p "test_phase*.py"
   ```
4. **Cập nhật kèm nếu cần:** `.ai/registry.json` (khi đổi `docs`/`blocked_docs`/`model_tier`) và `references/*.md` (khi thay đổi playbook mở rộng).
5. **Review qua Git diff:** Nhờ khung 8 mục cố định, người review chỉ cần đối chiếu đúng mục bị đổi + Change Log + kết quả test.

---

## 7. Liên Kết Liên Quan
- Template sao chép nhanh: [`SKILL_TEMPLATE.md`](./SKILL_TEMPLATE.md)
- Registry chuẩn 11 skills: [`../registry.json`](../registry.json)
- Linter kiểm tra tự động: [`../scripts/doc_linter.py`](../scripts/doc_linter.py)
