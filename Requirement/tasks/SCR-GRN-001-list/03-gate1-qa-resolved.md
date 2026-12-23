# Gate 1 — Điểm Cần Xác Nhận Đã Chốt (`SCR-GRN-001`)

* **Trạng thái Gate 1:** `RESOLVED` (Đã chốt đủ 5/5 câu hỏi từ `gate1-qa.md` ngày 2026-12-22 — sẵn sàng chạy `/resume SCR-GRN-001` hoặc `/gate2-plan SCR-GRN-001`).

| Mã Q&A | Câu hỏi | Quyết định đã chốt |
| --- | --- | --- |
| **Q-01** | `confirmedValueThisMonth` tính theo `receipt_date` hay `confirmed_at`, và KPI có ăn theo bộ lọc không? | **Phương án B:** Tính theo **`confirmed_at` (`TIMESTAMPTZ` UTC)** trong tháng hiện tại theo UTC (`[firstDayOfMonth 00:00Z, firstDayNextMonth 00:00Z)`). API `/summary` tính **toàn cục** (không nhận query filter, giữ nguyên OpenAPI). |
| **Q-02** | Có kiểm tra `@Version` trên `DELETE` và cascade soft-delete xuống `goods_receipt_items` không? | **Phương án A:** Giữ nguyên OpenAPI v1.0.0 (không bắt buộc `version` / `If-Match` trên `DELETE`; chỉ chặn trạng thái khác `DRAFT` bằng `422 GEO-422-STATE`). Chỉ gọi `markDeleted()` trên header `goods_receipts` trong 1 transaction; mọi truy vấn item luôn join qua header có `deleted_at IS NULL`. |
| **Q-03** | Phạm vi quyền xem/xóa (creator, warehouse/tenant) và hiển thị nút khi chỉ có `GRN_READ`? | **Phương án A:** Trong phạm vi `SCR-GRN-001` v1.0.0, mọi user có `GRN_READ` xem được toàn bộ danh sách/KPI và mọi user có `GRN_WRITE` xóa mềm được phiếu `DRAFT` (chưa giới hạn theo creator/kho/tenant). Trên UI, user chỉ có `GRN_READ` **ẩn hẳn** nút `Sửa` / `Xóa` khỏi DOM; BE vẫn bắt buộc kiểm `@PreAuthorize("hasAuthority('GRN_WRITE')")`. |
| **Q-04** | Định dạng hiển thị tiền tệ và lọc NCC/Kho `INACTIVE`? | **Phương án A:** UI hiển thị tiền tệ theo locale `vi`/`en` với **`0` số thập phân** (mặc định `VND`); BE/DB giữ nguyên `BigDecimal` / `NUMERIC(18,2)` scale `2`, `HALF_UP`. Dropdown lọc NCC/Kho chỉ hiển thị bản ghi `ACTIVE`. |
| **Q-05** | Xử lý `keyword`, khoảng ngày đơn lẻ, phân trang và mã lỗi `401`? | **Phương án A:** BE tự `trim()` `keyword` (rỗng/whitespace coi như không lọc) và escape ký tự wildcard SQL (`%`, `_`, `\`). Cho phép gửi đơn lẻ `fromDate` hoặc `toDate` (inclusive `>=` / `<=`); `fromDate > toDate` hoặc `size > 100` (mặc định `20`) trả `400 GEO-400`. Whitelist cột `sort` cố định và bổ sung khai báo `401 Unauthorized` (JWT thiếu/hết hạn) trong đặc tả lỗi. |

### Ghi chú rà soát phụ (không chặn)
- Giữ nguyên `itemCount` và `createdAt` là `required` trong OpenAPI contract dù wireframe bảng chưa hiển thị cột riêng.
- Việc khởi tạo 3 bảng DB (`grn_number_sequences`, `goods_receipts`, `goods_receipt_items`) và partial unique index `uq_goods_receipts_grn_number_active` sẽ được kiểm tra chi tiết ở Wave 1 (`07-db-changes.md`).
