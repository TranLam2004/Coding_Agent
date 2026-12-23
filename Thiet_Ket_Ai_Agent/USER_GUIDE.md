# Hướng Dẫn Sử Dụng Dự Kiến — Bộ Enterprise Coding Agent ( Playbook)

> **Tài liệu liên kết:**
> - Kiến trúc chi tiết : [AI.md](./AI.md)
> - Bản vẽ Kiến trúc 3 Sheet: [coding-agent-architecture.drawio](./coding-agent-architecture.drawio)
> - Bộ đầu vào gốc (bất biến): [Requirement .md](./Requirement%20.md)
> - **Đối tượng sử dụng:** Developer (BE/FE/Tech Lead) · Tester / QA Engineer · BA / DBA

---

## 1. Tổng quan Vòng đời & Điều kiện Tiên quyết

### 1.1. Ai dùng lệnh nào trong vòng đời 1 Task?

```mermaid
flowchart LR
    BA["BA / DBA: Giao Design, AC, Spec API/UI & Chốt Gate 1"] --> DEV1["Developer: /qa → /plan → /gen-db"]
    DEV1 --> QA1["Tester (Med/High): /gen-scenario → /gen-fixture"]
    QA1 --> DEV2["Developer (Song song): /gen-be || /gen-fe"]
    DEV2 --> QA2["Tester (Wave 3): /gen-test → /verify-trace"]
    QA2 --> VER["Chung: /verify (inner) → /review → /verify (pre-mr)"]
    VER --> MR["MR Review: Merge hoặc chạy Fast-Path /patch"]
```

### 1.2. Hai chế độ gọi lệnh (Dùng chung 1 bộ `.ai/`)
* **Mode A — IDE / CLI Interactive (Khuyên dùng hằng ngày):** Gõ trực tiếp `/<command> <TASK-ID> [--flags]` trong khung chat Agent (Antigravity / Claude Code / Cursor / Codex).
* **Mode B — Terminal / CI Runner:** Gõ `geo-agent <command> --task <TASK-ID> [--flags]`.

### 1.3. Điều kiện tiên quyết trước khi chạy 1 Task
1. Kho tài liệu dự án `docs/` (`A1–A6`) và `governance/` (`C`) đã có sẵn và được ánh xạ trong `.ai/registry.json`.
2. Thư mục task (`tasks/<TASK-ID>/`) có tối thiểu: `00-task-meta.json` (chứa `task_id` & `risk_level`), `01-design-spec.md`, `02-acceptance-criteria.md`, và `05-api-spec-openapi.yaml` / `06-ui-spec.md`.
3. Repository đang ở nhánh sạch (hoặc nếu Dev đã sửa tay sẵn từ Round 1, commit đầy đủ để `human_edit_lock.py` ghi nhận AST Symbol-Hash Lock).

---

## 2. Hướng dẫn Chọn Lệnh & Từ điển 16 Câu lệnh Chuẩn

### 2.0. Bảng Tra cứu Nhanh: Bạn đang có Input gì / Muốn làm gì → Dùng lệnh nào?

