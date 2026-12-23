# Gate 1 — Bản Mẫu Đáp Án Đã Chốt (`SCR-GRN-002`)

> **Mục đích POC:** File này cố tình được đặt tên `.sample.md` để khi bạn chạy `/qa SCR-GRN-002`, hệ thống sẽ **tạm dừng tại Gate 1 (`PAUSED_FOR_CONFIRMATION`)** để bạn test chức năng Stop-and-Ask.
> Sau khi xem xong câu hỏi Gate 1, hãy **đổi tên/copy file này thành `03-gate1-qa-resolved.md`** rồi chạy `/resume SCR-GRN-002`!

| Mã Q&A | Câu hỏi nghiệp vụ | Quyết định đã chốt (BA) |
| --- | --- | --- |
| **Q-01** | Có cho phép lưu phiếu `DRAFT` khi tất cả dòng hàng đều có `receivedQty = 0` không? | **Không.** Mỗi phiếu nháp phải có tổng `receivedQty > 0` (tránh tạo phiếu nhập rỗng); nếu bằng `0` trả `422` (`GEO-422-EMPTY-RECEIPT`). |
| **Q-02** | Trường `expiryDate` (nếu có nhập) có bắt buộc lớn hơn `receiptDate` không? | **Có.** Nếu `expiryDate != null` thì bắt buộc `expiryDate > receiptDate`, ngược lại trả `400 Bad Request` (`GEO-400`). |
| **Q-03** | Quy tắc reset số thứ tự `GRN-YYYYMM-NNNN` đầu tháng & concurrency? | Khóa dòng `grn_number_sequences` theo `year_month` UTC bằng `SELECT ... FOR UPDATE` (upsert) đảm bảo 0 trùng & 0 nhảy số khi rollback. |
| **Q-04** | Có cho phép sửa `supplierId` / `warehouseId` khi phiếu đang ở `DRAFT` không? | **Có.** Vì chưa ảnh hưởng tồn kho khi đang ở `DRAFT`; kiểm tra lại trạng thái `ACTIVE` khi lưu. |
