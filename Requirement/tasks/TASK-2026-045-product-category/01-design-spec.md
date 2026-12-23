# Design Specification — `TASK-2026-045`: Phân loại Danh mục Sản phẩm (`Product.category`)

* **Phiên bản Design:** `v1.0.0` (2026-12-20)
* **BA Owner:** Pham Thi BA
* **Mức rủi ro:** `Low`

## 1. Yêu cầu chức năng
* **`REQ-PRD-010` — Lưu trữ & trả về trường `category` cho Sản phẩm:**
  - Thêm cột `category VARCHAR(50) NOT NULL DEFAULT 'GENERAL'` vào bảng `products` với giá trị hợp lệ: `GENERAL`, `RAW_MATERIAL`, `FINISHED_GOOD`, `PACKAGING`.
  - Cập nhật `CreateProductRequest`, `UpdateProductRequest` (optional, default `GENERAL`) và `ProductResponse`.
* **`REQ-PRD-011` — Bộ lọc theo `category` trên API & Màn hình Danh sách Sản phẩm:**
  - API `GET /api/v1/products` nhận thêm query param tùy chọn `category`.
  - Màn hình `ProductListPage` bổ sung dropdown lọc `Danh mục` (i18n `vi`/`en`) và hiển thị cột `Danh mục` trong bảng.