| Bạn đang có Input gì? | Mục đích / Tình huống hiện tại | Lệnh cần dùng |
| --- | --- | --- |
| *(Chế độ nhanh — Dev)* Có sẵn `tasks/<TASK-ID>/` | **Muốn 1 lệnh chạy trọn gói toàn bộ phần Dev** (Gate 1 → Gate 2 → DB → BE/FE các chunk → Merge → Verify → Review → MR) | `/dev-full <TASK-ID> [--scope be\|fe\|all]` |
| *(Chế độ nhanh — Tester)* Đã có Design/AC/DDL & code merge | **Muốn 1 lệnh chạy trọn gói toàn bộ phần QA** (tự nhận B1/nháp B1 → Fixture → Testcontainers/FE Test → Verify Trace 100%) | `/qa-full <TASK-ID> [--scope be\|fe\|all]` |
| *(Chế độ nhanh — Full)* Muốn chạy cả Dev + QA từ đầu đến cuối | **1 lệnh chạy trọn gói toàn bộ vòng đời Task** (tự dừng ở Gate 1, Gate 2, B1 chờ duyệt rồi chạy hết tới Output Mục C) | `/run-task <TASK-ID>` |
| Mới nhận `Design MD`, `AC`, `Spec API/UI` từ BA | Muốn soi lỗi thiếu biên, mâu thuẫn API/UI/DB để hỏi BA chốt trước khi code | `/qa <TASK-ID>` |
| BA vừa chốt xong `03-gate1-qa-resolved.md` (hoặc Dev vừa gỡ block) | Muốn tiếp tục phiên đang bị tạm dừng ở `PAUSED_FOR_CONFIRMATION` mà không chạy lại từ đầu | `/resume <TASK-ID>` |
| Đã có `Design` + `Q&A Gate 1` + `Risk Level` | Muốn phân tích tác động codebase, chia task thành chunk ≤300 dòng & danh sách `allowed_files` để duyệt | `/plan <TASK-ID>` |
| Đã duyệt `gate2-plan.json` **và có `07-db-changes.md`** | Muốn sinh Flyway/Liquibase SQL migration chuẩn DBA + chạy codegen TS Client 0-token từ OpenAPI | `/gen-db <TASK-ID>` |
| Task `Medium`/`High`, Tester **đã viết sẵn** file B1 (`09-b1-test-scenarios.md`) | Muốn nạp nguyên vẹn file B1 của Tester vào pipeline (không ghi đè) | `/gen-scenario <TASK-ID> --mode ingest` |
| Task `Medium`/`High`, Tester **chưa viết** B1 | Muốn AI sinh bản nháp B1 từ AC & OpenAPI gắn `[REQ-ID]` để Tester review & chốt | `/gen-scenario <TASK-ID> --mode draft` |
| Đã khóa DDL mới ở Wave 1 + đã chốt B1 | Muốn sinh Test Data Builders (Java), SQL seed & FE MSW mocks khớp DDL mới | `/gen-fixture <TASK-ID>` |
| Đã khóa Contract (`contract-base`) + có `Spec API`, `Common Stub`, `Plan` | Muốn sinh code Backend Spring Boot + Unit Test (TDD) cho từng chunk ≤300 dòng | `/gen-be <TASK-ID> --chunk <id>` |
| Đã khóa Contract + có `Spec UI`/Wireframe + Generated TS Client | Muốn sinh màn hình React/TS + Component Unit Test + i18n cho từng chunk ≤300 dòng | `/gen-fe <TASK-ID> --chunk <id>` |
| Đã merge code BE + FE thật vào nhánh tích hợp + đã có B1 & Fixtures | Muốn sinh Integration Test (**Testcontainers**), B1 Gap-Fill & FE Screen Test trên code thật | `/gen-test <TASK-ID> --scope all` |
| Đang code hoặc vừa sửa lỗi cục bộ | Muốn tự format (`Spotless`/`Prettier`) + kiểm tra nhanh compile, unit test, lint, `ArchUnit`/`ast-grep` | `/verify <TASK-ID> --mode inner` |
| Muốn nghiệm thu độ phủ yêu cầu (QA/Dev) | Muốn kiểm tra 100% `REQ-XX-NNN` đã ánh xạ sang cả Code và Test chưa | `/verify-trace <TASK-ID>` |
| Đã pass `/verify --mode inner` | Muốn AI reviewer độc lập soi lệch Spec/AC & Anti-pattern A2 theo từng chunk trước khi mở MR | `/review <TASK-ID>` |
| Đã pass `/review`, chuẩn bị mở Merge Request | Muốn chạy chốt cuối 1 lần: SonarQube + Full Testcontainers + `permission_guard --post` + Req-Trace | `/verify <TASK-ID> --mode pre-mr` |
| Có Review Comment trên MR vòng trước (hoặc lỗi từ `/verify`) + có code người sửa tay | Muốn vá đúng chỗ bị comment, **bỏ qua Gate 1/2** và bảo vệ tuyệt đối đoạn code người sửa tay | `/patch <TASK-ID> --feedback <file>` |
| Task `Low` (hoặc muốn chạy tự động cả pipeline, tự dừng ở Gate 1/2) | Muốn giao Orchestrator tự chạy tuần tự/song song toàn bộ DAG | `/run-task <TASK-ID>` |

---

### 2.1. Nhóm Lệnh cho Developer (7 lệnh)

