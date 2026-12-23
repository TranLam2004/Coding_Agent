---
name: test-generator
registry_key: test-generator
command: /gen-test
phase: wave-3
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: QA
project_agnostic: true
git_policy: human-owned
description: >-
  Generate post-merge Integration Tests (Testcontainers postgres:16-alpine),
  B1 Gap-Fill tests, and FE Screen Tests (Vitest + RTL + MSW) on REAL merged
  BE+FE code enforcing Name-the-Break, Hand-Derived Literals, Mutation Check,
  Awaitility/waitFor, Floor Guard, and 100% [REQ-ID] Traceability. Wave 3.
---

# Skill: Test Generator (Wave 3 — Post-Merge QA `/gen-test`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Sinh Integration Tests (`postgres:16-alpine` Testcontainers), B1 Gap-Fill và FE Screen Tests (Vitest + RTL + MSW) trên code tích hợp thật, đạt **100% `[REQ-XX-NNN]` Traceability** và Pre-MR xanh.
- **Dùng khi:** **Wave 3 hậu merge** khi nhánh tích hợp đã có đủ code BE + FE thật (compile 100%), DDL mới, B1 đã chốt và Fixtures đã sẵn sàng.
- **Không dùng khi:** Wave 2 chưa có code thật (gây lỗi compile & trùng Unit Test của `backend-generator`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Cấm H2 in-memory DB, cấm viết trùng Unit Test BE, cấm `@Disabled`/`@Ignore`/`.skip()`/`Thread.sleep()`/`setTimeout()`, cấm xóa assert cũ (`LamT1FloorGuard`), cấm đọc `migration-rules`.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Tech stack versions, Golden test samples, REQ-ID rules, Test guideline/samples/data convention, Build & test commands | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `02-acceptance-criteria.md`, `04-gate2-implementation-plan.json`, `09-b1-test-scenarios.md` (Med/High), Wave 1 fixtures | Task workspace inputs | **Bắt buộc** |
| `03-migration-rules.md` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu code BE/FE chưa compile sạch hoặc B1 chưa chốt (task `Medium`/`High`) → **DỪNG NGAY**, báo **`NEEDS_CONTEXT`** hoặc **`BLOCKED`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** `python .ai/scripts/context_compiler.py --skill test-generator --task <TASK-ID>`.
2. **Gap-Fill Analysis:** Đối chiếu `09-b1-test-scenarios.md` & `02-acceptance-criteria.md` với Unit Test Wave 2 → chỉ viết đúng phần còn thiếu.
3. **Qua 3 Gate Functions (`[GATE-01]`):** *Name-the-Break*, *Hand-Derived Literals*, và *Mock Hygiene* trước khi viết bất kỳ test case nào.
4. **Sinh Backend `*ControllerIT` (`[RULE-02]`):** Testcontainers `postgres:16-alpine` + Flyway thật, dùng `Awaitility` (`[RULE-01]`).
5. **Sinh Frontend Screen Tests (`[RULE-03]`):** Vitest + RTL + MSW full typed fixtures, dùng `waitFor()` (`[RULE-01]`).
6. **Mutation Check & Pre-MR Gate (`[GATE-02]`):** Chạy `req_trace_checker.py` (**100%**) và `verify_runner.py --mode pre-mr` (`exit code = 0`).

```text
[Merged Code + B1 + Fixtures] -> [Gap-Fill + 3 Gates] -> [*ControllerIT + FE Screen Tests]
                                                                       │
                                    ┌── Trace 100% & Pre-MR 0 ──┐     └── fail ──┐
                                    ▼                                             ▼
                              Status: DONE                                 Sửa gốc / BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Condition-Based Waiting (Cấm `Thread.sleep` / `setTimeout`)
```java
await().atMost(Duration.ofSeconds(5)).pollInterval(Duration.ofMillis(100))
       .untilAsserted(() -> assertThat(auditRepo.countByEntityId(orderId)).isEqualTo(1));
```
```ts
await waitFor(() => {
  expect(screen.getByRole('status')).toHaveTextContent(/approved/i);
});
```

### `[RULE-02]` Backend Integration Test Checklist (`*ControllerIT extends AbstractPostgresIT`)
- [ ] **Testcontainers `postgres:16-alpine`** + Flyway migration thật (cấm H2, cấm mock Repository/Service).
- [ ] Phủ đủ: `201`/`200` Happy + verify DB state thật · `400` validation (`ApiErrorResponse` có `code`/`traceId`) · `403` self-approval/RBAC/IDOR · `404` not-found/soft-deleted · `409` `@Version` optimistic lock · `422` invalid state transition.
- [ ] **Soft-Delete Isolation + Native-Query (`nativeQuery=true`):** bản ghi xóa mềm ẩn khỏi GET/list/native query và tái sử dụng được `order_number` qua partial unique index.
- [ ] **`@AuditLog` persistence** (đảm bảo Spring AOP proxy boundary) + gắn `@DisplayName("[REQ-XX-NNN] ...")` và `@Tag("REQ-XX-NNN")`.

### `[RULE-03]` Frontend Screen Test Checklist (Vitest + RTL + MSW)
- [ ] Mock HTTP ở tầng mạng bằng **MSW** với full typed fixtures khớp `generated/api-types.ts`.
- [ ] Accessible queries (`getByRole`, `getByLabelText`, `findByRole`), đủ 4 trạng thái UX, lỗi validation inline (`role="alert"`), **double-submit lock** (`disabled={isPending}`), phân quyền nút bấm, i18n không sót key thô, và `it('[REQ-XX-NNN] ...')`.

### `[RULE-04]` Code Coverage Gate & Optional Playwright E2E
- [ ] **Coverage Gate (DoD `>= 80%` Line):** BE gộp JaCoCo UT + IT (`jacoco.xml` qua `verify_runner.py --jacoco-xml`), FE chạy Vitest V8 (`npm run test:coverage`). Không hạ ngưỡng coverage để lách gate (`LamT1FloorGuard`).
- [ ] **Playwright E2E (tầng trên cùng, giữ mỏng `3–5` luồng/màn hình):** Chỉ viết khi repo có `playwright.config.ts` và stack thật (DB + BE + FE) sẵn sàng. Kiểm chứng nối dây thật (CORS, proxy, reload F5 giữ URL filter, ghi/xóa thật trong DB, screenshot/trace khi lỗi); **không viết trùng** các case validation biên đã có ở UT/IT.

### `[GATE-01]` 3 Gate Functions (Name-the-Break, Literals, Mock Hygiene)
- **Name-the-Break:** Gọi tên rõ bug production làm test FAIL; cấm test cứng hằng số nội bộ hoặc test framework.
- **Hand-Derived Literals:** ❌ `expect(calc(items)).toBe(calc(items))` vs ✅ `expect(calc([{ qty: 2, price: 33.33 }])).toBe(66.66)` / `new BigDecimal("412501.65")`.
- **Mock Hygiene:** Chỉ mock biên I/O ngoài; kiểm side effects thật; cấm partial mock `as any`; không thêm `destroyForTest()` vào production; mock setup `> 50%` file → chuyển sang IT thật.

### `[GATE-02]` Mutation Check & Warning Signs
- [ ] Đột biến tâm trí (`>=`→`>`, bỏ validate, bỏ side effect, trả default khi lỗi) đều làm `>= 1` test FAIL.
- [ ] 0 warning signs: tự so sánh biến tham chiếu, check `*-mock` testId, không assertion, `@Disabled`/`.skip()`, `Thread.sleep`/`setTimeout`, thiếu `[REQ-XX-NNN]`.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Dùng H2 in-memory / mock `Service` trong `*IT` | Testcontainers `postgres:16-alpine` + Flyway thật | Bắt lỗi SQL, partial index, `NUMERIC`, `TIMESTAMPTZ` |
| `Thread.sleep(500)` / `setTimeout(300)` | `Awaitility.await()` / RTL `waitFor()` | `LamT1FloorGuard` chống flaky |
| `@Disabled` / `it.skip()` / xóa assertion cũ | Sửa gốc hoặc báo `BLOCKED` | `LamT1FloorGuard` (`LAMT1-FG-005`) |
| Test thiếu `[REQ-XX-NNN]` | Gắn `@DisplayName`/`@Tag`/`it('[REQ-...]')` | `req_trace_checker.py` (100% gate) |

## 6. Output Contract & Verification Gate

### A. Artifacts & Copy-Ready Labels
```java
@Test
@DisplayName("[REQ-ORD-005] Returns 409 when updating order with stale optimistic lock version")
@Tag("REQ-ORD-005")
void update_staleVersion_returns409() throws Exception {
    mockMvc.perform(post("/api/v1/orders/{id}/approve", orderId)
            .contentType(MediaType.APPLICATION_JSON).content("{\"version\":0}"))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.detail").value("ERR_OPTIMISTIC_LOCK"));
}
```
```ts
it('[REQ-ORD-001] blocks submit and displays inline error when line items are empty', async () => {
  render(<OrderFormPage />);
  await userEvent.click(screen.getByRole('button', { name: /save/i }));
  expect(await screen.findByRole('alert')).toHaveTextContent(/at least 1 item/i);
});
```

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/req_trace_checker.py --meta <00-task-meta.json> --source-root <src> --test-root <test> --rules-doc <rules-doc>
python .ai/scripts/verify_runner.py --mode pre-mr --repo-dir <repo> --meta <00-task-meta.json> --jacoco-xml <jacoco.xml>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] 100% `[REQ-XX-NNN]` phủ code + test (`req_trace_checker.py` = 100%); Line coverage `>= 80%` (JaCoCo & Vitest V8); 0 H2/sleep/skip.
- [ ] `verify_runner.py --mode pre-mr` trả exit code = 0 (và `npm run test:e2e` xanh nếu bật Playwright E2E).
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Dùng H2 cho nhanh khỏi kéo image PostgreSQL"* | **CẤM.** H2 bỏ sót lỗi Flyway, partial index, `TIMESTAMPTZ`, `NUMERIC`. |
| *"Mock luôn `Service` trong `*ControllerIT`"* | **CẤM.** Làm mất giá trị Integration Test thật. |
| *"Xóa bớt test khó pass để đạt màu xanh"* | **CẤM.** `LamT1FloorGuard` (`LAMT1-FG-005`) chặn cứng. |
| *"Test không cần thẻ `[REQ-XX-NNN]`"* | **CẤM.** `req_trace_checker.py` fail toàn bộ cổng Pre-MR. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/writing-good-tests.md` — Cẩm nang mở rộng *Name-the-Break*, *Mock Hygiene*, *Mutation Check*.
- `../frontend-generator/references/accessibility-checklist.md` — Đối chiếu query RTL chuẩn WCAG 2.2 AA.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `QA` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
| `2.1.0` | `2026-12-22` | `QA` | Bổ sung `[RULE-04]` Coverage Gate (`>= 80%` JaCoCo + Vitest V8) và chuẩn Playwright E2E tầng trên cùng. |
