# Acceptance Criteria — `SCR-GRN-002` (`GoodsReceiptFormPage`)

1. **[REQ-GRN-004]** Gọi `POST /api/v1/goods-receipts` hợp lệ trả `201 Created`, `grnNumber` đúng mẫu `GRN-YYYYMM-NNNN`, trạng thái `DRAFT`, `lineTotal` = `round2_HALF_UP(receivedQty * unitPrice)` và `totalAmount` = tổng `lineTotal` (tính hoàn toàn phía server).
2. **[REQ-GRN-004]** Nhà cung cấp là `CUSTOMER` thuần (hoặc `INACTIVE`), kho `INACTIVE`, sản phẩm `INACTIVE`, `items` rỗng, trùng `productId`, hoặc `receivedQty + rejectedQty > orderedQty` → trả `400 Bad Request` / `422` đúng `GeoErrorCode`.
3. **[REQ-GRN-004]** Kiểm tra độ chính xác làm tròn: `receivedQty = 1.335`, `unitPrice = 100.00` → `lineTotal = 133.50`; `receivedQty = 2.000`, `unitPrice = 33.335` → `lineTotal = 66.67` (`HALF_UP`).
4. **[REQ-GRN-005]** Cập nhật `PUT /api/v1/goods-receipts/{id}` khi phiếu ở `DRAFT` với đúng `version` trả `200 OK` và tăng `version` lên `+1`.
5. **[REQ-GRN-005]** Gửi `version` cũ trả `409 Conflict` (`GEO-409-LOCK`); sửa phiếu đã `CONFIRMED`/`CANCELLED` trả `422` (`GEO-422-STATE`); sửa ID không tồn tại hoặc đã xóa mềm trả `404` (`GEO-404`).
6. **[REQ-GRN-006]** Trên UI `GoodsReceiptFormPage`: thêm/xóa dòng hàng hoạt động mượt, hiển thị lỗi inline từng ô bằng i18n keys (`vi.json`/`en.json`), tự cập nhật `shortageQty` & `totalAmount` real-time.
7. **[REQ-GRN-006]** Khi đang gửi request lưu, nút `Lưu nháp` bị disabled chống double-submit; nếu API trả `409 Conflict`, hiện thông báo kèm nút tải lại dữ liệu mới nhất; đạt keyboard navigation & `role="alert"` cho lỗi validation.
