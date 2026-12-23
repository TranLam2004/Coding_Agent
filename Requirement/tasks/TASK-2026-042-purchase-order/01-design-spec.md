# Design Specification — `TASK-2026-042`: Quản lý Đơn mua hàng (`PurchaseOrder`)

* **Phiên bản Design:** `v2.3.1` (2026-12-18)
* **BA Owner:** Pham Thi BA
* **Mức rủi ro:** `High`

## 1. Tổng quan & Phạm vi
Xây dựng chức năng tạo, tìm kiếm, xem chi tiết, trình duyệt (`SUBMIT`), phê duyệt (`APPROVE`) và hủy (`CANCEL`) Đơn mua hàng (`PurchaseOrder`) cho bộ phận Thu mua & Quản lý Kho.
* **Out-of-Scope:** Tạo phiếu nhập kho thực tế (GRN) và thanh toán kế toán sẽ làm ở sprint sau.

## 2. Yêu cầu chức năng (Requirement IDs)

* **`REQ-PO-001` — Tạo mới Đơn mua hàng ở trạng thái `DRAFT`:**
  - Chọn Nhà cung cấp (`supplierId`, phải tồn tại trong bảng `customers` với `customer_type IN ('SUPPLIER','BOTH')` và `status = 'ACTIVE'`), Kho nhập (`warehouseId`, `status = 'ACTIVE'`), Ngày dự kiến giao hàng (`expectedDeliveryDate`), Ghi chú (`note`, tối đa 500 ký tự) và danh sách dòng hàng `items` (tối thiểu 1 dòng, tối đa 100 dòng).
  - Mỗi dòng hàng gồm `productId` (sản phẩm đang `ACTIVE`, không trùng `productId` trong cùng 1 đơn), `quantity` (`> 0`, tối đa 3 số thập phân), `unitPrice` (`>= 0`, `BigDecimal`).
  - Hệ thống tự sinh `poNumber` theo format `PO-YYYYMM-NNNN` (VD: `PO-202612-0001`) và tự tính `lineTotal = quantity * unitPrice` (làm tròn `HALF_UP` 2 số thập phân), `totalAmount = sum(lineTotal)`.
* **`REQ-PO-002` — Tìm kiếm & Xem chi tiết Đơn mua hàng:**
  - Phân trang chuẩn `PageResponse<PurchaseOrderSummaryResponse>`, lọc theo `keyword` (tìm trên `poNumber` hoặc tên nhà cung cấp), `status`, `supplierId`, `warehouseId`, khoảng ngày `fromDate`–`toDate`.
  - Xem chi tiết trả về đầy đủ header + danh sách `items` (kèm tên sản phẩm, SKU, đơn vị tính).
* **`REQ-PO-003` — Trình duyệt (`DRAFT → SUBMITTED`) & Phê duyệt (`SUBMITTED → APPROVED`):**
  - Chỉ người có quyền `PO_WRITE` mới được tạo/sửa/submit; chỉ người có quyền `PO_APPROVE` mới được approve.
  - Người tạo đơn (`createdBy`) **KHÔNG được tự phê duyệt** đơn của chính mình (`FORBIDDEN_ACTION`).
  - Ghi nhận `approvedBy`, `approvedAt` và bắt buộc gắn `@GeoAuditLog`.
* **`REQ-PO-004` — Hủy Đơn mua hàng (`DRAFT | SUBMITTED → CANCELLED`):**
  - Cho phép hủy đơn ở trạng thái `DRAFT` hoặc `SUBMITTED` với lý do hủy bắt buộc (`cancelReason`, tối đa 300 ký tự).
  - Đơn đã `APPROVED` hoặc đã `CANCELLED` **KHÔNG** được hủy (`GeoErrorCode.INVALID_STATE_TRANSITION`).
* **`REQ-PO-005` — Chống xung đột đồng thời (Optimistic Locking):**
  - Mọi thao tác cập nhật/chuyển trạng thái (`update`, `submit`, `approve`, `cancel`) phải kiểm tra `version` (từ `BaseAuditableEntity`); nếu sai version trả `409 Conflict` (`GEO-409-LOCK`).
* **`REQ-PO-006` — Giao diện Quản lý Đơn mua hàng (FE):**
  - Màn hình danh sách (bộ lọc + bảng phân trang + tag màu trạng thái) và màn hình Tạo/Chi tiết (form động thêm/xóa dòng hàng, tự động hiển thị tổng tiền real-time, hiển thị nút Submit/Approve/Cancel đúng theo trạng thái và quyền người dùng, đầy đủ i18n `vi`/`en`).

## 3. Vòng đời trạng thái (State Machine)
```text
DRAFT ──(submit: PO_WRITE)──▶ SUBMITTED ──(approve: PO_APPROVE, actor != createdBy)──▶ APPROVED
  │                               │
  └──(cancel: cancelReason)───────┴──(cancel: cancelReason)──▶ CANCELLED
```
