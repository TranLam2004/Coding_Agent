# Gate 1 — Q&A đã được BA chốt (`TASK-2026-042`)

> **Trạng thái:** ĐÃ CHỐT (BA: Pham Thi BA · Ngày: 2026-12-19) — Ưu tiên cao nhất khi hiện thực.

### [Q-01] Quy tắc đánh số `poNumber` (`PO-YYYYMM-NNNN`) khi sang tháng mới
* **Câu hỏi:** Số thứ tự `NNNN` có reset về `0001` mỗi đầu tháng không, và xử lý concurrency khi 2 request tạo đơn cùng lúc thế nào?
* **BA & Tech Lead chốt:** Reset về `0001` mỗi tháng theo UTC. Dùng PostgreSQL sequence hoặc bảng counter `po_number_sequences(year_month PRIMARY KEY, last_seq INT)` khóa hàng (`SELECT ... FOR UPDATE`) trong cùng transaction để đảm bảo không bao giờ trùng và không nhảy lỗ bất thường.

### [Q-02] Quy tắc làm tròn tiền tệ (`totalAmount`)
* **Câu hỏi:** Làm tròn ở từng dòng hàng rồi cộng, hay cộng xong mới làm tròn?
* **BA chốt:** Làm tròn **từng dòng hàng** `lineTotal = (quantity * unitPrice).setScale(2, RoundingMode.HALF_UP)`, sau đó `totalAmount = sum(lineTotal)`.

### [Q-03] `expectedDeliveryDate` có được phép là ngày trong quá khứ không?
* **Câu hỏi:** Khi tạo mới đơn hàng, `expectedDeliveryDate` có bắt buộc `>= ngày hiện tại (UTC)` không?
* **BA chốt:** **Bắt buộc `>= LocalDate.now(ZoneOffset.UTC)`** khi tạo mới hoặc cập nhật đơn ở trạng thái `DRAFT`. Không kiểm tra lại điều kiện này khi `APPROVE` hoặc `CANCEL`.

### [Q-04] Cho phép sửa đơn ở trạng thái nào?
* **Câu hỏi:** Đơn ở trạng thái `SUBMITTED` có được sửa dòng hàng không?
* **BA chốt:** **KHÔNG.** Chỉ cho phép cập nhật (`PUT`) khi `status == DRAFT`. Nếu đã `SUBMITTED` mà muốn sửa thì phải `CANCEL` và tạo đơn mới.
