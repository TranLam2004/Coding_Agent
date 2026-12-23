# A5.3 — Quy tắc Requirement ID & Truy vết (Traceability)

> **Owner:** BA | **Version:** 1.0.0

## 1. Định dạng Requirement ID
* Chuẩn: `REQ-<MODULE>-<NNN>` (ví dụ: `REQ-PO-001`, `REQ-PO-002`, `REQ-CUS-001`).

## 2. Cách gắn thẻ bắt buộc trong Code & Test (để kiểm tra truy vết tự động trong CI)
* **Backend Java (Controller & Service):** Comment `// @req(REQ-PO-001)` ngay phía trên method (có thể nhiều thẻ: `// @req(REQ-PO-001, REQ-PO-002)`).
* **Frontend TypeScript/React (Page, Component, Hook):** Comment `// @req(REQ-PO-001)` ngay phía trên component hoặc hook chính.
* **DB Migration SQL:** Comment `-- @req(REQ-PO-001)` ở đầu file SQL.
* **Test (JUnit `@DisplayName` & Vitest `it(...)`):** Bắt buộc mở đầu bằng `[REQ-PO-001]`, ví dụ:
  - `@DisplayName("[REQ-PO-003] Should approve SUBMITTED purchase order and record audit log")`
  - `it('[REQ-PO-001] validates at least one line item before submit', ...)`

## 3. Tiêu chí đạt (100% Coverage)
* Mọi `REQ-XX-NNN` trong phạm vi task phải xuất hiện ở **ít nhất 1 file Code** và **ít nhất 1 Test case** (Unit/Integration hoặc FE Test). Thiếu bất kỳ ID nào sẽ không đạt tiêu chí bàn giao.
