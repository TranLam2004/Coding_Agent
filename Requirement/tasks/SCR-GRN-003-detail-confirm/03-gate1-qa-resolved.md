# Gate 1 — Điểm Cần Xác Nhận Đã Chốt (`SCR-GRN-003`)

* **Trạng thái Gate 1:** `RESOLVED` (BA & Tech Lead đã chốt ngày 2026-12-22 — sẵn sàng chạy `/plan`).

| Mã Q&A | Câu hỏi | Quyết định đã chốt (BA / Tech Lead) |
| --- | --- | --- |
| **Q-01** | Khi 2 phiếu nhập kho cùng xác nhận 1 sản phẩm tại cùng 1 kho đồng thời, chống lost-update bằng cách nào? | Sử dụng **`SELECT ... FOR UPDATE`** trên dòng `warehouse_stocks (warehouse_id, product_id)` (hoặc `INSERT ... ON CONFLICT DO NOTHING` trước rồi lock) bên trong cùng `@Transactional`. |
| **Q-02** | Phiếu đã `CONFIRMED` có được hủy hoặc hoàn tác trực tiếp tại màn hình này không? | **Không.** Trả `422` (`GEO-422-STATE`); nghiệp vụ điều chỉnh/xuất trả sau khi nhập kho sẽ là màn hình riêng ở sprint sau. |
| **Q-03** | Dòng hàng có `receivedQty = 0` và `rejectedQty > 0` có ghi `stock_movements` không? | **Không ghi `stock_movements`**, chỉ lưu trên `goods_receipt_items` phục vụ đối chiếu chất lượng. |
| **Q-04** | Gắn `@GeoAuditLog` ở đâu để tránh lỗi proxy self-invocation (`KI-01`)? | Đặt `@GeoAuditLog` trực tiếp trên phương thức `public` của `GoodsReceiptServiceImpl` được gọi từ Controller (không gọi qua `this.method()`). |
