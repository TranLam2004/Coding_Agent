# A6.3 — Test Data & Fixture Convention

> **Owner:** QA | **Version:** 1.0.0

## 1. Quy ước Builder (Backend)
* Đặt tại `src/test/java/com/geo/erp/<module>/fixture/<Entity>TestDataBuilder.java`.
* Cung cấp factory methods rõ trạng thái:
  - `aDraftPurchaseOrder()`
  - `aSubmittedPurchaseOrder()`
  - `anApprovedPurchaseOrder()`
* Mọi mã duy nhất (`poNumber`, `sku`, `customerCode`) trong test phải dùng hậu tố ngẫu nhiên hoặc sequence riêng để chạy song song không bị đụng `UNIQUE` constraint.

## 2. Quy ước Mock & Fixture (Frontend)
* Đặt tại `src/features/<feature>/__tests__/fixtures/<feature>Fixtures.ts`.
* Khớp 100% với OpenAPI Response Schema (`ApiResponse<T>` / `PageResponse<T>`).

## 3. Dọn dẹp dữ liệu
* Integration Test dùng `@Sql` cleanup hoặc truncate bảng theo thứ tự khóa ngoại (con trước, cha sau) ở `@BeforeEach` để mỗi test hoàn toàn độc lập.
