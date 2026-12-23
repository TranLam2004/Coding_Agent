# UI Specification — `SCR-GRN-003`: Chi tiết, Xác nhận & Hủy Phiếu Nhập Kho

* **FE Feature Folder:** `frontend/src/features/goods-receipt/`
* **Route:** `/goods-receipts/:id`
* **Quyền truy cập route:** `GRN_READ`

## 1. Wireframe Bố cục Màn hình (`GoodsReceiptDetailPage`)
```text
+---------------------------------------------------------------------------------------------------+
| [< Quay lại]  GRN-202612-0001  [DRAFT]                       [Chỉnh sửa] [Hủy phiếu] [Xác nhận]  |
+---------------------------------------------------------------------------------------------------+
| Nhà cung cấp: Acme Supply   | Kho nhập: Kho HCM       | Ngày nhập: 2026-12-22  | Ref: PO-202612-1 |
| Người tạo: buyer-01         | Ngày tạo: 2026-12-22    | Người xác nhận: —      | Tổng: 1,050,000  |
| Ghi chú: Giao đợt 1 đủ chứng từ CO/CQ                                                             |
+---------------------------------------------------------------------------------------------------+
| SKU    | Tên SP        | SL Đặt | Thực nhận | Từ chối | Thiếu | Tồn hiện tại | Dự kiến sau | TT   |
| SKU-01 | Máy quét mã   |   10   |     8     |    1    |   1   |     20       |     28      |800,000|
| SKU-02 | Giấy in nhãn  |    5   |     5     |    0    |   0   |    100       |    105      |250,000|
+---------------------------------------------------------------------------------------------------+
```

## 2. Hai Modal Xác nhận Bắt buộc
- **`ConfirmReceiptModal`:** Hiển thị tóm tắt số dòng sẽ cộng tồn kho, tổng số lượng nhập thực tế & tổng giá trị; checkbox/thông báo rõ thao tác **không thể hoàn tác**; khóa nút khi `isPending`.
- **`CancelReceiptModal`:** Form `react-hook-form` + Zod với trường bắt buộc `cancelReason` (`TextArea`, `1..300` ký tự sau trim, bộ đếm ký tự, `role="alert"` khi rỗng).

## 3. Ma trận hiển thị nút hành động theo Trạng thái & Phân quyền
| Nút | Điều kiện hiển thị |
| --- | --- |
| **Chỉnh sửa** | `status === 'DRAFT'` AND `hasScope('GRN_WRITE')` |
| **Hủy phiếu** | `status === 'DRAFT'` AND `hasScope('GRN_WRITE')` |
| **Xác nhận nhập kho** | `status === 'DRAFT'` AND `hasScope('GRN_CONFIRM')` AND `currentUserId !== receipt.createdBy` |

## 4. Accessibility & i18n
- Toàn bộ nhãn/thông báo dùng `locales/vi.json` & `locales/en.json` (key prefix `grn.detail.*`, `grn.confirm.*`, `grn.cancel.*`).
- Discrepancy badge (`shortageQty > 0` / `rejectedQty > 0`) luôn kèm chữ rõ nghĩa (không chỉ tô màu cam/đỏ).
- Modal giữ focus trap và đóng được bằng phím `Escape`.
- Khi gặp `409 Conflict`, hiển thị cảnh báo kèm nút **Tải lại chi tiết mới nhất**.
