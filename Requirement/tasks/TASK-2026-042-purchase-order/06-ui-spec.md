# UI Specification — `TASK-2026-042` (`REQ-PO-006`)

* **Owner:** BA / Designer
* **FE Feature Folder:** `frontend/src/features/purchase-order/`

## 1. Màn hình 1: Danh sách Đơn mua hàng (`PurchaseOrderListPage`)
```text
+----------------------------------------------------------------------------------+
| [Tiêu đề: Quản lý Đơn mua hàng]                         [+ Tạo đơn mua hàng]     |
+----------------------------------------------------------------------------------+
| [Tìm kiếm mã PO / NCC...] [Trạng thái v] [Kho nhập v]   [Tìm kiếm] [Đặt lại]     |
+----------------------------------------------------------------------------------+
| Mã PO          | Nhà cung cấp | Kho nhập | Ngày giao  | Tổng tiền   | Trạng thái |
| PO-202612-0001 | Acme Supply  | Kho HCM  | 2026-12-28 | 12,500,000  | [DRAFT]    |
| PO-202612-0002 | Global Tech  | Kho HN   | 2026-12-30 |  8,200,000  | [APPROVED] |
+----------------------------------------------------------------------------------+
|                                                      < 1  2  3 > (20 / trang)    |
+----------------------------------------------------------------------------------+
```
* **Màu Tag trạng thái (AntD `<Tag>`):** `DRAFT` = `default`, `SUBMITTED` = `processing`, `APPROVED` = `success`, `CANCELLED` = `error`.

## 2. Màn hình 2: Tạo mới & Chi tiết Đơn mua hàng (`PurchaseOrderForm` / `PurchaseOrderDetailPage`)

| Item / Field | Kiểu Control | Bắt buộc | Validation (Zod) | i18n Key |
| --- | --- | :---: | --- | --- |
| Nhà cung cấp (`supplierId`) | Select (search) | Có | UUID hợp lệ | `po.fields.supplier` |
| Kho nhập (`warehouseId`) | Select | Có | UUID hợp lệ | `po.fields.warehouse` |
| Ngày giao dự kiến | DatePicker (`YYYY-MM-DD`) | Có | `>= today (UTC)` khi tạo/sửa | `po.fields.expectedDeliveryDate` |
| Ghi chú (`note`) | TextArea | Không | Tối đa 500 ký tự | `po.fields.note` |
| Danh sách dòng hàng (`items`) | Editable Table (`useFieldArray`) | Có | Tối thiểu 1 dòng, tối đa 100, không trùng `productId`, `quantity > 0`, `unitPrice >= 0` | `po.fields.items` |
| Tổng tiền (`totalAmount`) | Read-only Summary | Auto | Tính real-time `sum(round2(qty * price))` | `po.fields.totalAmount` |

## 3. Hiển thị nút hành động theo Trạng thái & Phân quyền
* **Trình duyệt (`Submit`):** Hiện khi `status === 'DRAFT'` và user có `PO_WRITE`.
* **Phê duyệt (`Approve`):** Hiện khi `status === 'SUBMITTED'` và user có `PO_APPROVE` và `currentUserId !== po.createdBy`.
* **Hủy đơn (`Cancel`):** Hiện khi `status IN ('DRAFT', 'SUBMITTED')` và user có `PO_WRITE` → mở Modal nhập bắt buộc `cancelReason` (1–300 ký tự).
