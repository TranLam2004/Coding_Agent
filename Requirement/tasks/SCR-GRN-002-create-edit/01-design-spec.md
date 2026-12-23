# Design Specification — `SCR-GRN-002`: Tạo mới & Chỉnh sửa Phiếu Nhập Kho (`GoodsReceiptFormPage`)

* **Mã màn hình:** `SCR-GRN-002`
* **Phiên bản Design:** `v1.0.0` (2026-12-22)
* **Module:** `inventory` (Nhập kho & Tồn kho)
* **Mức rủi ro:** `High`
* **Phụ thuộc schema:** Dùng 3 bảng đã khởi tạo ở `SCR-GRN-001` (`grn_number_sequences`, `goods_receipts`, `goods_receipt_items`) — **KHÔNG có thay đổi DB mới**.

## 1. Tổng quan & Phạm vi
Xây dựng màn hình Form dùng chung cho **Tạo mới (`/goods-receipts/new`)** và **Chỉnh sửa nháp (`/goods-receipts/:id/edit`)** Phiếu nhập kho, hỗ trợ bảng dòng hàng động, kiểm tra chéo số lượng nhận/từ chối/đặt hàng và tự tính tổng giá trị nhập kho real-time.

## 2. Yêu cầu chức năng (Requirement IDs)

* **`REQ-GRN-004` — Tạo mới Phiếu nhập kho ở trạng thái `DRAFT`:**
  - API `POST /api/v1/goods-receipts` yêu cầu quyền `GRN_WRITE`.
  - Chọn Nhà cung cấp (`supplierId`, bắt buộc tồn tại trong `customers` với `customer_type IN ('SUPPLIER','BOTH')` và `status = 'ACTIVE'`).
  - Chọn Kho nhập (`warehouseId`, `status = 'ACTIVE'`), Ngày nhập (`receiptDate`, `YYYY-MM-DD`), Số chứng từ tham chiếu (`referenceDocNo`, tùy chọn, tối đa 64 ký tự), Ghi chú (`note`, tùy chọn, tối đa 500 ký tự).
  - Danh sách dòng hàng `items` (bắt buộc `1..100` dòng, không trùng `productId` trong cùng 1 phiếu):
    - `productId`: sản phẩm tồn tại và đang `ACTIVE`.
    - `orderedQty > 0` (tối đa 3 số thập phân).
    - `receivedQty >= 0`, `rejectedQty >= 0` (tối đa 3 số thập phân).
    - Ràng buộc chéo: **`receivedQty + rejectedQty <= orderedQty`**.
    - `unitPrice >= 0` (`BigDecimal`).
    - `lotNumber` (tùy chọn, tối đa 64 ký tự), `expiryDate` (tùy chọn, `YYYY-MM-DD`).
  - Hệ thống tự sinh `grnNumber` theo định dạng `GRN-YYYYMM-NNNN` (atomic lock trên `grn_number_sequences`, reset đầu tháng UTC).
  - Công thức tiền tệ (chỉ tính trên số lượng thực nhận đạt chất lượng `receivedQty`):
    - `lineTotal = (receivedQty * unitPrice).setScale(2, RoundingMode.HALF_UP)`
    - `totalAmount = sum(lineTotal)`
  - *Điểm cần xác nhận (để test Gate 1 Stop-and-Ask):* Chưa nói rõ (1) có cho phép tạo phiếu khi tất cả dòng hàng đều có `receivedQty = 0` không, và (2) `expiryDate` có bắt buộc `> receiptDate` không.

* **`REQ-GRN-005` — Chỉnh sửa Phiếu nhập kho ở trạng thái `DRAFT` (Optimistic Locking):**
  - API `PUT /api/v1/goods-receipts/{id}` yêu cầu quyền `GRN_WRITE`.
  - Bắt buộc truyền `version` trong request body; nếu `request.version != entity.version` → trả `409 Conflict` (`GEO-409-LOCK`).
  - Chỉ cho phép chỉnh sửa khi phiếu đang ở trạng thái `DRAFT`; phiếu `CONFIRMED` / `CANCELLED` → trả `422 Unprocessable Entity` (`GEO-422-STATE`).
  - Áp dụng lại toàn bộ validation dòng hàng & tính lại `totalAmount` bằng `BigDecimal HALF_UP` (không tin `totalAmount` gửi từ client).

* **`REQ-GRN-006` — Giao diện Form động & Chống Double-Submit:**
  - Bảng dòng hàng dùng `react-hook-form` + `useFieldArray` + `zodResolver`.
  - Hiển thị real-time chênh lệch từng dòng (`shortageQty = orderedQty - receivedQty - rejectedQty`), `lineTotal` và `totalAmount`.
  - Khóa nút Lưu khi `isPending || isSubmitting`; giữ nguyên dữ liệu form khi backend trả `400`/`422`; cảnh báo rõ kèm nút Reload khi gặp `409 Conflict`.
