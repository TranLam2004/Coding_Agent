# Spring Boot 3.3 + Java 21 + Project Common Framework Stub Patterns

> **On-demand reference for `backend-generator`.** Nạp khi triển khai Entity, Repository, Service, Controller, MapStruct Mapper, Transaction, hoặc xử lý lỗi `LamT1StaticScanner`.

## 1. Entity & JPA (`AP-BE-02`, `A4.2`, `A3.3`)
- Kế thừa `AuditableEntity` (có sẵn `@Version`, `createdAt/By`, `updatedAt/By`, `deletedAt`).
- **Cấm `@Data` của Lombok trên `@Entity`** (gây `LazyInitializationException` & sai `hashCode` trong `Set`).
- Dùng `@SQLRestriction("deleted_at IS NULL")` cho soft-delete tự động trên JPQL.

```java
@Entity
@Table(name = "orders")
@SQLRestriction("deleted_at IS NULL")
@Getter
@Setter
@NoArgsConstructor
public class OrderEntity extends AuditableEntity {
    @Column(name = "po_number", nullable = false, length = 32)
    private String poNumber;

    @Column(name = "total_amount", nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO; // KHÔNG dùng double/float

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 30)
    private OrderStatus status = OrderStatus.DRAFT;
}
```

## 2. Repository & Chống N+1 / Known Issue `@SQLRestriction` Native-Query Bypass
- **Cấm `SELECT *`**. Ưu tiên JPQL hoặc interface/record DTO projection.
- **Chống N+1:** dùng `@EntityGraph(attributePaths = {"items", "supplier"})` hoặc `JOIN FETCH` trên query đọc detail; không gọi `repo.findById()` bên trong vòng `for`.
- **Hibernate `@SQLRestriction` Native-Query Bypass (CRITICAL):** `@SQLRestriction("deleted_at IS NULL")` **không áp dụng** cho `@Query(nativeQuery = true, ...)`. Bắt buộc viết tường minh `AND deleted_at IS NULL`:
  ```java
  @Query(value = "SELECT id, po_number FROM orders WHERE status = :status AND deleted_at IS NULL", nativeQuery = true)
  List<PoNumberProjection> findActiveNumbersByStatus(@Param("status") String status);
  ```

## 3. Service, Transaction, Optimistic Lock & Known Issue Spring AOP Self-Invocation
- Constructor injection qua `@RequiredArgsConstructor` + `private final` fields (cấm `@Autowired` field).
- Class/method đọc dùng `@Transactional(readOnly = true)`; method ghi dùng `@Transactional` (phải là `public` — `@Transactional` trên `private` bị Spring AOP bỏ qua!).
- **Cấm mutable singleton fields** (`SimpleDateFormat`, `HashMap`, `ArrayList`) trong `@Service`/`@Controller` — dùng `DateTimeFormatter` hoặc biến cục bộ.
- **Spring AOP Self-Invocation Trap:** Không gọi `this.auditedMethod()` khi gắn `@AuditLog` và **cấm inject `ApplicationContext`** để lấy proxy. Đặt `@AuditLog` ở method `public` được gọi từ Controller hoặc tách sang bean khác.
- **Time & Money:** Luôn dùng `Instant.now()` / `LocalDate.now(ZoneOffset.UTC)` (cấm `new Date()`), `BigDecimal` + `.setScale(2, RoundingMode.HALF_UP)`.
- **Common Framework APIs (đọc exact signatures từ Compact Common Stub):** `ApiResponse.success(data)`, `PageResponse.from(springPage)`, `throw new DomainException(ErrorCode.RESOURCE_NOT_FOUND, ...)`, `entity.markDeleted(SecurityContext.currentUserId())`.

## 4. Controller & Clean Architecture (`A1.2`, `AP-BE-03`)
- **Cấm import `*.repository.*`, `*.entity.*`, hoặc `<project>.common.internal.*`** trong Controller.
- **Cấm trả `*Entity` trực tiếp** — map qua MapStruct (`@Mapper(componentModel = "spring")`) sang `*Response` DTO.
- Validate đầu vào bằng `jakarta.validation.*` (`@Valid`, `@NotNull`, `@Size`, `@Positive`); gắn `@PreAuthorize` đúng scope OpenAPI.
- Gắn `// @req(REQ-ORD-001)` ngay trên method Controller & Service chính (khớp `A5.3`).

```java
// @req(REQ-ORD-003)
@PostMapping("/{id}/approve")
@PreAuthorize("hasAuthority('ORDER_APPROVE')")
public ApiResponse<OrderResponse> approve(
        @PathVariable UUID id,
        @Valid @RequestBody VersionedActionRequest request) {
    return ApiResponse.success(orderService.approve(id, request));
}
```

## 5. Observability & Structured Logging (MDC)
- Dùng `@Slf4j` (cấm `System.out`/`System.err`).
- Log business transition với key-value rõ ràng (`log.info("PO approved poId={} status={} actor={}", id, status, userId);`) — không log password, JWT, Authorization header hay toàn bộ DTO chứa PII.
- Chạy Spotless/Checkstyle clean; Cognitive Complexity mỗi method ≤ `15`, độ dài ≤ `50` dòng, line length ≤ `120` ký tự.
