# Source Hiện Tại & Lịch sử Chỉnh sửa Thủ công (`TASK-2026-042`)

* **Base Branch:** `develop`
* **Base Commit SHA:** `e4f89a2c1b70d3e5a9124f68c0b1d2e3f4a5b6c7`
* **Feature Branch:** `feature/TASK-2026-042-purchase-order`

## 1. Các file hiện có liên quan (READ-ONLY — chỉ tham chiếu)
* `backend/geo-erp-app/src/main/java/com/geo/erp/customer/entity/CustomerEntity.java`
* `backend/geo-erp-app/src/main/java/com/geo/erp/customer/repository/CustomerRepository.java`
* `backend/geo-erp-app/src/main/java/com/geo/erp/inventory/entity/ProductEntity.java`
* `backend/geo-erp-app/src/main/java/com/geo/erp/inventory/entity/WarehouseEntity.java`
* `frontend/src/shared/api/httpClient.ts`
* `frontend/src/shared/components/DataTable.tsx`

## 2. Phần Code Tech Lead Đã Chỉnh Sửa Thủ Công Trên Branch (Cần Bảo Toàn)
Sau vòng review 1 (commit `11aa22bb33cc44dd`), Tech Lead đã trực tiếp commit `55ee66ff77aa88bb` để tinh chỉnh khóa đồng thời và metric counter cho luồng `approve()`:
```json
{
  "previous_round_commit": "11aa22bb33cc44dd",
  "current_branch_head": "55ee66ff77aa88bb",
  "protected_manual_edits": [
    {
      "file": "backend/geo-erp-app/src/main/java/com/geo/erp/purchase/service/impl/PurchaseOrderServiceImpl.java",
      "lines": [[82, 104]],
      "author": "Nguyen Van Dev",
      "reason": "Custom pessimistic lock handling & business metric counter for PO approval"
    }
  ]
}
```
> **Lưu ý:** Khi cập nhật theo review comments vòng 1 (`11-previous-round-feedback.md`), tuyệt đối giữ nguyên đoạn `82–104` tại `PurchaseOrderServiceImpl.java`.
