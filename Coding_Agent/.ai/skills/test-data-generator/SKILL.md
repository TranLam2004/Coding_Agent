---
name: test-data-generator
registry_key: test-data-generator
command: /gen-fixture
phase: wave-1
model_tier: flash
version: 2.0.0
last_updated: 2026-12-21
owner: QA
project_agnostic: true
git_policy: human-owned
description: >-
  Generate deterministic Java Test Data Builders, SQL test seeds, and TypeScript
  MSW mock fixtures matching the locked Wave 1 DDL schema, generated api-types.ts,
  and Test Data Convention. Use in Wave 1 AFTER DB migration and B1 scenarios
  are locked. Never write test data into production Flyway migrations.
---

# Skill: Test Data & Fixture Generator (`/gen-fixture`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Sinh Java fluent Test Data Builders, SQL test seeds/cleanup đúng thứ tự FK, và typed FE MSW fixtures khớp 100% DDL đã khóa & `generated/api-types.ts` (0 secret/PII thật).
- **Dùng khi:** Wave 1 **SAU KHI** đã khóa DDL mới (`07-db-changes.md` / Flyway Wave 1) **và** chốt B1 (`09-b1-test-scenarios.md` với `Medium`/`High`).
- **Không dùng khi:** Chưa khóa schema DB mới (sinh trước sẽ sai `NOT NULL`, `CHECK`, `FK`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ ghi vào `src/test/**` và `src/features/**/__tests__/fixtures/**`; **cấm tuyệt đối** chèn `INSERT INTO` test data vào `src/main/resources/db/migration/` (`LAMT1-SQL-DB-07`), cấm thêm `destroyForTest()` vào class production, cấm đọc BE/FE guideline hay Java Common API.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Sliced current schema SQL, Test Data Convention | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `07-db-changes.md`, `09-b1-test-scenarios.md` (Med/High), Wave 1 `generated/api-types.ts` | Task workspace inputs | **Bắt buộc** |
| BE/FE Coding Guidelines, Common Public API | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu schema DB mới hoặc B1 (task `Medium`/`High`) chưa chốt → **DỪNG NGAY**, báo **`NEEDS_CONTEXT`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** `python .ai/scripts/context_compiler.py --skill test-data-generator --task <TASK-ID>`.
2. **Đối chiếu DDL & OpenAPI Alignment (`[GATE-01]`):** Kiểm nullability, `CHECK`/enum, `NUMERIC(18,2)`/`TIMESTAMPTZ`, 6 cột audit, FK parent, partial unique key.
3. **Sinh Java Fluent Builders (`[RULE-01]`):** Unique suffix (`AtomicInteger` + short UUID) + semantic state factories (`aDraft*()`, `aSubmitted*()`, `anApproved*()`, `aSoftDeleted*()`).
4. **Sinh SQL Test Seed & Cleanup (`[RULE-02]`):** Seed cha → con, cleanup con → cha trong `src/test/resources/db/seed/`.
5. **Sinh Typed FE MSW Fixtures (`[RULE-03]`):** Full object với `satisfies ApiResponse<...>` + đủ lỗi RFC 7807 `ProblemDetail` (`400`/`403`/`404`/`409`/`422`).
6. **Quét Zero-Secret / Zero-PII (`[RULE-04]`):** Chạy `verify_runner.py --mode inner --scan-dir <fixtures-dir>` và xác nhận 0 file chạm `src/main/resources/db/migration/`.

```text
[Locked DDL + B1] -> [Alignment Gate] -> [Java Builders + SQL Seed + MSW Fixtures] -> [Secret Scan]
                                                                                            │
                                                          ┌── exit code = 0 ──┐            └── leak ──┐
                                                          ▼                                            ▼
                                                    Status: DONE                               Status: BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Java Fluent Test Data Builder
```java
public final class OrderTestDataBuilder {
    private static final AtomicInteger SEQ = new AtomicInteger(1000);
    private UUID id = UUID.randomUUID();
    private String orderNumber = "ORD-202601-" + SEQ.incrementAndGet() + "-" + UUID.randomUUID().toString().substring(0, 6);
    private OrderStatus status = OrderStatus.DRAFT;
    private BigDecimal totalAmount = new BigDecimal("125000.50"); // KHÔNG dùng double/float
    private Instant createdAt = Instant.parse("2026-12-20T00:00:00Z");
    private Instant deletedAt = null;
    private String createdBy = "buyer-test-01";

    public static OrderTestDataBuilder aDraftOrder() { return new OrderTestDataBuilder(); }
    public static OrderTestDataBuilder aSubmittedOrder() { return new OrderTestDataBuilder().withStatus(OrderStatus.SUBMITTED); }
    public static OrderTestDataBuilder anApprovedOrder() { return new OrderTestDataBuilder().withStatus(OrderStatus.APPROVED); }
    public static OrderTestDataBuilder aSoftDeletedOrder() { return new OrderTestDataBuilder().withDeletedAt(Instant.parse("2026-12-21T00:00:00Z")); }
    // fluent with*() methods + build() -> OrderEntity
}
```

### `[RULE-02]` SQL Test Seed (Parent → Child) & Cleanup (Child → Parent)
```sql
-- SEED: 1. Parent -> 2. Child (đủ 6 cột audit + NOT NULL)
INSERT INTO customers (id, code, name, status, version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES ('11111111-1111-1111-1111-111111111111', 'SUP-TEST-01', 'Synthetic Supplier', 'ACTIVE', 0,
        '2026-12-20T00:00:00Z', 'seed-bot', '2026-12-20T00:00:00Z', 'seed-bot', NULL);
INSERT INTO orders (id, order_number, supplier_id, status, total_amount, expected_delivery_date,
                    version, created_at, created_by, updated_at, updated_by, deleted_at)
VALUES ('22222222-2222-2222-2222-222222222222', 'ORD-SEED-0001', '11111111-1111-1111-1111-111111111111',
        'DRAFT', 125000.50, '2026-12-30', 0, '2026-12-20T00:00:00Z', 'seed-bot',
        '2026-12-20T00:00:00Z', 'seed-bot', NULL);
-- CLEANUP (con -> cha): DELETE FROM order_items ...; DELETE FROM orders ...; DELETE FROM customers ...;
```

### `[RULE-03]` Typed FE MSW Fixtures (Mirror 100% `generated/api-types.ts`)
```ts
import type { ApiResponse, ProblemDetail, OrderDto } from '@/generated/api-types';
export const mockOrderDetail = {
  success: true,
  data: {
    id: '22222222-2222-2222-2222-222222222222', orderNumber: 'ORD-202601-1001',
    supplierId: '11111111-1111-1111-1111-111111111111', status: 'DRAFT',
    totalAmount: '125000.50', expectedDeliveryDate: '2026-12-30', version: 0,
    createdBy: 'buyer-test-01', createdAt: '2026-12-20T00:00:00Z', updatedAt: '2026-12-20T00:00:00Z',
  },
} satisfies ApiResponse<OrderDto>;
export const mockConflictProblem409 = {
  type: 'about:blank', title: 'Optimistic Lock Conflict', status: 409,
  detail: 'ERR_OPTIMISTIC_LOCK', instance: '/api/v1/orders/22222222-2222-2222-2222-222222222222/approve',
} satisfies ProblemDetail;
```

### `[RULE-04]` Zero-Secret & Zero-PII Hygiene
- Dùng domain RFC 2606 (`@example.test`, `@example.com`), SĐT synthetic (`0900000000`), không copy data production, không nhúng JWT/API key/base64 dài (tránh `LamT1SecretGuard`).

### `[GATE-01]` DDL & OpenAPI Schema Alignment Checklist
- [ ] Đủ 100% cột `NOT NULL` không có `DEFAULT`, khớp `CHECK`/enum values, `NUMERIC(18,2)` (`BigDecimal` string), `TIMESTAMPTZ` (`Instant.parse`).
- [ ] Đủ 6 cột audit + soft-delete; FK parent tồn tại trước; partial unique key có hậu tố duy nhất tránh va chạm song song.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| Hardcode `"ORD-202601-0001"` mọi test | `AtomicInteger` + short UUID suffix | Chống collision khi chạy song song |
| `100.5` (float) / `new Date()` | `new BigDecimal("100.50")` / `Instant.parse("...Z")` | Độ chính xác tiền tệ & UTC |
| Partial mock `{ id, status } as any` | Full object với `satisfies ApiResponse<...>` | Chống lỗi ẩn khi UI đọc trường thiếu |
| Chèn seed vào Flyway `src/main/...` | `src/test/resources/db/seed/<task-id>-seed.sql` | `LAMT1-SQL-DB-07` |

## 6. Output Contract & Verification Gate

### A. Artifacts
- `src/test/java/.../fixture/<Entity>TestDataBuilder.java`
- `src/test/resources/db/seed/<task-id>-seed.sql`
- `src/features/<feature>/__tests__/fixtures/<feature>Fixtures.ts`

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python -m lamt1_agent_coding.cli gen-fixture --task <TASK-ID> --scope all
python .ai/scripts/verify_runner.py --mode inner --scan-dir <fixtures-dir>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Đạt `[GATE-01]`; 0 secret/PII thật (`LamT1SecretGuard`); 0 file chạm `src/main/resources/db/migration/`.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Sinh fixture trước khi khóa DDL cho kịp tiến độ"* | **CẤM.** Sai `NOT NULL`/`FK`/`CHECK` làm vỡ toàn bộ test. |
| *"Bỏ bớt field không dùng trong mock FE cho gọn"* | **CẤM.** Partial mocks gây lỗi ẩn khi UI đọc trường thiếu. |
| *"Chèn seed vào file Flyway `V*.sql` luôn cho tiện"* | **CẤM TUYỆT ĐỐI.** `LAMT1-SQL-DB-07` chặn cứng. |
| *"Thêm `resetForTest()` vào class production cho dễ dọn"* | **CẤM.** Giữ cleanup hoàn toàn trong `src/test/`. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `../test-generator/references/writing-good-tests.md` — Nguyên tắc *Mirror real data completely*.
- `../db-migration-generator/references/postgres-zero-downtime-recipes.md` — Đối chiếu DDL, audit, partial unique & FK.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `QA` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
