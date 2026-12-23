---
name: two-stage-reviewer
registry_key: two-stage-reviewer
command: /review
phase: wave-3
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Review
project_agnostic: true
git_policy: human-owned
description: >-
  Independent Fresh-Context Adversarial Two-Stage Reviewer (Stage 1: Spec,
  Delta-Spec & Traceability -> Stage 2: Five-Axis Quality, Security, Performance
  & Structural Remedies) with Finding Precedence, Cannot-Verify-From-Diff, and
  Doubt-Theater Breaker. Use in Wave 3 AFTER inner verify passes.
---

# Skill: Independent Adversarial Reviewer (Wave 3 — `/review`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Phản biện độc lập diff thật đối chiếu Contract qua 2 tầng (Spec/Trace → Chất lượng 5 trục, OWASP Top 10:2025 & Performance) để chặn bug trước Pre-MR.
- **Dùng khi:** Sau khi chunk/branch đã **PASS** `verify_runner.py --mode inner`.
- **Không dùng khi:** Code còn lỗi compile/lint cơ bản hoặc cần tự sửa code (`patch-fixer`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chạy tách biệt khỏi lịch sử chat của coder/patcher; chỉ nạp **ARTIFACT** + **CONTRACT**, tuyệt đối **không** tin lời tự biện minh (`CLAIM`); review tối đa `~300` prod LOC (cấm gom diff `> 400` dòng một lần).
- **Human-Owned Git:** Chỉ đọc và xuất `review-report.md`; không tự sửa code hay chạy lệnh ghi Git.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Anti-patterns, Lint rules, Common release notes, REQ-ID rules, Output format, DoD, permission matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `02-acceptance-criteria.md`, `03-gate1-qa-resolved.md`, `04-gate2-implementation-plan.json`, git diff thật | Task workspace / Repo | **Bắt buộc** |
| Báo cáo tươi `verify_runner.py --mode inner` & `human-edits.lock.json` | Task workspace | Tùy chọn |
| Lịch sử chat/biện minh của coder, `test-data-convention` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Không thấy bằng chứng trong diff hoặc file nằm ngoài chunk diff → gắn nhãn **`Cannot verify from diff`**, tuyệt đối không tự suy đoán là an toàn.

## 3. Execution Workflow
1. **Nạp JIT Packet độc lập:** `python .ai/scripts/context_compiler.py --skill two-stage-reviewer --task <TASK-ID> --chunk <chunk-id>`.
2. **Áp dụng Verbatim Adversarial Prompt (`[RULE-01]`):** Chỉ truyền ARTIFACT + CONTRACT, loại bỏ mọi `CLAIM` của tác giả.
3. **Stage 1 — Spec, Delta-Spec & Traceability Gate (`[GATE-01]`):** Kiểm tra từng AC, chạy kiểm tra ngược cho `REMOVED`, xác minh 100% `REQ-XX-NNN` có code + `@req(...)` + test, 0 vi phạm `LamT1FloorGuard` / `human-edits.lock.json`. FAIL → dừng trả `REQUEST_CHANGES`.
4. **Stage 2 — Five-Axis Quality, Security & Performance (`[RULE-02]`, `[RULE-03]`):** Chấm 5 trục (Correctness, Readability, Architecture, Security, Performance) và đề xuất **Structural Remedies** cụ thể.
5. **Phân loại Finding Precedence & Doubt-Theater Breaker (`[RULE-04]`):** Gắn đúng 1 nhãn ưu tiên; nếu **2 vòng liên tiếp** có `0` mục `actionable` → kích hoạt `ESCALATED_DOUBT_THEATER`.

```text
[Fresh ARTIFACT + CONTRACT] -> [Stage 1: Spec + Delta REMOVED + Trace + FloorGuard]
                                      │ FAIL                         │ PASS
                                      ▼                              ▼
                              REQUEST_CHANGES        [Stage 2: 5-Axis + OWASP + Perf + Remedies]
                                                             │                      │
                                             actionable > 0  ▼                      ▼ 0 actionable
                                                      REQUEST_CHANGES            APPROVE
                                            (2x non-actionable -> Doubt-Theater Breaker!)
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Verbatim Fresh-Context Adversarial Review Prompt
```text
Adversarial review. Assume the author is overconfident. Find what fails under the contract:
- Unstated assumptions & missing edge cases (null, empty, boundary, 403/409/422)
- Hidden coupling, shared mutable state, transaction/proxy leaks
- Contract violations or dropped legacy scenarios
- Security / concurrency / performance defects
Do NOT validate. Do NOT summarize praise. Cite exact file:line evidence or mark Cannot verify from diff.
```

### `[RULE-02]` Security Checklist (OWASP Top 10:2025)
- [ ] **AuthN / AuthZ (`A01`, `A07`):** Threat model trust boundaries; `@PreAuthorize` đúng OpenAPI; kiểm ownership/tenant/`creator != approver` ở tầng **Service**; cấm `permitAll()` nhầm; bcrypt (≥12)/argon2; cookie `HttpOnly`/`Secure`/`SameSite=Lax`; rate limit endpoint nhạy cảm.
- [ ] **Injection, Input & SSRF (`A01`, `A05`):** `@Valid` DTO allowlist (cấm bind `@Entity`); 100% SQL/JPQL parameterized; `nativeQuery = true` có `deleted_at IS NULL` (`@SQLRestriction` bypass); FE cấm `dangerouslySetInnerHTML`/`innerHTML`/`eval()`/open redirect; URL allowlist (chống SSRF); canonical path guard (chống Path Traversal).
- [ ] **Secrets, Supply Chain & AI (`A03`, `A04`, `A08`–`A10`):** 0 secret/JWT/key (`LamT1SecretGuard`, dùng `${ENV_VAR}`); cấm empty `catch {}`, trả `ApiErrorResponse` kèm `traceId`; dependency thuộc whitelist (`allowed-dependencies.json`); output LLM là untrusted; `@Version` optimistic lock; `@AuditLog` đúng bean boundary.

### `[RULE-03]` Performance Checklist (PostgreSQL 16 + Spring Boot 3.3 + React 18)
- [ ] **PostgreSQL 16:** Cấm `SELECT *` & list không phân trang (`size <= 100`); index mọi FK & filter/sort; Composite Index đặt cột `=` trước, range/`ORDER BY` sau; partial index `WHERE deleted_at IS NULL`; `%keyword%` dùng trigram/FTS; query chậm phải có `EXPLAIN (ANALYZE, BUFFERS)` trước/sau.
- [ ] **JPA / HikariCP / Cache:** Chống N+1 (`@EntityGraph`/`JOIN FETCH`); batch write; không giữ `@Transactional` khi gọi HTTP ngoài/email/file; `replica_count × max_pool_size < PG max_connections`; cache key chứa `tenantId:viewer:locale:params`, cấm cache lỗi 5xx và dữ liệu nhạy cảm.
- [ ] **React Core Web Vitals:** Mục tiêu `LCP ≤ 2.5s`, `INP ≤ 200ms`, `CLS ≤ 0.1`; cấm `await` bên trong `Promise.all([...])`; code-split route nặng (`< 200KB` gzipped); pagination/virtualization cho bảng `> 200` dòng; cleanup listeners/timers trong `useEffect`.

### `[RULE-04]` Finding Precedence & Doubt-Theater Breaker
| Nhãn Precedence | Ý nghĩa | Xử lý |
| --- | --- | --- |
| `contract_misread` | Code lệch vì Contract/Q&A mơ hồ hoặc sai | Đẩy về BA/Tech Lead sửa Contract trước |
| `actionable` | Lỗi thật (logic, bảo mật, hiệu năng, rules, thiếu test) | `REQUEST_CHANGES` → `patch-fixer` |
| `trade_off` | Nhược điểm chấp nhận được so với chi phí sửa | Ghi nhận cho Tech Lead quyết định |
| `noise` | Thiếu ngữ cảnh hoặc sở thích cá nhân | Không được block MR |

- Tối đa **3 vòng** review; **2 vòng liên tiếp 0 mục `actionable`** → kích hoạt `ESCALATED_DOUBT_THEATER`.
- **Structural Remedies bắt buộc** với lỗi phức tạp/coupling (VD: tách helper/policy, chuyển `@AuditLog` ra bean riêng, thay loop query bằng `@EntityGraph`).

### `[GATE-01]` Stage 1 Gate & `Cannot verify from diff`
- [ ] 100% AC khớp diff thật; `LamT1SpecEngine.verify_removed_requirements` sạch; 100% `REQ-XX-NNN` phủ code + test.
- [ ] Mọi điểm ngoài diff ghi đúng format: `⚠️ Cannot verify from diff: <file/symbol> — <rủi ro> — <cách xác minh>`.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Tin lời coder "đã pass hết rồi" | Đối chiếu trực tiếp ARTIFACT & exit code tươi | Fresh-context adversarial rule |
| Bỏ qua Stage 1 vì code nhìn sạch | Luôn chặn bằng Stage 1 Spec/Delta/Trace trước | Code sạch sai spec vẫn là `[BLOCKER]` |
| Góp ý chung chung "viết gọn lại" | Nêu `file:line` + Structural Remedy cụ thể | Actionable review standard |
| Cố bới nhận xét vòng 3 dù 0 `actionable` | Kích hoạt Doubt-Theater Breaker (`ESCALATED`) | Chống đốt token vô ích |

## 6. Output Contract & Verification Gate

### A. Artifacts & Mẫu `review-report.md`
```markdown
# Independent Two-Stage Review Report (`<TASK-ID>` / `<chunk-id>`)
- **Verdict:** `APPROVE | REQUEST_CHANGES` | **Review Cycle:** `<1|2|3>` | **Actionable Count:** `<N>`
- **Stage 1 (Spec, Delta & Traceability):** `PASS | FAIL` | **Stage 2 (Five-Axis):** `PASS | FAIL | SKIPPED`

## Findings
| Severity | Precedence | Axis | Location | Issue | Concrete Remedy |
| :---: | :---: | --- | --- | --- | --- |
| `[BLOCKER]` | `actionable` | Security | `OrderController.java:42` | Thiếu `@PreAuthorize` | Thêm `@PreAuthorize("hasAuthority('ORDER_APPROVE')")` |

## Cannot Verify From Diff & Deferred Minors
- ⚠️ Cannot verify from diff: <file/symbol> — <rủi ro> — <cách xác minh>
- [ ] Deferred minor: `<file:line>` — `<mô tả ngắn>`
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/context_compiler.py --skill two-stage-reviewer --task <TASK-ID> --chunk <chunk-id>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Tách bạch `actionable` vs `trade_off` vs `noise`; 0 lời khen sáo rỗng.
- [ ] Đủ kiểm tra Stage 1 + Stage 2 (5 trục, OWASP, Perf) và `Cannot verify from diff`.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Coder bảo đã pass hết rồi, lướt qua cho nhanh"* | **CẤM.** Kiểm tra trực tiếp ARTIFACT & exit code tươi. |
| *"Không thấy `@ControllerAdvice`, chắc nó map đúng 409"* | **CẤM.** Ghi rõ `⚠️ Cannot verify from diff`. |
| *"Code hơi rối, đề nghị viết gọn lại"* | **CẤM.** Bắt buộc đưa Structural Remedy cụ thể. |
| *"Cố bới thêm nhận xét ở vòng 3 dù 0 mục `actionable`"* | **CẤM.** Trigger Doubt-Theater Breaker, escalate Tech Lead. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/adversarial-review-playbook.md` — Quy trình phản biện & template đầy đủ.
- `references/security-checklist.md` — Checklist mở rộng OWASP Top 10:2025.
- `references/performance-checklist.md` — Checklist mở rộng PostgreSQL, JPA, Cache & Web Vitals.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Review` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
