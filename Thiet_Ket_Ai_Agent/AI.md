# Thiết Kế Kiến Trúc Bộ Enterprise Coding Agent (V2)

> **Tài liệu liên kết:**
> - Đầu vào & ràng buộc gốc (bất biến): [Requirement .md](./Requirement%20.md)
> - Bản vẽ Kiến trúc Thi công gồm 3 sheet (`High-Level Architecture` · `Low-Level Architecture (Detailed)` · `Sequence Diagram (End-to-End)`): [coding-agent-architecture.drawio](./coding-agent-architecture.drawio)
> - Hướng dẫn Sử dụng Dự kiến & Playbook (14 lệnh, 4 Scenario thực tế, Review Checklists): [USER_GUIDE.md](./USER_GUIDE.md)

---

## 1. Phân tích sâu bài toán & 8 Rủi ro Cốt lõi (Từ `Requirement .md`)

Từ [Requirement .md](./Requirement%20.md), đây là bài toán **Brownfield Enterprise Engineering** (**Java / Spring Boot + React / TypeScript + PostgreSQL + Common Framework nội bộ**) với đầu vào lớn (`A1–A6`, `B`, `C`) và yêu cầu kỷ luật chặt chẽ (Gate 1/2, Risk `Low/Medium/High`, ~300 LOC/chunk, truy vết `Requirement ID → Code → Test`, cấm sửa Common, cấm ghi đè phần sửa tay, cấm tự quyết nghiệp vụ).

| # | Rủi ro thực tế nếu thiết kế sai | Nguyên nhân gốc | Giải pháp triệt để trong Kiến trúc V2 |
| :---: | --- | --- | --- |
| 1 | **Gãy DAG khi chạy song song Test với BE/FE** | Worktree Test không có code BE/FE nên không compile được, không đọc được diff, và đụng TDD Unit Test với BE | **2-Wave DAG:** Wave 1 khóa Contract (DB nếu có + OpenAPI Codegen + B1/Fixture) → Wave 2 song song `BE (+Unit)` \|\| `FE (+Unit)` → Wave 3 hậu Merge chạy QA Integration (`Testcontainers` + B1 Gap-Fill) |
| 2 | **Context Rot, Nổ Token & Lệch Contract BE↔FE** | Biên dịch toàn bộ context quá sớm; để LLM tự viết tay DTO/TS types từ OpenAPI; nhồi cả repo Common | **JIT Context Compiler** (chỉ compile lúc gọi skill) + **0-Token OpenAPI Codegen** (`openapi-typescript`/`orval`) + **Hybrid Common Stub** (BE `-sources.jar`/`javap` + FE `.d.ts`/Props) |
| 3 | **Vỡ Human-Edit Lock khi lệch dòng / format** | Khóa bằng `line_ranges` (`git diff --unified=0`) vỡ ngay khi thêm import, chạy Prettier, squash commit, hoặc Round 1 | **AST Symbol-Hash Lock (Tree-sitter):** Hash nội dung chuẩn hóa (bỏ whitespace) theo từng method/class/component, so từ `merge-base` (chạy tốt ngay từ Round 1) |
| 4 | **Nổ RAM `jdtls × 4` & Phình công cụ** | Chạy Language Server `jdtls` (1.5–4GB RAM) trên nhiều worktree song song + 5 bộ parse chồng chéo | **Core 2 tầng gọn nhẹ:** Tree-sitter thống nhất + Compiler thật (`mvn`/`tsc`) + `ast-grep`/`ArchUnit`; Serena LSP chỉ dùng **tùy chọn 1 instance read-only/bounded** |
| 5 | **Mất `Caused by:` trong log Java & Vòng fix chậm** | Cắt log thô mất root cause cuối stacktrace Spring Boot; chạy SonarQube và format lỗi bằng AI trong inner loop | **0-Token Auto-Formatter** (`Spotless`/`Prettier`/`eslint --fix`) + **Structured Report Parser** (đọc JUnit XML / Checkstyle XML / ESLint JSON / Vitest JSON, giữ `Caused by:` sâu nhất) + tách **Fast Inner Loop** vs **Pre-MR Sonar Gate** |
| 6 | **Lỗ hổng Bảo mật & Prompt Injection** | Chỉ kiểm tra hậu kiểm (`permission_guard.py`) là quá muộn nếu agent chạy lệnh phá hoại hoặc gửi secret ra LLM API | **Defense-in-Depth:** **Pre-Tool Runtime Hook** (chặn lệnh cấm/ghi ngoài scope ngay lúc chạy) + **Secret/PII Scrubber** trước khi gửi LLM + Post-Execution Guard |
| 7 | **Đứt gãy khi Stop-and-Ask giữa chừng** | AI gặp điểm mơ hồ ở Chunk 2 phải dừng hỏi BA nhưng không có state lưu lại → phải chạy lại từ đầu | **Resumable State Machine (`state.json`):** Hỗ trợ trạng thái `PAUSED_FOR_CONFIRMATION` → `RESUME` ngay tại chunk đang dở |
| 8 | **Làm bẩn tài liệu dự án thật & Lệch ID Skill** | Nhét metadata AI (`applies_to`) vào `docs/` của dự án; gõ lệch tên skill (`backend-gen` vs `backend-generator`) | **Canonical Registry (`.ai/registry.json`)** nằm hoàn toàn trong `.ai/` map `skill_id → path tài liệu dự án`, được `doc_linter.py` kiểm tra cứng |

