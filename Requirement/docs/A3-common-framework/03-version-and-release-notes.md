# A3.3 — Phiên bản Common hiện tại & Release Notes (`v3.4.2`)

> **Owner:** Framework Team | **Version:** 3.4.2

* **Phiên bản đang dùng:** `com.geo:geo-common-framework:3.4.2` (phát hành 2026-11-15).

## Thay đổi quan trọng từ v3.2 → v3.4.2 (Bắt buộc tuân thủ)

| Tính năng | Cũ (v3.2 — ĐÃ GỠ / DEPRECATED) | Mới (v3.4.2 — BẮT BUỘC DÙNG) |
| --- | --- | --- |
| Response Wrapper | `LegacyResponse.ok(data)` | `ApiResponse.success(data)` |
| Business Exception | `new GeoException("ERR_CODE")` | `new GeoBusinessException(GeoErrorCode.XXX, args...)` |
| Paging | `GeoPageResult.of(list, total)` | `PageResponse.from(springPage)` |
| Optimistic Locking | Tự kiểm tra `updatedAt` thủ công | Dùng `@Version` có sẵn trong `BaseAuditableEntity` + `GeoErrorCode.OPTIMISTIC_LOCK_CONFLICT` |
| Soft Delete | `entity.setDeleted(true)` | `entity.markDeleted(GeoSecurityContext.currentUserId())` |