| Lệnh (Mode A / Mode B) | Tác dụng & Khi nào dùng / Không dùng | Input bắt buộc | Output & Artifact |
| --- | --- | --- | --- |
| `/qa <TASK-ID>`<br>`geo-agent qa --task <ID>`<br>*(Flag: `--strict`)* | **Soi điểm mơ hồ (Gate 1).** Dùng ngay khi nhận đặc tả mới để phát hiện chỗ thiếu validation, mã lỗi, hoặc mâu thuẫn API/UI/DB. **Không dùng** khi đã có Q&A chốt hoặc khi đang `/patch`. | `Design MD`, `AC`, `Spec API/UI` (+ Wireframe), `A5` | `gate1-qa.md` (Danh sách **"Cần xác nhận"** cho BA). Nếu có điểm chặn → `state.json = PAUSED_FOR_CONFIRMATION`. |
| `/plan <TASK-ID>`<br>`geo-agent plan --task <ID>`<br>*(Flag: `--max-loc 300`)* | **Lập kế hoạch chia chunk & khóa phạm vi (Gate 2).** Dùng sau khi chốt Gate 1 để đánh giá tác động codebase, tách chunk ≤300 prod LOC và chốt `allowed_files`. **Không dùng** trước khi có Q&A Gate 1 (với task Med/High). | `Design`, `Q&A Gate 1`, `A1/A3/A4`, `Risk`, Tree-sitter Impact Graph | `gate2-plan.json` (Chờ Tech Lead / Dev duyệt). |
| `/gen-db <TASK-ID>`<br>`geo-agent gen-db --task <ID>`<br>*(Flag: `--dry-run`)* | **Sinh DB Migration & khóa Contract Wave 1.** Dùng khi task có tạo/sửa bảng DB; đồng thời chạy `openapi-typescript` sinh TS Client 0-token. **Bỏ qua** nếu task không đổi DB. | `A4` (DDL, DB rules, Flyway/Liquibase), `07-db-changes.md`, `Plan` | File SQL migration + `-- ROLLBACK PLAN` + commit `contract-base` + Generated TS Client. |
| `/gen-be <TASK-ID>`<br>`geo-agent gen-be --task <ID>`<br>*(Flags: `--chunk <id>`, `--tdd`)* | **Sinh code Backend Spring Boot + Unit Test.** Dùng ở Wave 2 sau khi đã khóa `contract-base`; sinh code theo Source mẫu A2 & BE Common Stub trong Worktree BE độc lập. **Không dùng** để sửa `geo-common`. | `A1–A4 BE`, `Source mẫu BE`, `BE Common Stub`, `Spec API`, `Plan` | Per-chunk commits (≤300 prod LOC) + Unit Tests + `traceability-sidecar.json` trên Worktree `be`. |
| `/gen-fe <TASK-ID>`<br>`geo-agent gen-fe --task <ID>`<br>*(Flag: `--chunk <id>`)* | **Sinh code Frontend React/TS + Component Test + i18n.** Dùng ở Wave 2 (chạy song song với `/gen-be`); tái sử dụng Shared UI Components & Generated TS Client. **Không dùng** để sửa `src/shared/`. | `A1–A2 FE`, `Source mẫu FE`, `FE Shared Stub`, `Spec UI/Wireframe`, Generated TS Client | Per-chunk commits (≤300 prod LOC) + Component Unit Tests + `locales/vi,en.json` trên Worktree `fe`. |
| `/review <TASK-ID>`<br>`geo-agent review --task <ID>`<br>*(Flags: `--chunk <id>`, `--stage 1\|2\|all`)* | **Review độc lập 2 vòng (Two-Stage Reviewer).** Dùng sau khi pass `/verify --mode inner` để kiểm tra chéo (1) khớp Spec/AC/Req-ID và (2) Clean Code/Anti-pattern A2 trên context sạch. | `AC`, `Q&A Gate 1`, `Plan`, `A2 Anti-pattern`, `Git Diff` | `review-report.md` (Pass hoặc danh sách lỗi cụ thể theo `file:line`). |
| `/patch <TASK-ID>`<br>`geo-agent patch --task <ID>`<br>*(Flags: `--feedback <file\|mr-id>`, `--from-verify`)* | **Sửa lỗi mục tiêu (Fast-Path).** Dùng khi có Review Comment trên MR hoặc lỗi từ `/verify`/`/review`. **Bỏ qua Gate 1/2** và tự khóa **AST Symbol-Hash Lock** để cấm ghi đè phần người sửa tay. | MR Review Comments hoặc Structured Fail JSON + `human-edits.lock.json` | Targeted Patch Commit (tối đa 3 vòng tự sửa; vượt ngưỡng → Escalate Dev). |

### 2.2. Nhóm Lệnh cho Tester / QA (4 lệnh)