---

## 2. Tổng hợp Tinh hoa Open-Source & Bộ Công cụ Tối giản V2

Nguyên tắc: **Tinh gọn tối đa — 1 công cụ chuẩn cho mỗi vai trò**, phân rõ **Core bắt buộc** và **Optional mở rộng**:

| Nhóm | Nguồn / Công cụ | Tác dụng cốt lõi | Cách Customize & Tuning vào Dự án |
| --- | --- | --- | --- |
| **Workflow & Skills** | `obra/superpowers` + `addyosmani/agent-skills` + `OpenSpec` | Mandatory skill routing, Socratic Gate (Gate 1), micro-task plan ~300L (Gate 2), TDD, Verification-Before-Completion, Two-Stage Review độc lập, **Anti-Rationalization Table**, Delta-Spec | • `SKILL.md` mỏng (<120 dòng), map vào `.ai/registry.json`.<br>• Hỗ trợ `Risk-First Routing` (`Low` rút gọn ngay từ Phase 0).<br>• Hỗ trợ cả 2 chế độ B1 (nhập file QA viết sẵn hoặc nháp để QA duyệt). |
| **Core Code Intel (Bắt buộc)** | **`Tree-sitter`** (1 engine đa năng) + **`ast-grep`** + **`ArchUnit`** + Compiler thật (`mvn`/`tsc`) | Parse AST 0-token cho RepoMap, Impact Graph 1–2 hop, **AST Symbol-Hash Human-Edit Lock**, Traceability, và bắt Anti-pattern A2 + luật layer/Common | Thống nhất 1 thư viện Tree-sitter thay vì cài 5 tool chồng chéo; để Compiler thật kiểm tra type thay vì nhân bản LSP. |
| **Code Intel (Optional)** | **`Serena MCP`** (`jdtls` / `tsserver`) | Tra cứu `find_symbol` / `get_references` chính xác kiểu dữ liệu trên codebase cực lớn | **Bounded 1-instance read-only** trên base repo (tuyệt đối không spawn 4 `jdtls` trên 4 worktree gây OOM). |
| **Contract & DB (0 Token)** | **`openapi-typescript` / `orval`** + **`oasdiff`** + **`SQLFluff`** + Hibernate `ddl-auto=validate` | Tự sinh TS types/API client từ OpenAPI (0 token LLM), kiểm tra breaking change API, lint SQL migration và đối khớp Entity ↔ DDL | Triệt tiêu ~40% lỗi lệch contract BE↔FE và lỗi sai tên cột DB ngay ở Wave 1. |
| **Auto-Format & Structured Logs** | **`Spotless`** (BE) + **`Prettier` / `eslint --fix`** (FE) + **Structured XML/JSON Parser** | Tự sửa 100% lỗi style với 0 token; đọc JUnit XML, Checkstyle XML, ESLint JSON, Vitest JSON và trích đúng `Caused by:` gốc | Thay thế hoàn toàn việc phụ thuộc binary ngoài cắt log mù; giảm 90–98% token lỗi build/test. |
| **Security & Isolation** | **Pre-Tool Hook** + **Secret Scrubber** (`gitleaks`/regex) + **`git worktree`** + **`Testcontainers`** | Chặn lệnh nguy hiểm thời gian thực, lọc token/password/PII trước khi gọi LLM, cô lập worktree & container | Cấu hình `TESTCONTAINERS_HUB_IMAGE_NAME_PREFIX` (Corporate Registry mirror) và `withReuse(true)` cho máy Dev. |

---

## 3. Kiến trúc Tổng thể & End-to-End Flow V2 (Phase 0 → Phase 5)

Đánh số Phase thống nhất **1-1** giữa `AI.md` và Sheet 3 của [coding-agent-architecture.drawio](./coding-agent-architecture.drawio):

### 3.1. Luồng Tổng thể (Risk-First · 2-Wave DAG · Iterative Chunk Loop · Pause/Resume)

