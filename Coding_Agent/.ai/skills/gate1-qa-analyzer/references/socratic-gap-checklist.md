# Socratic Gap Checklist & Gate 1 Output Template (`LamT1*`)

> **On-demand reference for `gate1-qa-analyzer`.** Nạp khi phân tích đặc tả `Medium`/`High` hoặc khi phát hiện mâu thuẫn giữa `01-design-spec.md`, `02-acceptance-criteria.md`, `05-api-spec-openapi.yaml`, `06-ui-spec.md`.

## 1. Quy trình Phản biện Socratic (5 bước trước khi chốt Gate 1)
1. **Liệt kê mọi giả định ẩn (Implicit Assumptions):** Đánh dấu từng câu dùng từ mơ hồ (*"tùy trường hợp"*, *"xử lý hợp lý"*, *"theo chuẩn chung"*, *"tự động cập nhật"*).
2. **Chất vấn từng yêu cầu theo 7 trục rủi ro bên dưới** — mỗi câu hỏi phải chỉ ra được *hai kịch bản khác nhau* nếu trả lời A vs B.
3. **Chéo kiểm 4 nguồn sự thật:** Design MD ↔ Acceptance Criteria ↔ OpenAPI YAML ↔ UI Spec / Wireframe (bắt mọi lệch tên trường, kiểu dữ liệu, bắt buộc/tùy chọn, mã lỗi).
4. **Rà soát nhanh Abuse Cases (STRIDE rút gọn):** Người dùng nào có thể lạm dụng endpoint này? (VD: tự duyệt đơn của chính mình, sửa đơn người khác bằng cách đổi `id`, gửi `quantity` âm, replay request trùng).
5. **Dừng đúng lúc:** Nếu câu hỏi cần BA/Tech Lead/DBA quyết định → **tuyệt đối không tự đặt default**; ghi vào `gate1-qa.md` và chuyển `state.json = PAUSED_FOR_CONFIRMATION`.

## 2. 7 Trục Kiểm Tra Điểm Mờ Bắt Buộc

| # | Trục kiểm tra | Câu hỏi Socratic cốt lõi |
| :---: | --- | --- |
| 1 | **Validation & Biên** | Giá trị `0`, âm, rỗng, chỉ có khoảng trắng, `maxLength`, số dòng hàng `min=1`/`max=100`, chuỗi Unicode/emoji, ký tự đặc biệt xử lý ra sao? |
| 2 | **HTTP & `ErrorCode`** | Mỗi rule fail trả HTTP code nào (`400`/`401`/`403`/`404`/`409`/`422`) và mã `ErrorCode` cụ thể? Trả lỗi đầu tiên hay gom toàn bộ field errors? |
| 3 | **RBAC & Vòng đời Trạng thái** | Vai trò nào được phép thực hiện từng action? Có cấm creator tự duyệt (`403`) không? Ma trận chuyển trạng thái hợp lệ (VD: `DRAFT → SUBMITTED → APPROVED`, có cho sửa khi `SUBMITTED` hay không)? |
| 4 | **Tiền tệ & Thời gian (UTC)** | Tiền tệ dùng `BigDecimal` làm tròn `HALF_UP` theo từng dòng hay sau khi cộng tổng? Số chữ số thập phân (2 cho VND/USD)? Ngày giao dự kiến so sánh theo UTC hay múi giờ doanh nghiệp? |
| 5 | **Đồng thời & Idempotency** | Có dùng Optimistic Locking `@Version` (`409`) cho mọi action cập nhật/duyệt/hủy? Sinh mã chứng từ (`ORD-YYYYMM-NNNN`) khi 2 request đồng thời có đảm bảo không trùng/nhảy số? Có reset theo tháng không? |
| 6 | **Soft-Delete & Toàn vẹn FK** | Bản ghi đã xóa mềm (`deleted_at IS NOT NULL`) có bị loại khỏi tìm kiếm, unique check và dropdown tham chiếu? Nếu nhà cung cấp/sản phẩm vừa bị vô hiệu hóa (`INACTIVE`) thì đơn cũ xử lý sao? |
| 7 | **Khớp UI ↔ API ↔ DB** | Mỗi cột/field trên Wireframe & `06-ui-spec.md` có tương ứng trên OpenAPI & `07-db-changes.md`? Trạng thái empty/loading/error, nút bấm theo quyền và key i18n `vi`/`en` đã rõ chưa? |

## 3. Rà soát Nhanh Abuse Cases (STRIDE Enterprise)
- **Spoofing / Auth:** Endpoint có gắn `security: [{ bearerAuth: ["SCOPE"] }]` chưa? Có lọt endpoint anonymous ngoài ý muốn không?
- **Tampering / Mass Assignment:** Request có vô tình nhận trường hệ thống (`status`, `approvedBy`, `totalAmount`, `createdBy`) từ client không?
- **Repudiation / Audit:** Thao tác nhạy cảm (duyệt, hủy, đổi giá) có yêu cầu `@AuditLog` và `cancelReason` bắt buộc không?
- **Information Disclosure:** API list/detail có lộ dữ liệu tenant khác hoặc thông tin nội bộ (stacktrace, SQL) không?
- **DoS / Unbounded:** List API có ép `size <= 100` và phân trang mặc định không? Có chặn import/array vượt ngưỡng?
- **Elevation of Privilege / IDOR:** Đổi `{id}` trên URL sang đơn của bộ phận/tenant khác có bị chặn đúng ở tầng Service không?

## 4. Mẫu Chuẩn `gate1-qa.md` (Khớp `governance/04-stop-and-ask-rules.md`)

```markdown
# Gate 1 — Danh Sách Điểm Cần Xác Nhận (`<TASK-ID>`)

- **Risk Level:** `High | Medium | Low`
- **Nguồn đối chiếu:** `01-design-spec.md`, `02-acceptance-criteria.md`, `05-api-spec-openapi.yaml`, `06-ui-spec.md`
- **Tổng số câu hỏi chặn:** `<N>`

### [Q-01] <Tóm tắt ngắn vấn đề>
- **Trục rủi ro:** Validation & Biên | Tiền tệ & UTC | RBAC & State | Concurrency | Soft-Delete | UI/API/DB
- **Nguồn phát hiện:** `01-design-spec.md#REQ-ORD-001` vs `05-api-spec-openapi.yaml`
- **Điểm chưa rõ:** <Mô tả cụ thể sự thiếu sót hoặc mâu thuẫn>
- **Tác động nếu đoán sai:** <Rủi ro nghiệp vụ / kỹ thuật>
- **Phương án đề xuất:**
  - Phương án A: <Mô tả ngắn>
  - Phương án B: <Mô tả ngắn>
- **Người cần chốt:** BA / Tech Lead / DBA
- **Trạng thái:** `OPEN` (Chờ chốt vào `03-gate1-qa-resolved.md`)
```

## 5. Checklist Trước Khi Báo `DONE` (PASS Gate 1)
- [ ] Mọi `REQ-XX-NNN` đã được đối chiếu xuyên suốt 4 tài liệu.
- [ ] Không còn câu hỏi `OPEN` nào thuộc nhóm chặn (validation, error code, quyền, tiền tệ, UTC, state transition).
- [ ] Mọi thay đổi brownfield đã phân loại theo Delta-Spec (`references/delta-spec-format.md`).
- [ ] Không tự đoán bất kỳ default value nghiệp vụ nào chưa được BA chốt.
