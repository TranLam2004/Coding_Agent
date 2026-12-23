# GEO-ERP — Tài liệu Dự án & Bộ Hồ sơ Kỹ thuật

Kho tài liệu chuẩn của hệ thống **GEO-ERP** (**Java 21 / Spring Boot 3.3 + React 18 / TypeScript 5.5 + PostgreSQL 16 / Flyway + Common Framework nội bộ `geo-common` v3.4.2**).

## Cấu trúc thư mục

* `docs/` — **Tài liệu kỹ thuật cấp dự án:**
  - `A1-architecture/` — Kiến trúc tổng thể, cấu trúc package/thư mục, Tech Stack & danh sách dependency được phép dùng.
  - `A2-guidelines/` — Coding guideline BE & FE, Anti-pattern, Lint/Sonar rules và mã nguồn mẫu chuẩn CRUD `Customer` (`golden-sample-customer/`).
  - `A3-common-framework/` — Public API, hướng dẫn sử dụng, Release Notes `v3.4.2` và Known Issues của `geo-common-framework`.
  - `A4-database/` — Schema DDL hiện tại, quy ước thiết kế DB và quy tắc Flyway migration.
  - `A5-design-guide/` — Hướng dẫn đọc tài liệu Design, Glossary nghiệp vụ và quy tắc đánh mã Requirement ID.
  - `A6-testing/` — Chiến lược kiểm thử (Unit, Testcontainers, FE Vitest), Test mẫu và quy ước tạo dữ liệu test.
* `governance/` — **Quy chuẩn bàn giao, DoD, phân quyền thay đổi mã nguồn, quy tắc xử lý điểm chưa rõ và lệnh build/test.**
* `tasks/` — **Hồ sơ đặc tả theo từng Task phát triển:**
  - `TASK-2026-042-purchase-order/` *(Risk: High)* — Quản lý Đơn mua hàng (`PurchaseOrder`), đầy đủ 12 hồ sơ đầu vào.
  - `TASK-2026-045-product-category/` *(Risk: Low)* — Bổ sung phân loại danh mục sản phẩm (`Product.category`).
* [INDEX.md](./INDEX.md) — Mục lục tra cứu nhanh toàn bộ tài liệu theo phòng ban / vai trò phụ trách.