```mermaid
flowchart TD
    START("Input Task B + Risk Level + Project Docs A1-A6 + Governance C") --> P0["Phase 0: Preflight, Manifest, AST Human-Edit Lock & Risk Router (Script)"]
    P0 --> RISK{"Risk Level (Input B)?"}

    RISK -->|"Low"| G1_LOW["Phase 1 (Fast): Quick Gate 1 & 1-Chunk Plan (Dev Duyệt)"]
    RISK -->|"Medium / High"| G1["Phase 1A: Gate 1 - gate1-qa-analyzer (JIT Context)"]

    G1 --> Q_CHK{"Có điểm mơ hồ / thiếu?"}
    Q_CHK -->|"Có"| PAUSE["PAUSED_FOR_CONFIRMATION (state.json) → Chờ BA chốt 'Cần xác nhận'"]
    PAUSE -->|"BA chốt Q&A → RESUME"| G2
    Q_CHK -->|"Không"| G2["Phase 1B: Gate 2 - gate2-planner (Chunks ≤300L, File Ownership)"]

    G2 --> P_APP{"Dev duyệt Plan?"}
    P_APP -->|"Sửa"| G2
    P_APP -->|"Đã duyệt"| W1
    G1_LOW --> W1

    W1["Phase 2 (Wave 1 - Sequential Contract Lock): DB Migration (nếu có) → OpenAPI Lock + 0-Token Codegen → B1 Ingest/Draft & Fixtures"] --> WT["Staged Worktree Spawn (be, fe từ Contract Commit)"]

    WT --> BE_LOOP["Phase 3A (Wave 2 - Parallel): backend-generator (Chunk Loop ≤300L + Unit TDD + Fast Verify)"]
    WT --> FE_LOOP["Phase 3B (Wave 2 - Parallel): frontend-generator (Chunk Loop ≤300L + Component Unit + Fast Verify)"]

    BE_LOOP --> MERGE["Phase 4A: Dependency-Ordered Merge + conflict-resolver"]
    FE_LOOP --> MERGE

    MERGE --> QA_W3["Phase 4B (Wave 3 - Post-Merge): test-generator (Testcontainers IT + B1 Gap-Fill trên Code thật)"]
    QA_W3 --> REV["Phase 4C: Independent two-stage-reviewer (Per-Chunk Commit: Spec → Quality)"]
    REV -->|"Issues"| FIX["patch-fixer (AST Human-Edit Lock, ≤3 vòng)"]
    FIX --> INNER["Fast Inner Verify (Auto-Format + Structured XML/JSON Parser)"]
    INNER -->|"Pass"| REV
    INNER -->|"Vượt 3 vòng"| ESC["PAUSED / Escalate Dev"]

    REV -->|"Pass"| PREMR["Phase 4D: Pre-MR Gate (SonarQube + Full Testcontainers + Permission Guard + Req-Trace)"]
    PREMR -->|"Fail"| FIX
    PREMR -->|"Pass 100%"| P5["Phase 5: output_packager.py (Diff/Patch + File List + Req→Code→Test + Điểm Cần Xác Nhận)"]
```

### 3.2. Luồng Fast-Path `/patch` (Feedback vòng trước — KHÔNG vòng lại Gate 1/2)

```mermaid
flowchart LR
    FB["MR Review Comments + Manual Human Commits"] --> HLOCK["Script: human_edit_lock.py (AST Symbol-Hash từ merge-base)"]
    HLOCK --> JIT["Script: context_compiler.py (JIT Patch Packet + Secret Scrubber)"]
    JIT --> PATCH["AI: patch-fixer (Chỉ sửa theo comment, Pre-Tool Hook chặn đụng vùng khóa)"]
    PATCH --> FAST["Fast Inner Verify (Auto-Format + Unit + Structured Parser)"]
    FAST -->|"Pass"| PREMR2["Pre-MR Gate (Sonar + Full IT + Permission Guard + Trace)"]
    PREMR2 -->|"Pass"| OUT2["Update MR Branch + Patch Report"]
```

---

## 4. Phân tách Deterministic Script vs AI Agent (Ma trận Trách nhiệm V2)

| Hạng mục / Bước | Thực hiện bởi | Công cụ / Script cụ thể |
| --- | :---: | --- |
| Sinh `manifest.json` + **Manifest Drift Detector** (cảnh báo nếu Design/Common đổi SHA giữa chừng) | **Script (0 Token)** | `manifest_builder.py` |
| Tính **AST Symbol-Hash Lock** bảo vệ phần người đã sửa tay (cả Round 1 & Re-patch) | **Script (0 Token)** | `human_edit_lock.py` (Tree-sitter + `git merge-base`) |
| Trích xuất **Common Stub BE** (`-sources.jar` / `javap` bytecode + `@Deprecated`) & **Shared UI Stub FE** (`.d.ts`/Props) | **Script (0 Token)** | `common_stub_extractor.py` |
| Cắt DDL theo đúng bảng liên quan của task | **Script (0 Token)** | `schema_indexer.py` |
| Biên dịch **JIT Scoped Context Packet** (đọc `.ai/registry.json`, lọc Secret/PII, đính kèm ảnh Wireframe) | **Script (0 Token)** | `context_compiler.py` |
| **Pre-Tool Runtime Hook** (chặn tức thời ghi ngoài `allowed_files`, sửa `common/`, lệnh shell nguy hiểm) | **Script (0 Token)** | `permission_guard.py --mode pre-tool` |
| Sinh TS types/client cứng từ OpenAPI Spec | **Script (0 Token)** | `openapi-typescript` / `orval` |
| Auto-format 100% lỗi style trước khi chạy Lint/AI Fix | **Script (0 Token)** | `Spotless` (BE), `Prettier` + `eslint --fix` (FE) |
| Chạy Fast Inner Loop & Pre-MR Gate + **Structured Report Parser** (đọc XML/JSON, giữ `Caused by:`) | **Script (0 Token)** | `verify_runner.py` |
| Kiểm tra Ma trận quyền (post-check), Chunk ≤300 prod LOC, & Truy vết `Req→Code→Test` | **Script (0 Token)** | `permission_guard.py --mode post`, `req_trace_checker.py` |
| Soi điểm mơ hồ Design/AC (Gate 1), Lập Plan chia chunk (Gate 2) | **AI Agent** | `gate1-qa-analyzer`, `gate2-planner` |
| Sinh code DB Migration (khi có), BE, FE, B1/Fixtures, QA Integration Test | **AI Agent** | `db-migration-generator`, `backend-generator`, `frontend-generator`, `test-scenario-b1`, `test-data-generator`, `test-generator` |
| Giải quyết Merge Conflict ngữ nghĩa, Targeted Patch, Independent Two-Stage Review | **AI Agent** | `conflict-resolver`, `patch-fixer`, `two-stage-reviewer` |

