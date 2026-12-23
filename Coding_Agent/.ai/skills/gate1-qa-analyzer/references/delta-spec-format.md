# Delta-Spec Format & Deterministic Validation (`LamT1SpecEngine`)

> **On-demand reference for `gate1-qa-analyzer`.** Nạp khi đặc tả chỉnh sửa chức năng brownfield đang vận hành để tách rõ phần mới, phần đổi, phần gỡ và chống âm thầm làm rớt scenario cũ.

## 1. Tại sao bắt buộc dùng Delta-Spec?
Trong hệ thống ERP brownfield, AI thường mắc 3 lỗi nghiêm trọng khi đọc spec tự do:
1. Sửa 1 điều kiện mới trong `MODIFIED` nhưng **làm rơi mất acceptance scenario cũ** vẫn còn hiệu lực.
2. Gõ lệch tiêu đề yêu cầu (typo khoảng trắng / chữ hoa-thường) khiến spec mới tạo bản trùng thay vì cập nhật bản cũ.
3. Gặp yêu cầu đã `REMOVED` nhưng thấy "code chưa có" nên hiểu nhầm và **tự viết lại tính năng cũ**.

## 2. Cấu trúc 4 Section Chuẩn (`LamT1SpecEngine`)

```markdown
## RENAMED Requirements
- FROM: Legacy Draft Cancel
- TO: Order Cancellation Flow

## REMOVED Requirements
### Requirement: Legacy CSV Export
- **Lý do gỡ:** Thay bằng API xuất Excel bất đồng bộ từ Q1/2026.
- **Dấu hiệu cần kiểm tra ngược:** `/api/v1/orders/export-csv`, `exportLegacyCsv`

## MODIFIED Requirements
### Requirement: Purchase Order Approval
#### Scenario: Manager approves submitted order
- Khi user có quyền `ORDER_APPROVE` gọi approve trên đơn `SUBMITTED`, trạng thái chuyển `APPROVED` và ghi audit log.
#### Scenario: Creator cannot self-approve
- Khi `approvedBy == createdBy`, trả HTTP `403` (`ERR_FORBIDDEN`).

## ADDED Requirements
### Requirement: Optimistic Locking
#### Scenario: Stale version rejected
- Khi `request.version != entity.version`, trả HTTP `409` (`ERR_OPTIMISTIC_LOCK`).
```

## 3. Quy tắc Xác Thực & Thứ Tự Hợp Nhất Deterministic
`LamT1SpecEngine.apply_delta_spec()` luôn thực thi theo đúng thứ tự:
1. **`RENAMED`** → kiểm tra `FROM` có tồn tại trong baseline, `TO` chưa tồn tại.
2. **`REMOVED`** → kiểm tra requirement tồn tại trong baseline; ghi lại token/route để Stage 1 Review chạy **Inverted Verification** (`verify_removed_requirements()`).
3. **`MODIFIED`** → bắt buộc giữ lại **toàn bộ `#### Scenario:` cũ** (đã chuẩn hóa khoảng trắng & lowercase); thiếu bất kỳ scenario nào sẽ báo lỗi **`SCENARIO_LOSS_DETECTED`**.
4. **`ADDED`** → kiểm tra không trùng (kể cả near-miss folded) với baseline và các mục khác trong cùng delta (`DELTA_COLLISION` / `ADDED_ALREADY_EXISTS`).

## 4. Lệnh Kiểm Chứng Tự Động
```powershell
python -m lamt1_agent_coding.cli qa --task <TASK-ID> --base-spec <path-to-baseline-spec.md>
```
Nếu `delta_validation.passed == false`, orchestrator tự động đặt `state.json = PAUSED_FOR_CONFIRMATION` và liệt kê từng lỗi để BA chỉnh sửa trước khi sang Gate 2.

## 5. Ví Dụ Lỗi Hay Gặp & Cách Khắc Phục
| Lỗi `LamT1SpecEngine` | Nguyên nhân | Cách sửa đúng |
| --- | --- | --- |
| `SCENARIO_LOSS_DETECTED` | `MODIFIED` ghi lại mỗi scenario mới, bỏ quên scenario cũ | Chép nguyên mọi scenario cũ còn hiệu lực vào khối `MODIFIED` (hoặc gỡ tường minh kèm xác nhận BA). |
| `MODIFIED_NOT_FOUND` | Viết sai chính tả tên requirement hoặc thiếu `RENAMED` | Kiểm tra lại tiêu đề gốc trong baseline spec hoặc thêm mục `RENAMED`. |
| `ADDED_ALREADY_EXISTS` | Yêu cầu đã tồn tại trong baseline | Chuyển mục đó từ `ADDED` sang `MODIFIED`. |
| `DELTA_COLLISION` | Cùng 1 requirement xuất hiện ở 2 section | Giữ đúng 1 thao tác duy nhất cho mỗi requirement. |