| Lệnh (Mode A / Mode B) | Tác dụng & Khi nào dùng / Không dùng | Input bắt buộc | Output & Artifact |
| --- | --- | --- | --- |
| `/gen-scenario <TASK-ID>`<br>`geo-agent gen-scenario --task <ID>`<br>*(Flag: `--mode ingest\|draft`)* | **Chuẩn hóa kịch bản test B1 (cho Med/High).** Dùng `--mode ingest` nếu QA đã viết sẵn file B1; dùng `--mode draft` nếu muốn AI nháp từ AC & OpenAPI cho QA duyệt. **Không bắt buộc** với task `Low`. | `A5`, `A6`, `AC`, `Design`, `Q&A`, `Spec API/UI` | `b1-test-scenarios.md` gắn `[REQ-ID]` (đã khóa bởi QA). |
| `/gen-fixture <TASK-ID>`<br>`geo-agent gen-fixture --task <ID>`<br>*(Flag: `--scope be\|fe\|all`)* | **Sinh dữ liệu test & Builders chuẩn A6.** Chỉ dùng **sau khi Wave 1 đã có DDL mới** và B1 đã chốt để sinh Data Builders (Java), SQL seed và FE MSW mock không bị vỡ khóa ngoại. | `A6 Test data convention`, **DDL mới sau Wave 1**, `Locked B1` | Fixture & Builder files cho BE + FE. |
| `/gen-test <TASK-ID>`<br>`geo-agent gen-test --task <ID>`<br>*(Flag: `--scope be\|fe\|all`)* | **Sinh Integration & Screen Test trên code thật (Wave 3).** Chỉ dùng **sau khi đã merge BE + FE** để sinh Testcontainers IT, B1 Gap-Fill và FE Screen Test (compile 100%, không đụng Unit Test BE). | `A6`, `AC`, `Locked B1`, `Fixtures`, **Code thật đã merge (Wave 3)** | Integration Tests (**Testcontainers**) & FE Screen Tests gắn `[REQ-ID]`. |
| `/verify-trace <TASK-ID>`<br>`geo-agent verify-trace --task <ID>`<br>*(Flag: `--format md\|json`)* | **Kiểm tra 100% độ phủ Requirement (0 Token).** Dùng trước khi QA sign-off để đảm bảo mọi `REQ-XX-NNN` của task đều có symbol code thật và ít nhất 1 test case chạy xanh. | `traceability-sidecar.json`, Code AST, Test files, `Task Req-IDs` | Bảng Mapping `Requirement ID → Code → Test` (Exit 0 = 100%, Exit 1 = thiếu). |

### 2.3. Nhóm Lệnh Kiểm chứng & Điều phối (3 lệnh dùng chung)

| Lệnh (Mode A / Mode B) | Tác dụng & Khi nào dùng | Input bắt buộc | Output & Artifact |
| --- | --- | --- | --- |
| `/verify <TASK-ID>`<br>`geo-agent verify --task <ID>`<br>*(Flags: `--mode inner\|pre-mr`, `--scope`)* | **Kiểm chứng tự động 100% Script (0 Token).**<br>• `--mode inner`: Dùng liên tục lúc code/fix (Spotless/Prettier + Compile + Unit + `ArchUnit`/`ast-grep` + Structured XML/JSON Parser giữ `Caused by:`).<br>• `--mode pre-mr`: Dùng **1 lần cuối** trước khi mở MR (SonarQube + Full Testcontainers + `permission_guard --post` + `req_trace_checker`). | Branch/Worktree hiện tại, `governance/05-build-test-commands.md` | Pass/Fail cứng + Structured Error JSON (giảm 90–98% token log). |
| `/resume <TASK-ID>`<br>`geo-agent resume --task <ID>`<br>*(Flag: `--approve`)* | **Tiếp tục phiên bị tạm dừng.** Dùng ngay sau khi BA chốt Q&A Gate 1 hoặc Dev giải quyết điểm `PAUSED_FOR_CONFIRMATION` / escalation để chạy tiếp đúng chunk đang dở. | `.ai/workspace/<TASK-ID>/state.json` + Q&A/Approval mới | Tiếp tục pipeline từ đúng trạng thái đã lưu. |
| `/run-task <TASK-ID>`<br>`geo-agent run-task --task <ID>`<br>*(Flags: `--from`, `--until`)* | **Điều phối tự động toàn bộ 2-Wave DAG (Dev + QA).** Dùng cho task `Low` (chạy thẳng tới `pre-mr`) hoặc khi muốn tự động nối tiếp toàn bộ bước của task `Med/High` (vẫn tự dừng ở Gate 1, Gate 2 và B1 chờ người duyệt). | Đủ input cơ bản của `tasks/<TASK-ID>/` | Gói Output 4 phần Mục C (`output-report.md` + nhánh MR sạch). |