---

## 5. Chiến lược Đọc Code Lớn (Gọn nhẹ · Chống OOM trên Worktree)

Thay vì chạy 5 engine chồng chéo và nhân bản `jdtls` trên 4 worktree (gây 6–12GB RAM & cold-start 1–2 phút), V2 chuẩn hóa mô hình **2 Tầng Core + 1 Tầng Optional**:

1. **Tầng 1 Core — Unified Tree-sitter Engine (0 Token, <100MB RAM):**
   - Một nền tảng Tree-sitter duy nhất đảm nhiệm 4 việc: (a) **RepoMap** (chữ ký module/class/interface); (b) **Local Call/Import Subgraph** (1–2 hop cho Gate 2 Impact Analysis); (c) **AST Symbol-Hash** cho `human_edit_lock.py`; (d) **Symbol Verification** cho `req_trace_checker.py`.
2. **Tầng 2 Core — Compiler-Authoritative + Structural Rules (0 Token):**
   - Để `mvn test-compile`, `tsc --noEmit`, `ArchUnit` và `ast-grep` xác thực 100% tính đúng đắn về type, layer và anti-pattern A2 (nhanh, chính xác tuyệt đối, không cần giữ LSP server trên từng worktree).
3. **Tầng 3 Optional — Bounded Serena MCP (1 Instance Read-Only):**
   - Chỉ bật 1 instance `Serena MCP` (`jdtls`/`tsserver`) trỏ vào base repo ở chế độ **read-only** để hỗ trợ `gate2-planner` hoặc khi cần tra cứu call-hierarchy sâu trong dự án >500k LOC. **Tuyệt đối không nhân bản `jdtls` cho mỗi worktree.**

---

## 6. Kiến trúc 2-Wave DAG, Staged Worktrees, Multi-Repo & AST Human-Edit Lock

### 6.1. Giải quyết triệt để mâu thuẫn Song song & Chunking

* **Wave 1 (Tuần tự — Khóa Contract):**
  - *Nếu task có Thay đổi DB:* chạy `db-migration-generator` (validate bằng `SQLFluff` + Flyway dry-run) → commit `contract-base`. Nếu task **không đổi DB**, bỏ qua bước này và dùng trực tiếp `BASE_COMMIT`.
  - Khóa `OpenAPI Spec` (`oasdiff`) → chạy **0-Token Codegen** (`openapi-typescript`) tạo sẵn TS types/client vào `contract-base`.
  - *Nếu Risk = Medium/High:* nạp file **B1 Test Scenario do Tester viết sẵn** (nếu đã có) hoặc chạy `test-scenario-b1` tạo nháp cho Tester duyệt → chạy `test-data-generator` **sau khi đã có DDL mới** để sinh Fixtures.
* **Wave 2 (Song song — Staged Worktree Spawning + Iterative Chunk Loop):**
  - Chỉ sau khi `contract-base` đã khóa, `worktree_manager.py` mới tạo **2 worktree song song** từ `contract-base`: `.worktrees/<TASK>-be` và `.worktrees/<TASK>-fe` (dùng hardlink/shared Maven local repo `~/.m2` & npm cache, tránh symlink `node_modules` gây lỗi `EPERM` trên Windows).
  - Trong mỗi worktree, lặp **từng chunk (`for chunk in plan.chunks`)** giữ kích thước **≤ 300 dòng production** (không tính file auto-generated): sinh code + Unit Test (TDD) → Auto-format 0-token → Fast Inner Verify → commit riêng từng chunk.
* **Wave 3 (Hậu Merge — QA Integration & Independent Review):**
  - `merge_queue.py` thực hiện dry-run merge (`DB/Contract → BE → FE`) vào nhánh tích hợp `ai/<TASK-ID>/integration`. Nếu conflict ngoài vùng Human-Edit → gọi `conflict-resolver`.
  - Chạy `test-generator` **trên nhánh đã merge có đủ code BE + FE thật** để sinh Integration Test (`Testcontainers`), B1 Gap-Fill và FE Screen Test (0 xung đột với Unit Test BE, compile 100%!).
  - `two-stage-reviewer` (độc lập, context sạch) review **theo từng chunk commit (~300 LOC)**, sau đó chạy **Pre-MR Gate** (SonarQube + Full Testcontainers).

### 6.2. Nâng cấp AST Symbol-Hash Human-Edit Lock (Chống vỡ khi lệch dòng)

