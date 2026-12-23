# A5.1 — Design-Reading Guideline

> **Owner:** BA + Tech Lead | **Version:** 1.0.0

## 1. Cấu trúc chuẩn một file Design Markdown (`tasks/<TASK>/01-design-spec.md`)
Mọi file Design đều có 6 phần cố định:
1. **Tổng quan & Phạm vi:** Mục tiêu nghiệp vụ, actor, ngoài phạm vi (Out-of-Scope).
2. **Yêu cầu chức năng (`REQ-XX-NNN`):** Danh sách yêu cầu được đánh mã định danh duy nhất.
3. **Vòng đời trạng thái (State Machine):** Các trạng thái hợp lệ và điều kiện chuyển trạng thái (map trực tiếp sang `ServiceImpl` & `GeoErrorCode.INVALID_STATE_TRANSITION`).
4. **Quy tắc nghiệp vụ & Validation:** Giới hạn giá trị, công thức tính toán, phân quyền (map sang DTO `@Valid`, Zod schema, `@PreAuthorize`).
5. **Ánh xạ dữ liệu (Data Mapping):** Liên kết với Spec API (`05-api-spec-openapi.yaml`), Spec UI (`06-ui-spec.md`) và DB Changes (`07-db-changes.md`).
6. **Điểm mở / Chưa rõ (nếu có):** Bất kỳ chi tiết nào còn trống hoặc mâu thuẫn giữa các mục phải được ghi vào danh sách **"Cần xác nhận"** gửi BA chốt trước khi triển khai.

## 2. Quy tắc ưu tiên khi có mâu thuẫn
1. `03-gate1-qa-resolved.md` (Q&A đã BA chốt) có độ ưu tiên **cao nhất**.
2. `05-api-spec-openapi.yaml` là contract chính xác cho cấu trúc JSON BE ↔ FE.
3. Nếu vẫn còn mâu thuẫn chưa được chốt trong Gate 1 → **DỪNG NGAY**, không tự chọn 1 phương án.
