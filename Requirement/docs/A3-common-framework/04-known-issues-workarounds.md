# A3.4 — Known Issues & Approved Workarounds (`v3.4.2`)

> **Owner:** Framework Team / Tech Lead | **Version:** 3.4.2

## KI-01: `@GeoAuditLog` không tự ghi nhận khi gọi self-invocation nội bộ
* **Triệu chứng:** Nếu `methodA()` trong cùng class `ServiceImpl` gọi trực tiếp `this.methodB()` (có gắn `@GeoAuditLog`), Spring AOP proxy sẽ bỏ qua audit log.
* **Workaround đã duyệt:** Tách `methodB()` sang một bean service khác hoặc chỉ gắn `@GeoAuditLog` ở entry-point public method được gọi từ Controller. **Cấm** tự inject `ApplicationContext` để lấy proxy.

## KI-02: `@SQLRestriction("deleted_at IS NULL")` không áp dụng cho Native Query
* **Triệu chứng:** Khi viết `@Query(nativeQuery = true, ...)`, Hibernate không tự thêm `AND deleted_at IS NULL`.
* **Workaround đã duyệt:** Ưu tiên dùng JPQL; nếu bắt buộc dùng Native Query thì phải viết tường minh `WHERE deleted_at IS NULL` trong câu SQL và có test kiểm chứng bản ghi đã xóa không xuất hiện.