Thay vì lưu `(file, line_ranges)`:
1. `human_edit_lock.py` dùng `git diff $(git merge-base develop HEAD)..HEAD` (hoạt động ngay cả ở **Round 1** khi Dev đã sửa tay sẵn trước khi gọi AI, không cần `AI_PREV_COMMIT`).
2. Với mỗi file có chỉnh sửa thủ công, Tree-sitter trích xuất các AST nodes (`method_declaration`, `class_declaration`, `function_declaration`, `export_statement`) bị chạm và tính `sha256(normalize_whitespace(node.text))` lưu vào `human-edits.lock.json`.
3. Khi kiểm tra diff mới của AI: nếu một symbol bị khóa có `hash` thay đổi mà không có MR review comment chỉ định trực tiếp symbol đó → **HARD REJECT**. (Thêm import ở đầu file hoặc chạy Prettier/Spotless sẽ **không** làm đổi AST hash → 0 false positive!).

### 6.3. Hỗ trợ cả Monorepo & Multi-Repo (`.ai/repos.json`)

Mặc định dự án chạy trên **Monorepo** (`be/`, `fe/`, `db/`). Khi tách **Multi-repo**, chỉ cần khai báo `.ai/repos.json`:
```json
{
  "mode": "multi-repo",
  "repos": {
    "backend":  { "path": "../geo-erp-be", "base_branch": "develop", "build_cmd": "./mvnw test-compile" },
    "frontend": { "path": "../geo-erp-fe", "base_branch": "develop", "build_cmd": "npm run typecheck" },
    "common":   { "path": "../geo-common", "read_only": true }
  }
}
```
Mỗi repo có `base_commit` riêng trong `manifest.json` và worktree riêng trong `worktree_manager.py`.

---

## 7. Chiến lược Tối ưu Token & Context Engineering V2

| # | Kỹ thuật tối ưu V2 | Cơ chế triển khai | Hiệu quả |
| :---: | --- | --- | :---: |
| 1 | **JIT Scoped Context Compiler** | Chỉ compile packet ngay trước khi gọi từng skill theo `.ai/registry.json` (có Secret Scrubber + đính kèm ảnh Wireframe cho FE nếu có) | Giảm 80–90% input doc tokens; 0 đọc lan |
| 2 | **0-Token OpenAPI Contract Codegen** | Dùng `openapi-typescript` / `orval` sinh sẵn TS types/client từ OpenAPI thay vì nhờ LLM viết | Cắt 100% token boilerplate API & giảm 40% lỗi lệch contract |
| 3 | **Hybrid Common Stub (BE + FE)** | BE: ưu tiên `-sources.jar`, fallback `javap` bytecode + gắn cờ `@Deprecated`. FE: trích `.d.ts` Props & JSDoc từ shared components | Giảm 95% token tham chiếu Common BE & FE |
| 4 | **0-Token Auto-Format trước Verify** | Chạy `Spotless` (Java) & `Prettier`/`eslint --fix` (TS) tự động trước khi kiểm tra lỗi | Loại bỏ hoàn toàn vòng lặp AI tốn token chỉ để sửa format |
| 5 | **Structured Report Parser (thay RTK mù)** | Đọc thẳng `target/surefire-reports/*.xml`, `checkstyle-result.xml`, `eslint.json`, `vitest.json` — giữ nguyên dòng `Caused by:` sâu nhất & file:line | Giảm 90–98% token log lỗi, **0% mất root cause Java** |
| 6 | **Progressive Disclosure 3 tầng + Ephemeral Reset** | Metadata (~20 tok) → `SKILL.md` (<120 dòng) → `references/` on-demand; lưu artifact ra `.ai/workspace/<TASK>/` và reset context sau mỗi phase | Tránh Context Rot 100%, giữ context <40% limit |
| 7 | **Prompt Caching + Model Tiering** | Prefix tĩnh hưởng Prompt Cache; Model Pro cho Gate 1/2, BE, Review, Debug; Model Flash cho Fixture, Boilerplate, i18n | Giảm 40–60% chi phí vận hành |

---

## 8. Tổ chức Hệ thống `.ai/` Độc Lập (Zero Project-Doc Pollution) & Canonical Registry

**Nguyên tắc quan trọng:** Tài liệu dự án (`docs/` hoặc `Requirement/`) là tài liệu **thuần kỹ thuật của đội dự án**, **KHÔNG** nhét metadata AI vào bên trong. Toàn bộ ánh xạ nằm tập trung trong `.ai/registry.json`!

### 8.1. Cấu trúc thư mục chuẩn (`.ai/` — Đồng bộ 100% với `.drawio`)

