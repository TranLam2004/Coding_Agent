# A3.2 — Hướng dẫn sử dụng & Sample (`geo-common` v3.4.2)

> **Owner:** Framework Team | **Version:** 3.4.2

## 1. Auth & Phân quyền
* Dùng `@PreAuthorize("hasAuthority('PO_APPROVE')")` tại Controller.
* Lấy người dùng hiện tại trong Service bằng `GeoSecurityContext.currentUserId()` (không nhận `userId` từ Request Body để tránh giả mạo).

## 2. Exception Handler
* Không cần viết `@ControllerAdvice` riêng trong module nghiệp vụ. Chỉ cần ném `GeoBusinessException`, `GlobalExceptionHandler` của Common sẽ tự map HTTP status và điền `traceId`.
```java
PurchaseOrderEntity po = repository.findById(id)
    .orElseThrow(() -> new GeoBusinessException(GeoErrorCode.RESOURCE_NOT_FOUND, "PurchaseOrder", id));
```

## 3. Response Wrapper & Paging
* Luôn bọc output Controller bằng `ApiResponse.success(dto)` hoặc `ApiResponse.ok()`.
* Với danh sách có phân trang, luôn trả về `ApiResponse<PageResponse<T>>` bằng `PageResponse.from(springPage)`.

## 4. Audit & Soft Delete
* Gắn `@GeoAuditLog(action = "PO_APPROVE", resource = "PurchaseOrder")` trên mọi method thay đổi trạng thái quan trọng trong `ServiceImpl`.
* Khi xóa bản ghi, gọi `entity.markDeleted(GeoSecurityContext.currentUserId())` rồi `repository.save(entity)` — **KHÔNG** gọi `repository.delete(entity)` (cấm hard delete).
