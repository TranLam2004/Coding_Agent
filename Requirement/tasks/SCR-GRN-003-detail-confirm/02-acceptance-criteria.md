# Acceptance Criteria — `SCR-GRN-003` (`GoodsReceiptDetailPage`)

1. **[REQ-GRN-007]** Gọi `GET /api/v1/goods-receipts/{id}` với quyền `GRN_READ` trả `200 OK` kèm đầy đủ header + `items` + `shortageQty`; ID không tồn tại hoặc đã xóa mềm trả `404` (`GEO-404`).
2. **[REQ-GRN-007]** Gọi `GET /api/v1/warehouses/{warehouseId}/stocks` trả `200 OK` phân trang đúng `onHandQty`, `reservedQty`, `availableQty = onHandQty - reservedQty`; `size > 100` trả `400`.
3. **[REQ-GRN-008]** User có `GRN_CONFIRM` (khác `createdBy`) gọi `POST /api/v1/goods-receipts/{id}/confirm` trên phiếu `DRAFT` trả `200 OK`, chuyển `status = CONFIRMED`, ghi `confirmedBy`/`confirmedAt`, cộng đúng `receivedQty` vào `warehouse_stocks.on_hand_qty`, tạo đủ bản ghi `stock_movements` (`RECEIPT_IN`) và lưu `@GeoAuditLog`.
4. **[REQ-GRN-008]** Nếu dòng hàng có `receivedQty = 0` (chỉ có `rejectedQty`), **không** tạo bản ghi `stock_movements` thừa cho dòng đó.
5. **[REQ-GRN-008]** Người tạo (`createdBy`) tự gọi `confirm` bị chặn với `403 Forbidden` (`GEO-403`); gửi `version` cũ trả `409 Conflict` (`GEO-409-LOCK`); confirm lại phiếu đã `CONFIRMED`/`CANCELLED` trả `422` (`GEO-422-STATE`).
6. **[REQ-GRN-008]** Đảm bảo atomicity: nếu lỗi xảy ra khi ghi `stock_movements`, toàn bộ transaction (trạng thái phiếu + tồn kho) rollback sạch.
7. **[REQ-GRN-009]** Hủy phiếu `DRAFT` thiếu `cancelReason` (hoặc chỉ whitespace) trả `400`; hủy phiếu đã `CONFIRMED` trả `422` (`GEO-422-STATE`); gửi `version` cũ trả `409`; hủy hợp lệ trả `200 OK` (`status = CANCELLED`), **không** làm thay đổi tồn kho.
8. **[REQ-GRN-007][REQ-GRN-008][REQ-GRN-009]** Trên UI: nút `Xác nhận nhập kho` chỉ hiện khi `status === 'DRAFT' && hasScope('GRN_CONFIRM') && currentUserId !== createdBy`; Modal hủy bắt buộc nhập lý do 1–300 ký tự; hiển thị rõ tồn kho hiện tại ↔ tồn sau xác nhận; đạt WCAG 2.2 AA & i18n `vi`/`en`.
