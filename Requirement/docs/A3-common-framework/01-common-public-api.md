# A3.1 — Public API Stub (`com.geo:geo-common-framework:3.4.2`)

> **Owner:** Framework Team | **Version:** 3.4.2

> **QUY TẮC CỨNG:** Mọi module nghiệp vụ CHỈ được dùng các class/method liệt kê dưới đây trong package `com.geo.common.api.*`. **CẤM** sửa module `geo-common` và **CẤM** import `com.geo.common.internal.*`.

## 1. Base Entity (`com.geo.common.api.persistence`)
```java
@MappedSuperclass
public abstract class BaseAuditableEntity {
    @Id @GeneratedValue(strategy = GenerationType.UUID)
    protected UUID id;
    @Version
    protected Long version;
    protected Instant createdAt;
    protected String createdBy;
    protected Instant updatedAt;
    protected String updatedBy;
    protected Instant deletedAt;

    public void markDeleted(String actorId); // Soft delete chuẩn: set deletedAt = Instant.now(), updatedBy = actorId
    public boolean isDeleted();
}
```

## 2. Response & Paging Wrappers (`com.geo.common.api.web`)
```java
public record ApiResponse<T>(boolean success, T data, ApiError error, Instant timestamp, String traceId) {
    public static <T> ApiResponse<T> success(T data);
    public static ApiResponse<Void> ok();
    public static ApiResponse<Void> error(String code, String message, List<FieldErrorDetail> details);
}

public record PageResponse<T>(List<T> items, int page, int size, long totalElements, int totalPages) {
    public static <T> PageResponse<T> from(org.springframework.data.domain.Page<T> springPage);
}
```

## 3. Exception & Error Codes (`com.geo.common.api.exception`)
```java
public class GeoBusinessException extends RuntimeException {
    public GeoBusinessException(GeoErrorCode errorCode, Object... messageArgs);
    public GeoErrorCode getErrorCode();
}

public enum GeoErrorCode {
    RESOURCE_NOT_FOUND(404, "GEO-404"),
    DUPLICATE_RESOURCE(409, "GEO-409"),
    INVALID_STATE_TRANSITION(422, "GEO-422-STATE"),
    VALIDATION_FAILED(400, "GEO-400"),
    OPTIMISTIC_LOCK_CONFLICT(409, "GEO-409-LOCK"),
    FORBIDDEN_ACTION(403, "GEO-403");
}
```

## 4. Security & Audit (`com.geo.common.api.security` & `com.geo.common.api.audit`)
```java
public final class GeoSecurityContext {
    public static String currentUserId();
    public static Set<String> currentAuthorities();
    public static boolean hasAuthority(String authority);
}

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface GeoAuditLog {
    String action();    // VD: "PO_CREATE", "PO_APPROVE"
    String resource();  // VD: "PurchaseOrder"
}
```
