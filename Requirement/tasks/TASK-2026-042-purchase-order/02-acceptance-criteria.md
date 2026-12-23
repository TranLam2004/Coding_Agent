# Acceptance Criteria — `TASK-2026-042` (`PurchaseOrder`)

1. **[REQ-PO-001]** Tạo đơn mua hàng hợp lệ trả về `201 Created`, `poNumber` đúng format `PO-YYYYMM-NNNN`, trạng thái `DRAFT`, `totalAmount` bằng tổng `lineTotal` làm tròn 2 chữ số thập phân (`HALF_UP`).
2. **[REQ-PO-001]** Tạo đơn với `supplierId` là `CUSTOMER` thuần (không phải `SUPPLIER`/`BOTH`), hoặc `items` rỗng, hoặc trùng `productId` trong cùng đơn, hoặc `quantity <= 0` → trả về `400 Bad Request` / `422` với mã lỗi đúng OpenAPI Spec.
3. **[REQ-PO-002]** API `GET /api/v1/purchase-orders` hỗ trợ lọc kết hợp `keyword`, `status`, `supplierId`, `warehouseId` và không trả về bản ghi đã soft delete (`deleted_at IS NOT NULL`).
4. **[REQ-PO-003]** Chuyển trạng thái `DRAFT → SUBMITTED → APPROVED` thành công; người tạo (`createdBy`) tự gọi `approve` bị chặn với `403 Forbidden` (`GEO-403`). Chuyển nhảy cóc `DRAFT → APPROVED` bị chặn với `422` (`GEO-422-STATE`).
5. **[REQ-PO-004]** Hủy đơn ở `DRAFT`/`SUBMITTED` không có `cancelReason` trả `400`; hủy đơn đã `APPROVED` trả `422` (`GEO-422-STATE`).
6. **[REQ-PO-005]** Gửi `version` cũ khi `approve` hoặc `cancel` trả về `409 Conflict` (`GEO-409-LOCK`).
7. **[REQ-PO-006]** Trên UI, tổng tiền tự động cập nhật ngay khi sửa số lượng/đơn giá; nút `Approve` chỉ hiển thị khi `status === 'SUBMITTED'` và user có quyền `PO_APPROVE` và `currentUserId !== po.createdBy`; 100% nhãn dùng i18n.
