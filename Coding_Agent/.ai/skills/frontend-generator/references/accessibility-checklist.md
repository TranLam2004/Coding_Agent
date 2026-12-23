# Accessibility Checklist (WCAG 2.2 AA for React 18 + AntD 5 ERP)

> **On-demand reference for `frontend-generator` (and `two-stage-reviewer`).** Nạp khi xây dựng hoặc review trang danh sách, form nhập liệu, modal xác nhận, bảng dữ liệu, và điều hướng.

## 1. Điều Hướng Bàn Phím (Keyboard Navigation)
- [ ] Mọi phần tử tương tác (nút, link, dropdown, tab, checkbox, dòng chọn) đều focus được bằng phím `Tab` theo thứ tự trực quan.
- [ ] Hỗ trợ `Enter` / `Space` kích hoạt và `Escape` đóng Modal / Drawer / Popover.
- [ ] **Focus ring luôn hiển thị rõ** — cấm viết `outline: none` mà không có style thay thế đạt tương phản ≥ `3:1`.
- [ ] Modal (`ConfirmModal`, form modal) **giữ focus bên trong (focus trap)** khi mở và trả focus về nút kích hoạt khi đóng.
- [ ] Không dùng `tabIndex > 0` (chỉ dùng `0` hoặc `-1`).

## 2. Screen Reader & Semantic HTML
- [ ] **Nút hành động dùng `<button>` (AntD `<Button>`), điều hướng dùng `<a href>` / `<Link>`.** Tuyệt đối cấm `<div onClick>` / `<span onClick>`.
- [ ] Mọi nút chỉ có icon (Edit, Delete, View, Search) bắt buộc có `aria-label={t('actions.edit')}`.
- [ ] Mỗi trang có đúng 1 `<h1>` và không nhảy bậc heading (`h1 → h3`).
- [ ] Bảng dữ liệu (`DataTable`) có header `<th>` với `scope="col"` (kiểm tra các cột custom render).
- [ ] Ảnh minh họa có `alt` mô tả; ảnh/icon trang trí dùng `alt=""` hoặc `aria-hidden="true"`.
- [ ] Cập nhật trạng thái động (lưu thành công, lỗi submit, số dòng lọc) dùng `role="status" aria-live="polite"` hoặc `role="alert"`.

## 3. Biểu Mẫu & Thông Báo Lỗi (Forms)
- [ ] Mọi input đều có `<label>` hiển thị rõ ràng gắn qua `htmlFor`/`id` (hoặc AntD `Form.Item label`).
- [ ] Trường bắt buộc phải có ký hiệu/thuộc tính `aria-required="true"` — **không** chỉ tô đỏ viền.
- [ ] Lỗi validation gắn trực tiếp vào trường (`aria-invalid="true"` + `aria-describedby`) và có text giải thích cụ thể qua `t(...)`.
- [ ] Khi submit fail, tóm tắt lỗi rõ ràng và chuyển focus về trường lỗi đầu tiên.

## 4. Tương Phản Màu & Trạng Thái Thị Giác
- [ ] Chữ thường đạt độ tương phản ≥ **`4.5:1`**; chữ lớn (≥ 24px hoặc 18.67px bold) và biên component UI đạt ≥ **`3:1`**.
- [ ] **Không truyền đạt trạng thái chỉ bằng màu sắc:** `StatusTag` phải luôn hiển thị **nhãn chữ rõ nghĩa** (và icon nếu cần) cho `DRAFT` / `SUBMITTED` / `APPROVED` / `CANCELLED`.
- [ ] Kích thước vùng chạm (touch target) tối thiểu **`24 × 24` CSS px** (mục tiêu nâng cao `44 × 44` px cho thao tác chính).
- [ ] Phóng to trình duyệt lên `200%` không làm vỡ layout hay cắt mất nút hành động quan trọng.

## 5. Mẫu Kiểm Tra Nhanh Khi Viết Component Test (RTL)
Ưu tiên query theo vai trò & nhãn người dùng thực thấy (tự phát hiện thiếu label/role!):
```tsx
expect(screen.getByRole('button', { name: /add item/i })).toBeEnabled();
expect(screen.getByLabelText(/supplier/i)).toBeInvalid();
expect(screen.getByRole('alert')).toHaveTextContent(/required/i);
```
**Tránh** lạm dụng `getByTestId(...)` khi element tương tác hoàn toàn truy cập được bằng `getByRole` / `getByLabelText`.

## 6. Bảng Anti-Pattern Accessibility Hay Gặp
| Anti-Pattern | Vấn đề | Cách sửa chuẩn |
| --- | --- | --- |
| `<div onClick={fn}>` | Không focus được bằng `Tab`, hỏng screen reader | Dùng `<button>` hoặc AntD `<Button>` |
| Nút icon `<Button icon={<DeleteOutlined />} />` thiếu label | Screen reader đọc rỗng | Thêm `aria-label={t('actions.delete')}` |
| Trạng thái chỉ tô chấm xanh/đỏ | Người mù màu không phân biệt được | Luôn kèm text nhãn (`StatusTag`) |
| `outline: none` không có focus style | Mất dấu vị trí focus bàn phím | Dùng `:focus-visible` tương phản ≥ `3:1` |