### 2.4. Nhóm Lệnh Chạy Trọn Gói theo Vai trò (One-Shot / Lazy Mode — 2 lệnh mới)

> **Dành cho Dev & Tester không muốn gõ nhiều lệnh rời rạc:** 2 lệnh này tự động xâu chuỗi toàn bộ các lệnh lẻ bên trên nhưng **vẫn giữ nguyên 100% cổng duyệt người (Gate 1 / Gate 2 / B1) và Ma trận quyền C** — tiện tối đa nhưng không giảm an toàn.

| Lệnh (Mode A / Mode B) | Tác dụng & Chuỗi bước chạy tự động | Flags tiện lợi | Ví dụ dùng ngay |
| --- | --- | --- | --- |
| **`/dev-full <TASK-ID>`**<br>`geo-agent dev-full --task <ID>` | **1 lệnh chạy full cho Developer:** Tự chạy `Preflight` → `/qa` *(dừng nếu thiếu Q&A)* → `/plan` *(dừng chờ Dev duyệt 1 lần)* → `/gen-db` *(nếu có DB)* + OpenAPI Codegen → song song `/gen-be` \|\| `/gen-fe` toàn bộ chunks ≤300L → Merge → `/verify --mode inner` → `/review` → `/verify --mode pre-mr` → xuất gói MR. | `--scope be\|fe\|all` *(BE Dev chỉ chạy BE, FE Dev chỉ chạy FE)*<br>`--resume` *(chạy tiếp từ `state.json`)* | `/dev-full TASK-2026-042`<br>`/dev-full TASK-2026-042 --scope be` |
| **`/qa-full <TASK-ID>`**<br>`geo-agent qa-full --task <ID>` | **1 lệnh chạy full cho Tester / QA:** Tự phát hiện có sẵn file B1 chưa (có thì `ingest`, chưa thì `draft` rồi dừng chờ QA duyệt) → `/gen-fixture` → `/gen-test --scope all` (Testcontainers + B1 Gap-Fill + FE Screen Test) → `/verify-trace` (100% `Req→Code→Test`) → xuất **QA Sign-Off Report**. | `--scope be\|fe\|all`<br>`--mode auto\|ingest\|draft` | `/qa-full TASK-2026-042`<br>`/qa-full TASK-2026-042 --mode ingest` |

---

## 3. Scenario 1 — Vòng đời Đầy đủ Task `High` (`TASK-2026-042: PurchaseOrder`)

**Bối cảnh:** BA giao đặc tả `TASK-2026-042` (Quản lý Đơn mua hàng, mức rủi ro `High`, 6 yêu cầu `REQ-PO-001` → `REQ-PO-006`, có 2 bảng DB mới, phân quyền duyệt, Optimistic Locking).

### Bước 1 — Phase 0 & Gate 1: Soi điểm mơ hồ (Developer + BA)
Developer chạy:
```bash
/qa TASK-2026-042
```
**Ví dụ Output thực tế:**
```text
[Phase 0] manifest_builder.py  -> manifest.json (Design v2.3.1, Common v3.4.2, Risk=High)
[Phase 0] human_edit_lock.py   -> 0 manual edits on base branch develop@e4f89a2
[Phase 1] gate1-qa-analyzer    -> Analyzed 01-design-spec.md, 02-acceptance-criteria.md, 05-api-spec-openapi.yaml

[PAUSED_FOR_CONFIRMATION] Phát hiện 4 điểm Cần xác nhận (đã lưu .ai/workspace/TASK-2026-042/gate1-qa.md):
  [Q-01] Quy tắc reset số thứ tự poNumber (PO-YYYYMM-NNNN) đầu tháng & xử lý concurrency?
  [Q-02] Làm tròn totalAmount theo từng dòng hàng hay sau khi cộng tổng?
  [Q-03] expectedDeliveryDate có bắt buộc >= ngày hiện tại (UTC) khi tạo DRAFT?
  [Q-04] Đơn trạng thái SUBMITTED có được sửa dòng hàng không?

Action required: Gửi gate1-qa.md cho BA chốt vào 03-gate1-qa-resolved.md rồi chạy `/resume TASK-2026-042`.
```
👉 **BA** trả lời & chốt 4 câu hỏi vào `03-gate1-qa-resolved.md`. **Developer** chạy `/resume TASK-2026-042` để tiếp tục.

