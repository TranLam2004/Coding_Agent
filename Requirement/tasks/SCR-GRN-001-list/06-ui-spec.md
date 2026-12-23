# UI Specification — `SCR-GRN-001`: Danh sách Phiếu Nhập Kho (`GoodsReceiptListPage`)

* **FE Feature Folder:** `frontend/src/features/goods-receipt/`
* **Route:** `/goods-receipts`
* **Quyền truy cập route:** `GRN_READ`

## 1. Wireframe Bố cục Màn hình (`GoodsReceiptListPage`)
```text
+---------------------------------------------------------------------------------------------------+
| [Tiêu đề: Quản lý Phiếu nhập kho]                                      [+ Tạo phiếu nhập]         |
+---------------------------------------------------------------------------------------------------+
| [Tổng số: 42]   [Nháp (DRAFT): 6]   [Đã xác nhận: 33]   [Đã hủy: 3]   [Giá trị tháng: 128,500,000]|
+---------------------------------------------------------------------------------------------------+
| [Tìm mã phiếu / chứng từ / NCC...] [Trạng thái v] [NCC v] [Kho nhập v] [Từ ngày - Đến ngày]      |
|                                                                           [Tìm kiếm] [Đặt lại]   |
+---------------------------------------------------------------------------------------------------+
| Mã phiếu        | Số tham chiếu | Nhà cung cấp | Kho nhập | Ngày nhập  | Tổng tiền  | TT   | HĐ   |
| GRN-202612-0001 | PO-202612-001 | Acme Supply  | Kho HCM  | 2026-12-22 | 12,500,000 | [DRF]|[V][E][X]|
| GRN-202612-0002 | PO-202612-002 | Global Tech  | Kho HN   | 2026-12-21 |  8,200,000 | [CFM]|[V]  |
+---------------------------------------------------------------------------------------------------+
|                                                                 < 1  2  3 >  (20 / trang)         |
+---------------------------------------------------------------------------------------------------+
```

## 2. Đặc tả Thành phần, Validation & i18n Keys

| Thành phần | Kiểu Control | Ràng buộc / Behavior | i18n Key |
| --- | --- | --- | --- |
| KPI Cards (5 thẻ) | AntD `<Statistic>` | Click thẻ trạng thái sẽ áp nhanh bộ lọc `status` | `grn.kpi.total`, `grn.kpi.draft`, `grn.kpi.confirmed`, `grn.kpi.cancelled`, `grn.kpi.monthValue` |
| Tìm kiếm từ khóa | `<Input>` | `maxLength = 100`, trim trước khi gửi | `grn.filters.keywordPlaceholder` |
| Trạng thái | `<Select>` | `DRAFT` / `CONFIRMED` / `CANCELLED` (allowClear) | `grn.filters.status` |
| Nhà cung cấp / Kho | `<Select showSearch>` | Dropdown chỉ hiển thị bản ghi `ACTIVE` | `grn.filters.supplier`, `grn.filters.warehouse` |
| Khoảng ngày nhập | `<DatePicker.RangePicker>` | Format `YYYY-MM-DD`, chặn `fromDate > toDate` | `grn.filters.receiptDateRange` |
| Tag Trạng thái | Shared `<StatusTag>` | Kèm nhãn chữ + màu: `DRAFT`=`default`, `CONFIRMED`=`success`, `CANCELLED`=`error` | `grn.status.DRAFT`, `grn.status.CONFIRMED`, `grn.status.CANCELLED` |
| Nút hành động dòng | Icon `<Button>` + `aria-label` | `[V]` Xem (`GRN_READ`) · `[E]` Sửa (`DRAFT` & `GRN_WRITE`) · `[X]` Xóa (`DRAFT` & `GRN_WRITE`) | `grn.actions.view`, `grn.actions.edit`, `grn.actions.delete` |

## 3. 4 Trạng thái UX & Accessibility (WCAG 2.2 AA)
- **Loading:** Hiển thị skeleton cho 5 KPI cards và bảng.
- **Empty:** Empty state rõ nghĩa qua `t('grn.list.empty')` kèm nút tạo mới (nếu có `GRN_WRITE`).
- **Error:** Hiển thị thông báo thân thiện kèm `traceId` và nút **Thử lại** (`Retry`).
- **Success:** Đồng bộ phân trang/bộ lọc lên URL query params; sau khi xác nhận xóa mềm trong `ConfirmModal`, invalidate cả query list & summary.
- **Accessibility:** Đủ 1 `<h1>`, bảng có `<th scope="col">`, mọi nút icon bắt buộc có `aria-label`, `StatusTag` không truyền đạt trạng thái chỉ bằng màu, thao tác được 100% bằng bàn phím.
