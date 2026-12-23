# B1 Test Scenarios (Do Tester / QA Viết — Bắt buộc cho High Risk)

* **QA Owner:** Le Van QA · **Trạng thái:** ĐÃ CHỐT

| Test ID | Req ID | Loại Test | Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| `TC-PO-01` | `REQ-PO-001` | Unit + IT | Tạo PO hợp lệ gồm 2 dòng hàng có số thập phân (`qty=1.333, price=100.55`) | `201 Created`, `poNumber` đúng format `PO-YYYYMM-NNNN`, `lineTotal` làm tròn `HALF_UP` 2 số, `totalAmount = sum(lineTotal)`, `status=DRAFT` |
| `TC-PO-02` | `REQ-PO-001` | Unit | Tạo PO với `supplierId` có `customer_type = 'CUSTOMER'` (không phải `SUPPLIER`/`BOTH`) | Ném `GeoBusinessException(VALIDATION_FAILED)` → `400` |
| `TC-PO-03` | `REQ-PO-001` | Unit + IT | Tạo PO có 2 dòng hàng trùng `productId` hoặc `items` rỗng hoặc `expectedDeliveryDate` ở quá khứ | `400 Bad Request` (`GEO-400`) |
| `TC-PO-04` | `REQ-PO-002` | IT (TC) | Tìm kiếm theo `keyword`, `status`, `supplierId` khi DB có bản ghi `deleted_at IS NOT NULL` | Trả đúng phân trang `PageResponse`, không lộ bản ghi đã soft delete |
| `TC-PO-05` | `REQ-PO-003` | Unit + IT | User A (`PO_WRITE`) tạo & submit PO → User B (`PO_APPROVE`) approve thành công | `200 OK`, `status=APPROVED`, ghi đủ `approvedBy`, `approvedAt`, có `@GeoAuditLog` |
| `TC-PO-06` | `REQ-PO-003` | Unit + IT | User A (có cả `PO_WRITE` và `PO_APPROVE`) tự approve đơn do chính mình tạo | `403 Forbidden` (`GEO-403`) |
| `TC-PO-07` | `REQ-PO-003` | Unit | Gọi `approve` trực tiếp trên đơn đang ở trạng thái `DRAFT` (nhảy cóc) | `422 Unprocessable Entity` (`GEO-422-STATE`) |
| `TC-PO-08` | `REQ-PO-004` | Unit + IT | Hủy đơn `SUBMITTED` có `cancelReason` hợp lệ; thử hủy đơn `APPROVED` | `SUBMITTED → CANCELLED` thành công; `APPROVED` trả `422` (`GEO-422-STATE`) |
| `TC-PO-09` | `REQ-PO-005` | IT (TC) | Gửi request `approve` với `version` cũ (khác DB hiện tại) | `409 Conflict` (`GEO-409-LOCK`) |
| `TC-PO-10` | `REQ-PO-006` | FE (Vitest) | Mở `PurchaseOrderForm`, thêm 2 dòng hàng, nhập `qty` & `unitPrice` → kiểm tra hiển thị `totalAmount` real-time và validate khi xóa hết dòng hàng | Tổng tiền tính đúng real-time; báo lỗi Zod i18n khi `items` rỗng |
| `TC-PO-11` | `REQ-PO-006` | FE (Vitest) | Render `PurchaseOrderDetailPage` với `status=SUBMITTED` khi `currentUserId === createdBy` vs `currentUserId !== createdBy` | Ẩn nút `Approve` khi là người tạo; hiện nút `Approve` khi khác người tạo & có quyền `PO_APPROVE` |