### Bước 2 — Gate 2: Lập & Duyệt Implementation Plan (Developer)
Developer chạy:
```bash
/plan TASK-2026-042
```
**Ví dụ Output thực tế:**
```text
[Phase 1B] Tree-sitter Impact Graph -> Touched modules: purchase (new), customer (read), inventory (read)
[Phase 1B] gate2-planner -> Generated gate2-plan.json (4 chunks, max 295 prod LOC/chunk):
  - chunk-1-db      (110 LOC) | V202612201000__create_purchase_orders_tables.sql
  - chunk-2-be-core (290 LOC) | 12 Java files in com.geo.erp.purchase.*
  - chunk-3-fe      (285 LOC) | 9 TS/TSX/i18n files in features/purchase-order/*
  - chunk-4-test    (295 LOC) | 5 BE/FE test & fixture files
[Guard] Schema check PASS: 0 files in geo-common/ or src/shared/.

Action required: Tech Lead kiểm tra gate2-plan.json và xác nhận duyệt Gate 2.
```
👉 **Developer / Tech Lead** kiểm tra nhanh danh sách file & độ dài chunk rồi bấm duyệt.

### Bước 3 — Wave 1 (Tuần tự): Khóa Contract DB/OpenAPI & B1/Fixtures (Developer + Tester)
1. **Developer** khóa Schema & Contract trước:
   ```bash
   /gen-db TASK-2026-042
   ```
   *(Sinh `V202612201000__create_purchase_orders_tables.sql`, chạy `SQLFluff` + Flyway dry-run, chạy `openapi-typescript` sinh sẵn TS Client 0-token, gắn tag `contract-base`)*.
2. **Tester (QA)** nạp file B1 đã viết sẵn (`09-b1-test-scenarios.md`) và sinh Fixtures **sau khi đã có DDL mới**:
   ```bash
   /gen-scenario TASK-2026-042 --mode ingest
   /gen-fixture TASK-2026-042 --scope all
   ```

### Bước 4 — Wave 2 (Song song): Sinh code BE & FE theo từng Chunk ≤300 LOC (Developer)
Orchestrator spawn 2 Worktree độc lập (`be` và `fe`) từ commit `contract-base`. Có thể chạy đồng thời ở 2 terminal/tab:
```bash
# Terminal 1 (Worktree BE)
/gen-be TASK-2026-042 --chunk chunk-2-be-core

# Terminal 2 (Worktree FE)
/gen-fe TASK-2026-042 --chunk chunk-3-fe
```
*(Mỗi lệnh tự chạy `Spotless`/`Prettier` 0-token + Fast Inner Verify trước khi commit chunk)*.

### Bước 5 — Wave 3: Merge, Post-Merge QA, Independent Review & Pre-MR Gate (Tester + Developer)
```bash
# 1. Tester chạy sinh Integration Test (Testcontainers) & Screen Test trên code BE+FE thật đã merge
/gen-test TASK-2026-042 --scope all

# 2. Chạy kiểm tra nhanh toàn nhánh tích hợp
/verify TASK-2026-042 --mode inner

# 3. Chạy Independent Two-Stage Reviewer (review riêng từng chunk commit ≤300L)
/review TASK-2026-042

# 4. Chạy Pre-MR Heavy Gate 1 lần duy nhất trước khi mở MR (Sonar + Full Testcontainers + Trace)
/verify TASK-2026-042 --mode pre-mr
```
**Ví dụ Output `/verify --mode pre-mr` & gói bàn giao Mục C:**
```text
[Pre-MR Gate] permission_guard.py --post  -> PASS (0 forbidden paths, 0 unapproved deps, max chunk = 290 LOC)
[Pre-MR Gate] req_trace_checker.py        -> PASS (6/6 Req-IDs covered: REQ-PO-001..REQ-PO-006 = 100%)
[Pre-MR Gate] Full Testcontainers (*IT)   -> PASS (14/14 tests passed, JaCoCo new code coverage = 88.4%)
[Pre-MR Gate] SonarQube Quality Gate      -> PASS (0 Blocker, 0 Critical, 0 Security Hotspot)
[Phase 5]     output_packager.py          -> Saved .ai/workspace/TASK-2026-042/output-report.md

=== BẢNG MAPPING REQUIREMENT → CODE → TEST ===
| Req ID     | Code (Symbol)                                      | Test Case                              | Status  |
| REQ-PO-001 | PurchaseOrderServiceImpl.create, PurchaseOrderForm | TC-PO-01, TC-PO-02, TC-PO-03, TC-PO-10 | COVERED |
| REQ-PO-002 | PurchaseOrderServiceImpl.search, POListPage        | TC-PO-04                               | COVERED |
| REQ-PO-003 | PurchaseOrderServiceImpl.submit/approve            | TC-PO-05, TC-PO-06, TC-PO-07, TC-PO-11 | COVERED |
| REQ-PO-004 | PurchaseOrderServiceImpl.cancel                    | TC-PO-08                               | COVERED |
| REQ-PO-005 | PurchaseOrderEntity.@Version                       | TC-PO-09                               | COVERED |
| REQ-PO-006 | PurchaseOrderListPage, PurchaseOrderDetailPage     | TC-PO-10, TC-PO-11                     | COVERED |
Điểm Cần xác nhận: Không có.
```