```text
.ai/
├── AGENTS.md                        # Router tối giản (<100 dòng): Ma trận quyền, Stop-and-Ask, lệnh theo vai trò
├── registry.json                    # CANONICAL REGISTRY: Khóa cứng 11 Skill IDs ↔ Paths tài liệu dự án (A1–A6, B, C)
├── repos.json                       # Cấu hình Monorepo (mặc định) hoặc Multi-repo
├── manifest.template.json           # Template cho Manifest phiên bản (hỗ trợ multi-repo SHA)
├── skills/                          # ĐÚNG 11 SKILLS (8 Developer + 3 Tester/QA — ID khớp 100% registry.json)
│   ├── gate1-qa-analyzer/SKILL.md          # [Dev] /qa
│   ├── gate2-planner/SKILL.md              # [Dev] /plan
│   ├── db-migration-generator/SKILL.md     # [Dev] /gen-db (chỉ chạy khi có thay đổi DB)
│   ├── backend-generator/SKILL.md          # [Dev] /gen-be (Chunk Loop + Unit TDD)
│   ├── frontend-generator/SKILL.md         # [Dev] /gen-fe (Chunk Loop + Component Unit)
│   ├── conflict-resolver/SKILL.md          # [Dev] Xử lý merge conflict ngữ nghĩa
│   ├── patch-fixer/SKILL.md                # [Dev] /patch (Fast-Path MR Feedback & Debug ≤3 vòng)
│   ├── two-stage-reviewer/SKILL.md         # [Dev] /review (Independent Reviewer — tách biệt hoàn toàn)
│   ├── test-scenario-b1/SKILL.md           # [QA]  /gen-scenario (Ingest B1 có sẵn HOẶC nháp B1)
│   ├── test-data-generator/SKILL.md        # [QA]  /gen-fixture (Chạy sau DDL mới)
│   └── test-generator/SKILL.md             # [QA]  /gen-test (Wave 3 Post-Merge: Testcontainers + B1 Gap-Fill)
├── rules/                           # Deterministic rules (0 token)
│   ├── ast-grep/                    # Rules bắt Anti-pattern BE/FE (A2)
│   └── archunit/                    # Rules kiến trúc layer & Common API (A1/A3)
├── scripts/                         # ĐÚNG 12 SCRIPTS DETERMINISTIC (Khớp 100% .drawio)
│   ├── manifest_builder.py          # Sinh manifest.json + Drift Detector
│   ├── human_edit_lock.py           # AST Symbol-Hash Lock (Tree-sitter, từ merge-base)
│   ├── common_stub_extractor.py     # BE (-sources.jar / javap) + FE (.d.ts / Props) Stub
│   ├── schema_indexer.py            # Cắt DDL theo bảng liên quan của task
│   ├── context_compiler.py          # JIT Scoped Context Compiler + Secret Scrubber + Wireframe
│   ├── doc_linter.py                # CI check: registry.json, broken paths, SKILL.md ≤120 dòng
│   ├── worktree_manager.py          # Staged Git Worktree spawn/cleanup (Monorepo & Multi-repo)
│   ├── merge_queue.py               # Dependency-ordered dry-run merge (DB/Contract → BE → FE)
│   ├── permission_guard.py          # Pre-Tool Runtime Hook + Post-Execution Guard + ≤300 LOC
│   ├── req_trace_checker.py         # Sidecar AST + Test [REQ-ID] (+ optional inline @req)
│   ├── verify_runner.py             # Auto-Format + Fast Inner Loop / Pre-MR Gate + XML/JSON Parser
│   └── output_packager.py           # Đóng gói 4 phần Mục C + quản lý state.json Pause/Resume
└── workspace/                       # Ephemeral artifacts theo từng Task (gitignore)
    └── TASK-2026-042/
        ├── state.json               # Trạng thái State Machine (PAUSED_FOR_CONFIRMATION / RESUME)
        ├── manifest.json
        ├── human-edits.lock.json    # AST Symbol-Hash Lock
        ├── traceability-sidecar.json
        ├── gate1-qa.md
        ├── gate2-plan.json
        └── output-report.md
```

**Bộ lệnh vận hành theo vai trò (16 lệnh):**
* **Chạy trọn gói (One-Shot / Lazy Mode):** `/dev-full` *(full luồng Dev)* · `/qa-full` *(full luồng Tester)* · `/run-task <TASK-ID>` *(full cả Dev + QA)*
* **Developer (chạy lẻ từng bước):** `/qa` · `/plan` · `/gen-db` · `/gen-be` · `/gen-fe` · `/patch` · `/review`
* **Tester / QA (chạy lẻ từng bước):** `/gen-scenario` · `/gen-fixture` · `/gen-test` · `/verify-trace`
* **Dùng chung:** `/verify` *(Fast Inner / Pre-MR)* · `/resume <TASK-ID>`

### 8.2. Ma trận Reference-by-Need Đầy đủ 11 Skills (Trong `.ai/registry.json`)

