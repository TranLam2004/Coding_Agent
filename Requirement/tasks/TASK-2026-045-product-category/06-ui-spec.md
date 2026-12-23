# UI Specification — `TASK-2026-045` (`REQ-PRD-011`)

* **Màn hình:** `frontend/src/features/inventory/pages/ProductListPage.tsx`
* **Thay đổi:**
  1. Thêm `<Select allowClear placeholder={t('filters.category')}>` ngay cạnh ô tìm kiếm keyword với 4 lựa chọn `GENERAL`, `RAW_MATERIAL`, `FINISHED_GOOD`, `PACKAGING`.
  2. Thêm cột `Danh mục` (`t('fields.category')`) trong `DataTable` dùng `StatusTag`.
  3. Bổ sung key i18n `inventory.fields.category`, `inventory.filters.category`, `inventory.category.*` vào `vi.json` và `en.json`.
