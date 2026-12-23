# UI Specification — `SCR-GRN-002`: Tạo mới & Chỉnh sửa Phiếu Nhập Kho (`GoodsReceiptFormPage`)

* **FE Feature Folder:** `frontend/src/features/goods-receipt/`
* **Routes:** `/goods-receipts/new` · `/goods-receipts/:id/edit`
* **Quyền truy cập:** `GRN_WRITE`

## 1. Wireframe Bố cục Màn hình (`GoodsReceiptFormPage`)
```text
+---------------------------------------------------------------------------------------------------+
| [< Quay lại]  Tạo mới / Chỉnh sửa Phiếu nhập kho                           [Hủy]  [Lưu nháp]     |
+---------------------------------------------------------------------------------------------------+
| [Nhà cung cấp *     v]  [Kho nhập *        v]  [Ngày nhập * YYYY-MM-DD]  [Số tham chiếu (PO)...]  |
| [Ghi chú (tối đa 500 ký tự)...                                                                  ] |
+---------------------------------------------------------------------------------------------------+
| Danh sách dòng hàng                                                              [+ Thêm dòng]    |
| Sản phẩm *    | SL Đặt | Thực nhận | Từ chối | Thiếu | Đơn giá    | Số lô | Hạn dùng   | Thành tiền|
| [SKU-01... v] |   10   |     8     |    1    |   1   | 100,000.00 | L001  | 2027-06-01 | 800,000.00|
| [SKU-02... v] |    5   |     5     |    0    |   0   |  50,000.00 | L002  | 2027-12-01 | 250,000.00|
+---------------------------------------------------------------------------------------------------+
|                                                      Tổng giá trị đạt chuẩn:  1,050,000.00 VND    |
+---------------------------------------------------------------------------------------------------+
```

## 2. Đặc tả Trường, Validation (Zod) & i18n Keys

| Trường / Control | Kiểu Control | Bắt buộc | Validation (`zodResolver`) | i18n Key |
| --- | --- | :---: | --- | --- |
| Nhà cung cấp (`supplierId`) | `<Select showSearch>` | Có | UUID hợp lệ (chỉ `SUPPLIER`/`BOTH` đang `ACTIVE`) | `grn.fields.supplier` |
| Kho nhập (`warehouseId`) | `<Select>` | Có | UUID hợp lệ (chỉ `ACTIVE`) | `grn.fields.warehouse` |
| Ngày nhập (`receiptDate`) | `<DatePicker>` | Có | Định dạng `YYYY-MM-DD` | `grn.fields.receiptDate` |
| Số tham chiếu (`referenceDocNo`) | `<Input>` | Không | `maxLength = 64` | `grn.fields.referenceDocNo` |
| Ghi chú (`note`) | `<TextArea>` | Không | `maxLength = 500` | `grn.fields.note` |
| Dòng hàng (`items`) | Editable Table (`useFieldArray`) | Có | `1..100` dòng; không trùng `productId` | `grn.fields.items` |
| `orderedQty` / `receivedQty` / `rejectedQty` | `<InputNumber>` | Có | `orderedQty > 0`; `receivedQty, rejectedQty >= 0`; chéo: `received + rejected <= ordered` | `grn.fields.orderedQty`, `grn.fields.receivedQty`, `grn.fields.rejectedQty` |
| `unitPrice` | `<InputNumber>` | Có | `>= 0`, tối đa 2 số thập phân | `grn.fields.unitPrice` |
| `lotNumber` / `expiryDate` | `<Input>` / `<DatePicker>` | Không | `lotNumber <= 64`; `expiryDate` định dạng `YYYY-MM-DD` | `grn.fields.lotNumber`, `grn.fields.expiryDate` |
| Chênh lệch (`shortageQty`) & Tổng (`totalAmount`) | Read-only computed | Auto | `ordered - received - rejected`; `sum(round2(received * price))` | `grn.fields.shortageQty`, `grn.fields.totalAmount` |

## 3. Tương tác, Chống Double-Submit & Xử lý Lỗi
- Nút **`Lưu nháp`** bị disabled khi `isPending || isSubmitting` (tránh gửi lặp request tạo 2 phiếu).
- Nếu API trả `400`/`422`: giữ nguyên toàn bộ dữ liệu đang nhập và focus vào trường lỗi đầu tiên (`aria-invalid="true"`, `role="alert"`).
- Nếu API trả `409 Conflict` khi chỉnh sửa: hiển thị cảnh báo kèm nút **Tải lại dữ liệu mới nhất** (invalidate detail query).
- Đầy đủ key parity 1-1 trong `locales/vi.json` & `locales/en.json`.
