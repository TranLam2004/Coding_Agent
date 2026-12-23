# A6.2 — Test Mẫu (BE & FE)

> **Owner:** Tech Lead | **Version:** 1.0.0

> Xem mã nguồn đầy đủ tại `docs/A2-guidelines/golden-sample-customer/test-customer-sample.md`.

## Quy ước viết Test chuẩn (AAA Pattern)
1. **Arrange:** Dùng Test Data Builder (`PurchaseOrderTestDataBuilder.aDraftOrder().build()`) thay vì gọi 10 hàm `set*()` lặp lại trong từng test.
2. **Act:** Gọi đúng 1 hành động cần kiểm chứng.
3. **Assert:** Dùng AssertJ (`assertThat(...)`) ở BE và `@testing-library/jest-dom` (`expect(...).toBeInTheDocument()`) ở FE. Kiểm tra cả HTTP status, error code (`GEO-422-STATE`) lẫn dữ liệu lưu trong DB thật (ở IT).