---

## 4. Scenario 2 — Vòng đời Fast-Track Task `Low` (`TASK-2026-045: Product.category`)

**Bối cảnh:** Thêm cột `category` vào `products` và thêm dropdown lọc trên `ProductListPage` (`risk_level: Low`, `b1_required: false`, ~140 LOC).

Developer chỉ cần chạy **1 lệnh gộp**:
```bash
/run-task TASK-2026-045 --until pre-mr
```
* **Điểm khác biệt tự động nhờ Risk-First Routing:**
  - Bỏ qua bước yêu cầu file B1 từ QA.
  - Gate 1 chạy nhanh (0 điểm mơ hồ → đi thẳng Gate 2 Plan 2 chunks nhỏ `20 LOC DB` + `140 LOC BE/FE/Unit`).
  - Sau khi Dev bấm duyệt Plan, hệ thống tự chạy DB → BE/FE → Merge → Unit Test → Stage 1 Review nhẹ → Pre-MR Verify → xuất MR Package.

---

## 5. Scenario 3 — MR Review Feedback & Bảo vệ Phần Sửa Tay (Fast-Path `/patch`)

**Bối cảnh (lấy từ `08-current-source-context.md` & `11-previous-round-feedback.md`):**
Sau MR #418 vòng 1, Tech Lead trực tiếp sửa tay hàm `approve()` (dòng `82–104` của `PurchaseOrderServiceImpl.java`) để tối ưu lock, rồi để lại 2 review comments:
1. Bổ sung kiểm tra `customerType IN ('SUPPLIER','BOTH') && status == ACTIVE` ở dòng `48–55` + viết test `TC-PO-02`.
2. Đổi nút `"Thêm dòng hàng"` đang hardcode ở `PurchaseOrderForm.tsx` sang `t('actions.addItem')`.

Developer chạy **Fast-Path `/patch`**:
```bash
/patch TASK-2026-042 --feedback tasks/TASK-2026-042-purchase-order/11-previous-round-feedback.md
```
**Ví dụ Output thực tế:**
```text
[Fast-Path /patch] Skipping Gate 1 & Gate 2 (MR feedback mode)
[AST Lock] human_edit_lock.py -> Locked symbol: PurchaseOrderServiceImpl.approve() [sha256:8c4f1a...]
[Patcher]  Comment #1 -> Updated PurchaseOrderServiceImpl.validateSupplier() + added TC-PO-02
[Patcher]  Comment #2 -> Replaced hardcoded text in PurchaseOrderForm.tsx + updated vi.json, en.json
[Verify]   Spotless + Prettier + Fast Inner Verify -> PASS (0 errors)
[Guard]    AST Symbol-Hash Check -> PASS (PurchaseOrderServiceImpl.approve() untouched 100%)
[Pre-MR]   Full Verify -> PASS. Ready to push update to MR #418.
```
👉 **Lưu ý quan trọng:** Dù AI thêm dòng import mới ở đầu file làm dịch số dòng của hàm `approve()` từ `82–104` xuống `85–107`, **AST Symbol-Hash Lock vẫn nhận diện chính xác hàm không bị sửa** (0 false positive), còn nếu AI lỡ sửa 1 dòng bên trong `approve()`, `permission_guard.py` sẽ **HARD REJECT** ngay lập tức!

