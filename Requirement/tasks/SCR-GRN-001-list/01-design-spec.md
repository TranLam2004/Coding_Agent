# Design Specification — `SCR-GRN-001`: Danh sách Phiếu Nhập Kho (`GoodsReceiptListPage`)

* **Mã màn hình:** `SCR-GRN-001`
* **Phiên bản Design:** `v1.0.0` (2026-12-22)
* **Module:** `inventory` (Nhập kho & Tồn kho)
* **Mức rủi ro:** `Medium`
* **Màn hình liên quan:** `SCR-GRN-002` (Tạo/Sửa Phiếu nhập kho) · `SCR-GRN-003` (Chi tiết/Xác nhận/Hủy Phiếu nhập kho)

## 1. Tổng quan & Phạm vi
Xây dựng màn hình **Danh sách Phiếu Nhập Kho** phục vụ nhân viên kho & quản lý thu mua tra cứu, lọc đa tiêu chí, theo dõi nhanh số liệu KPI theo trạng thái và xóa mềm phiếu đang ở trạng thái nháp (`DRAFT`). Đồng thời khởi tạo cấu trúc 3 bảng cơ sở dữ liệu nền cho toàn bộ phân hệ Phiếu nhập kho.

* **Out-of-Scope (thuộc màn hình khác):**
  - Tạo mới & chỉnh sửa nội dung phiếu (`SCR-GRN-002`).
  - Xem chi tiết dòng hàng, xác nhận cộng tồn kho & hủy phiếu (`SCR-GRN-003`).

## 2. Yêu cầu chức năng (Requirement IDs)

* **`REQ-GRN-001` — Tìm kiếm & phân trang Danh sách Phiếu nhập kho:**
  - API `GET /api/v1/goods-receipts` yêu cầu quyền `GRN_READ`.
  - Hỗ trợ lọc kết hợp (AND):
    - `keyword` (tối đa 100 ký tự): tìm không phân biệt hoa thường trên `grn_number`, `reference_doc_no`, hoặc tên nhà cung cấp (`customers.name`).
    - `status`: `DRAFT` | `CONFIRMED` | `CANCELLED`.
    - `supplierId` (UUID), `warehouseId` (UUID).
    - `fromDate`, `toDate` (`YYYY-MM-DD`, lọc theo `receipt_date`). Nếu `fromDate > toDate` → trả `400 Bad Request` (`GEO-400`).
  - Phân trang chuẩn `PageResponse<GoodsReceiptSummaryResponse>`: `page >= 0` (mặc định `0`), `size` từ `1..100` (mặc định `20`), sắp xếp mặc định `created_at DESC`.
  - Loại trừ tuyệt đối bản ghi đã xóa mềm (`deleted_at IS NULL`) kể cả trên truy vấn thống kê/native SQL (`KI-02`).

* **`REQ-GRN-002` — Thống kê nhanh KPI đầu trang:**
  - API `GET /api/v1/goods-receipts/summary` yêu cầu quyền `GRN_READ`.
  - Trả về: `totalCount`, `draftCount`, `confirmedCount`, `cancelledCount`, `confirmedValueThisMonth` (`BigDecimal`, scale `2`, tính theo tháng hiện tại UTC).
  - Bắt buộc chỉ tính các phiếu chưa xóa mềm (`deleted_at IS NULL`).

* **`REQ-GRN-003` — Xóa mềm Phiếu nhập kho ở trạng thái `DRAFT`:**
  - API `DELETE /api/v1/goods-receipts/{id}` yêu cầu quyền `GRN_WRITE`.
  - Chỉ cho phép xóa mềm (`entity.markDeleted(currentUserId)`) khi phiếu ở trạng thái `DRAFT`.
  - Phiếu đã `CONFIRMED` hoặc `CANCELLED` → chặn với `422 Unprocessable Entity` (`GEO-422-STATE`).
  - Không tồn tại hoặc đã xóa mềm trước đó → trả `404 Not Found` (`GEO-404`).
  - Trả về `204 No Content` khi xóa thành công. Ghi nhận `@GeoAuditLog` (tránh self-invocation `KI-01`).

## 3. Liên kết điều hướng từ màn hình này
- Nút **`+ Tạo phiếu nhập`** (chỉ hiện khi có `GRN_WRITE`) → điều hướng sang `SCR-GRN-002` (`/goods-receipts/new`).
- Click **Mã phiếu** hoặc nút **`Xem chi tiết`** → điều hướng sang `SCR-GRN-003` (`/goods-receipts/:id`).
- Nút **`Sửa`** (chỉ hiện khi `status === 'DRAFT'` và có `GRN_WRITE`) → điều hướng sang `SCR-GRN-002` (`/goods-receipts/:id/edit`).
- Nút **`Xóa`** (chỉ hiện khi `status === 'DRAFT'` và có `GRN_WRITE`) → mở `ConfirmModal`, gọi `DELETE /api/v1/goods-receipts/{id}` rồi làm mới cả danh sách & KPI.
