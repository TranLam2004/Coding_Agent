# Feedback Vòng Trước — MR #418 (`TASK-2026-042`, Round 1)

* **Nguồn:** GitLab MR #418 Review Comments (Tech Lead & FE Lead)

## Comment 1 (BE — Tech Lead)
* **File:** `backend/geo-erp-app/src/main/java/com/geo/erp/purchase/service/impl/PurchaseOrderServiceImpl.java` (dòng `48–55`)
* **Nội dung:** Khi validate `supplierId`, hiện tại mới chỉ kiểm tra `existsById`, chưa kiểm tra `customerType IN ('SUPPLIER', 'BOTH')` và `status == ACTIVE` như yêu cầu `REQ-PO-001`. Vui lòng bổ sung kiểm tra này và viết thêm unit test `TC-PO-02`.
* **Lưu ý:** Giữ nguyên đoạn `approve()` ở dòng `82–104` mà tôi đã chỉnh sửa tối ưu lock trên branch.

## Comment 2 (FE — FE Lead)
* **File:** `frontend/src/features/purchase-order/components/PurchaseOrderForm.tsx` (dòng `112`)
* **Nội dung:** Nút "Thêm dòng hàng" đang hardcode text tiếng Việt thay vì dùng `t('actions.addItem')`. Chuyển sang key i18n và bổ sung vào cả `vi.json` và `en.json`.
