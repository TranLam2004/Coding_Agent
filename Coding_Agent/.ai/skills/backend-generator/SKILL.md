---
name: backend-generator
registry_key: backend-generator
command: /gen-be
phase: wave-2
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Backend
project_agnostic: true
git_policy: human-owned
description: >-
  Implement approved Backend Java 21 / Spring Boot 3.3 chunks (<=300 prod LOC)
  with Unit TDD strictly following project Architecture/Coding/Design Guidelines,
  Compact Common Stub, StackManifest, Floor Guard, and Human-Owned Git. Use in
  Wave 2. Do NOT use for DB migrations, Frontend UI, or editing shared common modules.
---

# Skill: Backend Generator (Wave 2 — `/gen-be`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Hiện thực chunk Backend Java 21 / Spring Boot 3.3 (`<= 300` prod LOC) kèm Unit Tests theo TDD, đạt sạch lint, static scanner, Floor Guard và compile.
- **Dùng khi:** Wave 2 sau khi đã khóa OpenAPI/DB contract và Tech Lead đã duyệt `04-gate2-implementation-plan.json`.
- **Không dùng khi:** Viết Flyway SQL (`db-migration-generator`), UI React (`frontend-generator`), hoặc Integration Test Testcontainers Wave 3 (`test-generator`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ tạo/sửa file trong `chunks[current].allowed_files` (`<= 300` prod LOC, cứng `350`); cấm sửa `forbidden_paths` (shared BE common module), thêm dependency ngoài whitelist, hạ chuẩn `LamT1FloorGuard`, hoặc đọc tài liệu FE.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Architecture, Coding/Lint guidelines, Golden Sample BE, Common Stub/Usage/Release Notes, DB conventions, Glossary, REQ-ID rules, DoD, permission & stop-and-ask rules | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `03-gate1-qa-resolved.md`, `04-gate2-implementation-plan.json`, `05-api-spec-openapi.yaml`, `07-db-changes.md` | Task workspace inputs | **Bắt buộc** |
| Known issues & anti-patterns docs (`optional_docs`) | JIT Context Packet (`project_root_rel`) | Tùy chọn |
| FE guidelines, FE golden sample, FE shared components, `06-ui-spec.md` | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu thiếu rule nghiệp vụ hoặc mâu thuẫn contract → **DỪNG NGAY**, lưu `state.json = PAUSED_FOR_CONFIRMATION`, báo **`NEEDS_CONTEXT`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** Chạy `python .ai/scripts/context_compiler.py --skill backend-generator --task <TASK-ID> --chunk <chunk-id>`. Kiểm tra `StackManifest` (`jakarta.*`), Compact BE OpenAPI, và Compact Common Stub.
2. **TDD Iron Law (`[RULE-03]`):** Với `Medium`/`High` (hoặc `--tdd`), viết `*ServiceTest.java` **trước** → xác nhận FAIL đúng lý do nghiệp vụ (Red) → viết code tối thiểu cho PASS (Green) → refactor gọn.
3. **Hiện thực đúng Layer & Patterns (`[RULE-01]`, `[RULE-02]`):** Entity → Repository → DTO (record) → MapStruct Mapper → Service interface/impl → Controller (`@Valid`, `@PreAuthorize`). Gắn `// @req(REQ-XX-NNN)` trên Controller & Service chính + cập nhật `traceability-sidecar.json`.
4. **Mutation Check (`[GATE-01]`):** Tự kiểm nếu đổi `>=`→`>`, bỏ check `creator != approver`, đổi `HALF_UP`→`DOWN`, hoặc trả `BigDecimal.ZERO` thì có test FAIL ngay.
5. **Kiểm chứng tươi bắt buộc:** Chạy `verify_runner.py --mode inner --scope be` + `permission_guard.py --mode post` xác nhận exit code = 0.
6. **Bàn giao:** Để nguyên working tree sạch cho reviewer/dev và kết thúc bằng 4-State Worker Status.

```text
[JIT Packet] -> [TDD RED: *ServiceTest] -> [GREEN: Layer Impl + @req] -> [Mutation Check]
                                                                               │
                                 ┌── exit code = 0 ──┐                        └── fail ──┐
                                 ▼                                                       ▼
                           Bàn giao Wave 3                                         Sửa đúng gốc
                            Status: DONE                                    (cấm suppress/skip)
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Entity, Repository & Spring/JPA Traps
- **`@Entity` (cấm `@Data`):** Kế thừa base auditable entity từ Common Stub (`AuditableEntity`), dùng `@Getter`/`@Setter`/`@NoArgsConstructor`, `@SQLRestriction("deleted_at IS NULL")`, `equals`/`hashCode` rõ ràng theo ID/business key.
```java
@Entity
@Table(name = "orders")
@SQLRestriction("deleted_at IS NULL")
@Getter @Setter @NoArgsConstructor
public class OrderEntity extends AuditableEntity {
    @Column(name = "order_number", nullable = false, length = 32)
    private String orderNumber;
    @Column(name = "total_amount", nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO; // KHÔNG dùng double/float
    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 30)
    private OrderStatus status = OrderStatus.DRAFT;
}
```
- **Repository & Chống N+1:** Cấm `SELECT *` và cấm gọi `repo.findById()` trong vòng `for`; dùng `@EntityGraph` / `JOIN FETCH` / projection.
- **Hibernate `@SQLRestriction` Native-Query Bypass (CRITICAL):** `@SQLRestriction("deleted_at IS NULL")` **không áp dụng** cho `@Query(nativeQuery = true)` → bắt buộc viết tường minh `AND deleted_at IS NULL`:
```java
@Query(value = "SELECT id, order_number FROM orders WHERE status = :status AND deleted_at IS NULL", nativeQuery = true)
List<OrderNumberProjection> findActiveNumbersByStatus(@Param("status") String status);
```

### `[RULE-02]` Service, Transaction, Controller & MDC Observability
- Constructor injection (`@RequiredArgsConstructor` + `private final`, cấm `@Autowired` field) · Đọc dùng `@Transactional(readOnly = true)`, ghi dùng `public @Transactional` (`private` bị Spring AOP bỏ qua) · Cấm mutable singleton fields (`SimpleDateFormat`, `HashMap`, `ArrayList`).
- **Spring AOP Self-Invocation Trap (CRITICAL):** Cấm gọi `this.auditedMethod()` khi gắn `@AuditLog` và cấm inject `ApplicationContext` để lấy proxy; đặt `@AuditLog` ở method `public` entry gọi qua bean boundary.
- **Time, Money & Common APIs:** `Instant.now()` (UTC), `BigDecimal` `.setScale(2, RoundingMode.HALF_UP)`; dùng exact signatures từ Compact Common Stub (`ApiResponse.success()`, `PageResponse.from()`, `DomainException`, `ErrorCode`, `entity.markDeleted(SecurityContext.currentUserId())`).
- **Thin Controller & MapStruct:** Cấm import `*.repository.*`, `*.entity.*`, `<project>.common.internal.*`; dùng MapStruct `@Mapper(componentModel = "spring")`, `@Valid`, `@PreAuthorize`, RFC 7807 `ProblemDetail`/`ApiErrorResponse`.
- **MDC Logging:** `@Slf4j` (cấm `System.out`/`System.err`); log `taskId`/`reqId`/`orderId`/`actor`, không log secret/JWT/PII. Complexity ≤ `15`, method ≤ `50` dòng, line length ≤ `120`.
```java
// @req(REQ-ORD-003)
@PostMapping("/{id}/approve")
@PreAuthorize("hasAuthority('ORDER_APPROVE')")
public ApiResponse<OrderResponse> approve(
        @PathVariable UUID id, @Valid @RequestBody VersionedActionRequest request) {
    return ApiResponse.success(orderService.approve(id, request));
}
```

### `[RULE-03]` TDD Unit Playbook (6-Case ERP Matrix & `Awaitility`)
- **Name-the-Break & Hand-Derived Literals:** Mỗi `@Test` gọi tên rõ bug sẽ bắt và dùng literal tự tính (VD: `new BigDecimal("125.50")` từ `2 * 33.33 + 1 * 58.84`, cấm mirror công thức production).
- **6 Case tối thiểu:** Happy (`201`/`DRAFT`) · Boundary (`0.001`, 1/100 dòng, `.005` `HALF_UP`) · Self-approval/RBAC (`403`) · Not found/soft-deleted (`404`) · Optimistic lock `@Version` (`409`) · Invalid transition (`422`).
```java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock private OrderRepository orderRepo;
    @InjectMocks private OrderServiceImpl service;

    @Test
    @DisplayName("[REQ-ORD-003] Rejects self-approval when approver equals creator")
    void approve_selfApproval_throwsForbidden() {
        OrderEntity entity = OrderTestDataBuilder.aSubmittedOrder().withCreatedBy("user-101").build();
        when(orderRepo.findById(entity.getId())).thenReturn(Optional.of(entity));
        assertThatThrownBy(() -> service.approve(entity.getId(), new VersionedActionRequest(0L)))
                .isInstanceOf(DomainException.class)
                .hasFieldOrPropertyWithValue("errorCode", ErrorCode.FORBIDDEN);
        verify(orderRepo, never()).save(any());
    }
}
```
- Async wait dùng `Awaitility.await().atMost(Duration.ofSeconds(3)).untilAsserted(...)` (cấm `Thread.sleep`).

### `[GATE-01]` Mutation Check & Scope Gate
- [ ] Đổi `>=`→`>`, bỏ check `creator != approver`, hoặc đổi `HALF_UP`→`DOWN` đều làm ≥ 1 test FAIL.
- [ ] Chỉ viết Unit Test ở Wave 2; Testcontainers `*ControllerIT` thuộc Wave 3 (`test-generator`).

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| `@Autowired` field; mutable `SimpleDateFormat` | `@RequiredArgsConstructor` + `private final` | `LamT1StaticScanner` |
| `@Entity @Data`; Controller trả `*Entity` | `@Getter/@Setter`; MapStruct `*Response` DTO | Chống `LazyInitializationException` & leak schema |
| `nativeQuery` thiếu `deleted_at IS NULL`; `this.audited()` | Explicit `AND deleted_at IS NULL`; bean boundary | `@SQLRestriction` & Spring AOP trap |
| `@SuppressWarnings`, `NOSONAR`, `@Disabled`, empty `catch {}` | Sửa đúng nguyên nhân gốc, 0 suppressions | `LamT1FloorGuard` hard reject |
| `new Date()`, `double`/`float` tiền tệ, `System.out` | `Instant.now()`, `BigDecimal` `HALF_UP`, `@Slf4j` | Độ chính xác & observability |

## 6. Output Contract & Verification Gate

### A. Artifacts
- Source files trong `allowed_files` (`<= 300` prod LOC), Unit Tests `@DisplayName("[REQ-XX-NNN] ...")`, và `traceability-sidecar.json` cập nhật.

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/verify_runner.py --mode inner --scope be --repo-dir <repo>
python .ai/scripts/permission_guard.py --mode post --plan <gate2-plan.json> --repo-dir <repo>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] 0 vi phạm `LamT1StaticScanner`, `LamT1FloorGuard`, Checkstyle/ArchUnit, compile & Unit Tests.
- [ ] 0 chạm `forbidden_paths` (shared BE common module); đủ nhãn `// @req(REQ-XX-NNN)`.
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Spec thiếu 1 rule nhỏ, tự đặt default luôn"* | **CẤM.** Dừng, đặt `PAUSED_FOR_CONFIRMATION`, ghi "Cần xác nhận". |
| *"Sửa tạm 1 hàm trong shared BE common module cho nhanh"* | **CẤM TUYỆT ĐỐI.** Pre-Tool Hook chặn cứng. |
| *"Thêm `@SuppressWarnings` / `NOSONAR` để qua Checkstyle"* | **CẤM.** `LamT1FloorGuard` hard-reject. |
| *"Logic đơn giản, khỏi viết test trước / khỏi chạy verify"* | **CẤM.** Bắt buộc bằng chứng tươi exit code = 0. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/spring-boot-patterns.md` — Chi tiết pattern Spring Boot 3.3 / JPA / MapStruct / MDC.
- `references/tdd-unit-playbook.md` — Playbook mở rộng JUnit 5 + Mockito + Mutation Check.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Backend` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