| # | Canonical Skill ID | Tài liệu Dự án ĐƯỢC PHÉP Đọc | Task Input ĐƯỢC PHÉP Đọc | CẤM Đọc (Zero Context Bleed) |
| :---: | --- | --- | --- | --- |
| 1 | `gate1-qa-analyzer` | `A5` (Design guide, Glossary, Req-ID), `A1` overview | Design MD, AC, Spec API/UI (kèm ảnh Wireframe) | Source code chi tiết, Test guideline, Lint |
| 2 | `gate2-planner` | `A1`, `A3` stub summary, `A4` schema-index | Design, Q&A Gate 1, Spec API/UI, DB changes, Risk, Tree-sitter Impact Graph | Full source mẫu, Chi tiết test data |
| 3 | `db-migration-generator` | `A4` (DDL bảng liên quan, Quy ước DB, Migration rules) | Thay đổi DB của task, Plan (phần DB) | Guideline FE, Spec UI, Test FE, Common UI |
| 4 | `backend-generator` | `A1–A4` phần BE, `A2` source mẫu BE, `A3` BE Common Stub + Sample | Spec API, Plan (chunk BE), Q&A Gate 1, Generated Contract | Guideline FE, Spec UI, Source mẫu FE, Shared UI |
| 5 | `frontend-generator` | `A1–A2` phần FE, `A2` source mẫu FE, `A3` FE Shared Stub | Spec UI (+ Wireframe image), Generated TS API Client, Plan (chunk FE) | DDL Database, Migration rules, Common Java API |
| 6 | `test-scenario-b1` | `A5` (Glossary, Req-ID), `A6` test guideline | AC, Design MD, Q&A Gate 1, Spec API/UI, B1 có sẵn (nếu QA đã viết) | Source code chi tiết, Migration rules |
| 7 | `test-data-generator` | `A6` test data convention, `A4` DDL mới sau Wave 1 | B1 Test Scenarios đã chốt | Guideline FE/BE, Common Java API |
| 8 | `test-generator` | `A6` (Test guideline, Test mẫu, Test data convention) | AC, B1 đã chốt, Fixtures, **Code thật đã merge (Wave 3)** | Design gốc toàn văn, Quy tắc migration |
| 9 | `conflict-resolver` | `A1` overview, `C` Ma trận quyền | 3-way conflict markers + Intent 2 nhánh từ Plan + `human-edits.lock.json` | Toàn bộ docs/codebase ngoài file conflict |
| 10 | `patch-fixer` | `A2` guideline/anti-pattern liên quan lỗi, `A3` known-issues | Structured Error JSON, MR Feedback vòng trước, `human-edits.lock.json` | Tài liệu ngoài phạm vi lỗi |
| 11 | `two-stage-reviewer` | `A2` anti-patterns, `A5` req-id rules, `C` Ma trận quyền | AC, Q&A Gate 1, Plan, **Git Diff theo từng chunk (~300 LOC)** | Toàn bộ codebase ngoài chunk diff |

### 8.3. Cấu trúc chuẩn `SKILL.md` V2 (<120 dòng, có Anti-Rationalization & Stop-and-Ask)

```markdown
---
name: backend-generator
registry_key: backend-generator
model_tier: pro
description: >-
  Implement approved Backend Spring Boot chunks (≤300 prod LOC) with Unit Tests (TDD)
  following project A1-A4 guidelines and Common Stub. Use in Wave 2 inside Worktree BE.
  Do NOT use for DB migrations, Frontend UI, or modifying geo-common.
---

# Skill: Backend Generator

## 1. Strict Boundaries & Chunk Contract
- **File Ownership:** Chỉ tạo/sửa file trong `gate2-plan.json -> chunks[current].allowed_files`.
- **Chunk Size:** Giữ diff production **≤ 300 dòng** (tối đa 350 dòng).
- **Traceability:** Ghi mapping vào `traceability-sidecar.json` (và gắn `// @req(REQ-XX-NNN)` nếu `A5/req-id-rules.md` bật chế độ inline).

## 2. Core Workflow (Per Chunk)
1. Kiểm tra JIT Context Packet đã đủ `Spec API`, `Q&A Gate 1`, `Common Stub`, `Source mẫu BE`. Thiếu hoặc mâu thuẫn → **DỪNG NGAY**, set `state.json = PAUSED_FOR_CONFIRMATION`, ghi câu hỏi vào danh sách "Cần xác nhận".
2. Đọc symbol liên quan bằng Tree-sitter RepoMap (hoặc bounded Serena read-only).
3. Viết Unit Test trước (khi Risk = Medium/High) rồi hiện thực Controller/Service/Repo/DTO/Mapper theo đúng Source mẫu A2 & Common Stub A3.
4. Chạy `python .ai/scripts/verify_runner.py --mode fast-inner --scope be --chunk <id>` (tự chạy Spotless + compile + unit test + Checkstyle/ArchUnit/ast-grep + Structured XML Parser). Chỉ hoàn tất khi exit code = 0.