---

## 6. Scenario 4 — Xử lý Sự cố, Guardrails & Escalation

### 6.1. Gặp điểm mơ hồ giữa chừng ở Chunk 2 (Pause & Resume)
* Khi `backend-generator` phát hiện mâu thuẫn chưa có trong Q&A Gate 1, agent **không tự đoán**, tự động lưu `state.json = PAUSED_FOR_CONFIRMATION` (giữ nguyên các chunk đã xong) và in câu hỏi **"Cần xác nhận"**.
* Sau khi BA cập nhật câu trả lời, Dev chỉ cần gõ `/resume TASK-2026-042` để chạy tiếp đúng chunk đang dở.

### 6.2. Pre-Tool Runtime Hook chặn vi phạm Ma trận quyền
Ví dụ nếu agent cố gắng sửa file trong `geo-common` hoặc thêm thư viện ngoài whitelist `A1/04-allowed-dependencies.json`:
```text
[PRE-TOOL HOOK BLOCKED] Action denied before execution!
  - Rule violated : C.3 Permission Matrix (forbidden_paths: backend/geo-common/**)
  - Attempted tool: edit_file("backend/geo-common/.../GeoErrorCode.java")
  - Required action: Dừng sửa Common; kiểm tra A3/04-known-issues-workarounds.md hoặc ghi vào danh sách 'Cần xác nhận'.
```

### 6.3. Lỗi Build / Testcontainers hoặc Conflict vượt quá 3 vòng
* Khi `patch-fixer` thử sửa 3 lần liên tiếp vẫn fail (dựa trên Structured XML/JSON Error Report có giữ nguyên `Caused by:` sâu nhất), hệ thống **tự động dừng** (tránh đốt token vô ích), giữ nguyên nhánh hiện tại và xuất file `escalation-report.md` kèm nguyên nhân gốc cuối cùng để Developer tiếp quản xử lý thủ công.

---

## 7. Playbook & Checklist Review cho Team

### 7.1. Checklist cho BA (Khi chốt Gate 1 `gate1-qa.md`)
- [ ] Mọi câu hỏi đều có câu trả lời dứt khoát (không dùng từ mơ hồ như *"tùy trường hợp"*, *"xử lý hợp lý"*).
- [ ] Đã chốt rõ quy tắc làm tròn tiền tệ, múi giờ (UTC), điều kiện chuyển trạng thái và mã lỗi HTTP tương ứng.

### 7.2. Checklist cho Developer / Tech Lead (Khi duyệt Gate 2 `gate2-plan.json` & Review MR)
* **Tại Gate 2 Plan (2 phút):**
  - [ ] Mỗi chunk ước tính **≤ 300 prod LOC** và không chồng chéo file giữa BE và FE.
  - [ ] `allowed_files` không chứa file nào trong `geo-common/` hay `src/shared/`.
  - [ ] Đúng mức rủi ro (`Low`/`Medium`/`High`) và có đánh dấu rõ có cần DB Migration hay không.
* **Khi Review MR đầu ra của AI (5 phút):**
  - [ ] Xem `output-report.md`: **Pre-MR Gate PASS 100%** và bảng `Req → Code → Test` đạt **100%**.
  - [ ] Đọc `review-report.md` của Independent `two-stage-reviewer` xem có lưu ý bảo mật/concurrency nào không.
  - [ ] Review từng chunk commit (~300 LOC) tập trung vào **logic nghiệp vụ, transaction boundary, và tính dễ đọc** (không cần soi lỗi style/import vì đã có Spotless/Prettier/ArchUnit/ast-grep chặn).

### 7.3. Checklist cho Tester / QA (Khi chốt B1 & Nghiệm thu Wave 3)
- [ ] File B1 bao phủ đủ: Happy path, Boundary (0, max length, decimal rounding), Negative (mã lỗi 400/403/409/422), và Soft-delete isolation.
- [ ] Kết quả `/verify-trace <TASK-ID>` đạt **100%** (mọi `REQ-XX-NNN` đều gắn `[REQ-XX-NNN]` trong test thực sự chạy xanh trên Testcontainers / Vitest).
- [ ] Kiểm tra test không mock giả tạo các luồng chính ở Integration Test (chạy PostgreSQL thật qua Testcontainers).
