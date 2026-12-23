# A2.1 — Coding Guideline Backend (Spring Boot)

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Dependency Injection & Naming
* **Bắt buộc Constructor Injection** thông qua `@RequiredArgsConstructor` của Lombok với trường `private final`. **Cấm** `@Autowired` trên field.
* Tên class/method rõ nghĩa theo Glossary (`A5`):
  - Controller: `PurchaseOrderController` (`@RequestMapping("/api/v1/purchase-orders")`)
  - Service interface: `PurchaseOrderService`; Implementation: `PurchaseOrderServiceImpl`
  - Repository: `PurchaseOrderRepository`
  - Entity: `PurchaseOrderEntity` (map đúng tên bảng `purchase_orders`)

## 2. Exception Handling
* Mọi lỗi nghiệp vụ **PHẢI** ném `GeoBusinessException(GeoErrorCode.XXX, args...)` từ `geo-common-framework`.
* Không bắt `Exception` chung chung trong Service để nuốt lỗi.
* `GlobalExceptionHandler` của `geo-common` tự động bắt `GeoBusinessException` và `MethodArgumentNotValidException` để trả về `ApiResponse.error(...)`.

## 3. Logging
* Dùng `@Slf4j` (SLF4J parameterized logging: `log.info("Created PO id={} code={}", id, code)`).
* **Cấm** nối chuỗi trong log (`log.info("Created " + id)`) và **cấm** `System.out.println`.
* **Cấm** log thông tin nhạy cảm (token, password, PII số điện thoại/email khách hàng).

## 4. Transaction Management
* Đánh dấu `@Transactional(readOnly = true)` ở cấp class `ServiceImpl`.
* Ghi đè `@Transactional` (read-write) trên từng method thay đổi dữ liệu (`create*`, `update*`, `approve*`, `cancel*`, `delete*`).
* Không gọi external HTTP API bên trong `@Transactional` để tránh giữ DB connection lâu.

## 5. Validation & DTO / Entity Mapping
* Validate input tại `Controller` bằng `@Valid` trên `record` DTO với Jakarta Validation (`@NotBlank`, `@NotNull`, `@Size`, `@DecimalMin`, `@Valid` cho nested list).
* Mapping giữa Entity và DTO **bắt buộc dùng MapStruct** (`@Mapper(componentModel = "spring", unmappedTargetPolicy = ReportingPolicy.ERROR)`).
* Tiền tệ và số lượng thập phân **bắt buộc dùng `BigDecimal`** (cấm `double`/`float`).
* Ngày giờ **bắt buộc dùng `Instant` hoặc `OffsetDateTime` (UTC)** (cấm `java.util.Date`).

## 6. Truy vết Requirement ID
* Mọi method hiện thực yêu cầu nghiệp vụ trong Controller & Service phải gắn comment `// @req(REQ-XX-NNN)` ngay phía trên method.