## 3. Anti-Rationalization Table
| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Spec không nói rõ field này, mình tự đoán default"* | **CẤM.** Chuyển `PAUSED_FOR_CONFIRMATION` và ghi "Cần xác nhận". |
| *"Sửa nhanh 1 hàm trong `geo-common` cho tiện"* | **CẤM TUYỆT ĐỐI.** Pre-Tool Hook sẽ chặn cứng. |
| *"Đoạn code người sửa tay trông dài, refactor lại"* | **CẤM.** AST Symbol-Hash Lock bảo vệ tuyệt đối. |
| *"Logic đơn giản, bỏ qua bước verify"* | **CẤM.** Bắt buộc có exit code = 0 từ `verify_runner.py`. |
```

---

## 9. Governance Defense-in-Depth, Traceability Sạch & Hạ tầng Enterprise

1. **Bảo vệ 2 lớp (Pre-Tool Hook + Post-Execution Guard):**
   - **Pre-Tool Runtime Hook:** Trước khi agent chạy bất kỳ tool ghi file hay lệnh shell nào, kiểm tra tức thời: path có nằm trong `allowed_files` không? Có chạm `geo-common/` hoặc `shared/` không? Lệnh shell có nằm ngoài allowlist (`git push --force`, `curl`, đọc `.env`) không? Vi phạm → **chặn trước khi thực thi**.
   - **Secret / PII Scrubber:** `context_compiler.py` quét regex/entropy (API key, JWT, password, connection string) và redact trước khi gửi context tới LLM.
   - **Post-Execution Guard:** Kiểm tra AST Symbol-Hash Lock, Dependency Whitelist (`allowed-dependencies.json`), Chunk ≤300 prod LOC, và 100% Req Traceability.
2. **Traceability Sạch & Linh hoạt (`req_trace_checker.py`):**
   - **Mặc định sạch:** Lưu bảng ánh xạ `REQ-ID → (file, symbol_name) → test_name` vào `traceability-sidecar.json` (xác thực symbol tồn tại bằng Tree-sitter AST) + bắt buộc thẻ `[REQ-XX-NNN]` / `@Tag("REQ-XX-NNN")` trong Test.
   - **Tùy chọn Inline:** Tự động bật kiểm tra `// @req(REQ-XX-NNN)` trong code production nếu dự án quy định trong `A5/03-requirement-id-rules.md`.
3. **Hạ tầng Enterprise (DB Rollback & Testcontainers):**
   - Flyway/Liquibase tuân thủ chính sách Expand & Contract + `-- ROLLBACK PLAN:`.
   - Testcontainers cấu hình `TESTCONTAINERS_HUB_IMAGE_NAME_PREFIX` trỏ Private Docker Registry nội bộ và bật `testcontainers.reuse.enable=true` ở máy Dev.

---

## 10. Chế độ Triển khai (Mode A / Mode B), Golden Eval Harness & Roadmap

### 10.1. Hai chế độ vận hành dùng chung 1 thư mục `.ai/`
* **Mode A — IDE / CLI Interactive *(Ưu tiên Phase 1–2)*:** Dev và Tester gọi trực tiếp `/qa`, `/plan`, `/gen-*`, `/verify`, `/patch` trong IDE/CLI (Antigravity / Claude Code / Cursor / Codex). Tận dụng giao diện người duyệt tự nhiên, chi phí dựng hạ tầng bằng 0.
* **Mode B — Headless CI / Server Orchestrator *(Phase 3–4)*:** Runner trên GitLab CI / GitHub Actions lắng nghe MR Webhook, gọi LLM API qua Model Router (Pro/Flash), tự đẩy nhánh `ai/<TASK-ID>/integration` và mở Draft MR.

### 10.2. Golden Eval Harness (Đảm bảo không suy giảm chất lượng khi sửa Skill)
* Dùng chính **Source mẫu chuẩn A2 (`Customer`)** và bộ bài test mẫu (`TASK-2026-042 High` + `TASK-2026-045 Low`) làm **Golden Benchmark**.
* Mỗi khi chỉnh sửa `SKILL.md` hoặc nâng cấp phiên bản LLM, chạy lại bộ eval để đo: **First-Pass Verify Rate (≥80%)**, **Tokens / 100 LOC**, **0% Scope/Human-Edit Violation**, **100% Req Traceability**, và **Thời gian Review MR**.

### 10.3. Lộ trình Rollout Thực tế (4 Giai đoạn)

| Giai đoạn | Chế độ | Deliverable trọng tâm |
| --- | :---: | --- |
| **Phase 1: MVP Core (Tuần 1–2)** | Mode A | `.ai/registry.json`, `AGENTS.md`, `manifest_builder.py`, `context_compiler.py` (JIT + Secret Scrubber), `permission_guard.py` (Pre-Tool + Post), `verify_runner.py` (Auto-format + Structured XML/JSON Parser), 4 Core Skills (`db`, `be`, `fe`, `test`). |
| **Phase 2: Gates, 2-Wave DAG & QA Cluster (Tuần 3–4)** | Mode A | `gate1-qa-analyzer`, `gate2-planner`, `test-scenario-b1`, `test-data-generator`, `common_stub_extractor.py` (BE+FE), `openapi-typescript` codegen, `state.json` Pause/Resume, `req_trace_checker.py`, `output_packager.py`. |
| **Phase 3: Parallel Worktrees & AST Lock (Tuần 5–6)** | Mode A → B | `worktree_manager.py` (Staged Spawn + `.ai/repos.json`), `merge_queue.py`, `conflict-resolver`, `patch-fixer`, `human_edit_lock.py` (Tree-sitter AST Symbol-Hash), `two-stage-reviewer`, Pre-MR Sonar Gate. |
| **Phase 4: CI Automation & Eval Tuning (Tuần 7+)** | Mode B | GitLab/GitHub MR Webhook Orchestrator, Golden Eval Harness trên Source mẫu A2, KPI Audit Dashboard & Continuous Rule Tuning. |
