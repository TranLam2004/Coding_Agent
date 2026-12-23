# Acceptance Criteria — `TASK-2026-045` (`Product.category`)

1. **[REQ-PRD-010]** Flyway migration thêm cột `category` có `DEFAULT 'GENERAL'` chạy thành công trên dữ liệu cũ không gây lỗi `NOT NULL`; `CHECK` constraint chặn giá trị ngoài 4 enum hợp lệ.
2. **[REQ-PRD-010]** `POST /api/v1/products` không truyền `category` sẽ tự lưu `GENERAL`; truyền giá trị sai enum trả `400 Bad Request` (`GEO-400`).
3. **[REQ-PRD-011]** `GET /api/v1/products?category=RAW_MATERIAL` chỉ trả sản phẩm thuộc `RAW_MATERIAL`; không truyền `category` trả toàn bộ như cũ (backward-compatible).
4. **[REQ-PRD-011]** Trên `ProductListPage`, chọn bộ lọc danh mục sẽ gọi lại API với query `category` và reset về trang 0; nhãn 100% dùng i18n.
