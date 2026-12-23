# Design Specification — `SCR-GRN-003`: Chi tiết, Xác nhận Nhập Kho & Cập nhật Tồn Kho

* **Mã màn hình:** `SCR-GRN-003`
* **Phiên bản Design:** `v1.0.0` (2026-12-22)
* **Module:** `inventory` (Nhập kho & Tồn kho)
* **Mức rủi ro:** `High`
* **Bảng DB mới:** `warehouse_stocks`, `stock_movements` (xem `07-db-changes.md`).

## 1. Tổng quan & Phạm vi
Xây dựng màn hình **Chi tiết Phiếu nhập kho (`GoodsReceiptDetailPage`)** kèm 2 Modal (`ConfirmReceiptModal`, `CancelReceiptModal`) và khu vực xem trước biến động tồn kho theo từng sản phẩm trong kho đích.

## 2. Yêu cầu chức năng (Requirement IDs)

* **`REQ-GRN-007` — Xem chi tiết Phiếu nhập kho & tra cứu tồn kho hiện tại:**
  - API `GET /api/v1/goods-receipts/{id}` (`GRN_READ`): trả về đầy đủ header + danh sách `items` (kèm `sku`, `productName`, `unit`, `shortageQty = orderedQty - receivedQty - rejectedQty`). Bản ghi đã xóa mềm → `404` (`GEO-404`).
  - API `GET /api/v1/warehouses/{warehouseId}/stocks` (`GRN_READ`): phân trang (`size <= 100`), trả tồn kho hiện hành (`onHandQty`, `reservedQty`, `availableQty = onHandQty - reservedQty`) để hiển thị cột tồn hiện tại & dự kiến sau xác nhận.

* **`REQ-GRN-008` — Xác nhận Nhập kho nguyên tử & cộng tồn kho (`DRAFT → CONFIRMED`):**
  - API `POST /api/v1/goods-receipts/{id}/confirm` yêu cầu quyền `GRN_CONFIRM`.
  - **Chống tự xác nhận:** Nếu `currentUserId == receipt.createdBy` → trả `403 Forbidden` (`GEO-403`).
  - **Optimistic Locking:** Bắt buộc kiểm `request.version == entity.version`; sai → `409 Conflict` (`GEO-409-LOCK`).
  - **State Machine:** Chỉ xác nhận phiếu `DRAFT`; phiếu `CONFIRMED` hoặc `CANCELLED` → `422` (`GEO-422-STATE`).
  - **Cập nhật nguyên tử trong 1 `@Transactional`:**
    1. Chuyển `status = 'CONFIRMED'`, gán `confirmedBy = currentUserId`, `confirmedAt = Instant.now()` (UTC).
    2. Với mỗi dòng hàng có `receivedQty > 0`: upsert `warehouse_stocks` theo `(warehouse_id, product_id)` cộng `on_hand_qty += received_qty` (khóa `SELECT ... FOR UPDATE` chống race condition khi 2 phiếu nhập cùng sản phẩm đồng thời).
    3. Ghi sổ cái bất biến `stock_movements` (`movement_type = 'RECEIPT_IN'`, `qty_delta = +received_qty`, `balance_after`, `ref_doc_id`, `ref_doc_no`).
    4. Ghi nhận `@GeoAuditLog` ở phương thức `public` qua ranh giới Spring bean (tránh self-invocation `KI-01`).

* **`REQ-GRN-009` — Hủy Phiếu nhập kho (`DRAFT → CANCELLED`):**
  - API `POST /api/v1/goods-receipts/{id}/cancel` yêu cầu quyền `GRN_WRITE`.
  - Bắt buộc truyền `version` (`409` nếu stale) và `cancelReason` (1–300 ký tự sau trim; rỗng → `400 Bad Request`).
  - Chỉ hủy được phiếu `DRAFT`; phiếu đã `CONFIRMED` hoặc đã `CANCELLED` → `422 Unprocessable Entity` (`GEO-422-STATE`) — không tự đảo tồn kho.
  - Ghi nhận `@GeoAuditLog`.

## 3. Vòng đời trạng thái (State Machine)
```text
DRAFT ──(confirm: GRN_CONFIRM, actor != createdBy, @Version)──▶ CONFIRMED (+ stock_movements RECEIPT_IN)
  │
  └──(cancel: GRN_WRITE, cancelReason 1..300, @Version)──────▶ CANCELLED (không ảnh hưởng tồn kho)
```
