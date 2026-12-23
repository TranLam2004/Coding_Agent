# Semantic 3-Way Merge Conflict Resolution Playbook (`LamT1*`)

> **On-demand reference for `conflict-resolver`.** Nạp khi working tree có conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) sau khi Dev (hoặc quy trình người vận hành) khởi tạo merge giữa các nhánh song song.

## 1. Chính Sách Human-Owned Git & Hard-Stop Lock Guard
- **AI tuyệt đối KHÔNG** chạy `git commit`, `git merge --continue`, `git merge --abort`, hay `git push`. Chỉ chỉnh sửa nội dung file có conflict markers khi nằm ngoài vùng khóa; Dev kiểm chứng và hoàn tất merge/commit.
- **Kiểm tra `human-edits.lock.json` TRƯỚC TIÊN:** Nếu bất kỳ file conflict nào chạm symbol đã được Tech Lead/Dev sửa tay → **dừng ngay**, không chỉnh sửa file đó, đặt `state.json = ESCALATED`, báo trạng thái `BLOCKED` kèm tên symbol bị chạm.

## 2. Quy Trình Hợp Nhất Ngữ Nghĩa 5 Bước
1. **Đọc intent của cả hai nhánh** từ `04-gate2-implementation-plan.json` (chunk nào thêm/sửa gì, phục vụ `REQ-XX-NNN` nào).
2. **Phân loại từng hunk conflict:**
   - *Import / Registry / i18n JSON conflict:* Hợp nhất giữ đủ cả 2 tập keys/imports (sắp xếp alpha, khử trùng lặp, kiểm tra cú pháp JSON/dấu phẩy).
   - *Sequential method addition:* Giữ đủ cả 2 method mới, không làm rơi Javadoc hay `// @req(...)`.
   - *Overlapping logic inside same method:* Tích hợp đầy đủ điều kiện kiểm tra/invariant của cả 2 nhánh; nếu 2 nhánh mâu thuẫn nghiệp vụ trực tiếp → **dừng và hỏi Dev/BA**, không tự chọn 1 bên.
   - *Generated contract files (`api-types.ts`, `api-client.ts`):* **Không sửa tay** — chạy lại `LamT1ContractEngine.generate_typescript()` từ bản `05-api-spec-openapi.yaml` đã chốt.
3. **Xác nhận 0 conflict markers còn sót:** Quét không còn `<<<<<<<`, `=======`, `>>>>>>>` trong file.
4. **Kiểm chứng tươi bắt buộc:** Chạy `verify_runner.py --mode inner` (`LamT1StaticScanner` + `LamT1FloorGuard` + compile + unit test) và `permission_guard.py --mode post`.
5. **Bàn giao cho Dev:** Báo rõ danh sách hunk đã hợp nhất + intent giữ lại từ mỗi nhánh + exit code = 0.

## 3. Ví Dụ Xử Lý Các Loại Conflict Điển Hình

### A. Conflict Import Java / TypeScript
```java
<<<<<<< HEAD
import com.example.app.order.dto.request.CreateOrderRequest;
=======
import com.example.app.order.dto.response.OrderResponse;
>>>>>>> ai/TASK-001/be
```
→ **Cách hợp nhất đúng:** Giữ cả hai import, sắp xếp theo chuẩn Checkstyle, không dùng wildcard `.*`.

### B. Conflict i18n JSON (`vi.json` / `en.json`)
```json
<<<<<<< HEAD
  "actions": { "create": "Tạo đơn hàng" }
=======
  "actions": { "addItem": "Thêm dòng hàng" }
>>>>>>> ai/TASK-001/fe
```
→ **Cách hợp nhất đúng:** Hợp nhất thành `{ "create": "Tạo đơn hàng", "addItem": "Thêm dòng hàng" }` và kiểm tra đồng bộ key giữa `vi.json` & `en.json`.

### C. Conflict Trong Cùng 1 Method Nghiệp Vụ
Nếu nhánh A thêm check `@Version` (`409`) và nhánh B thêm check `supplier.status == ACTIVE` (`400`/`422`) → giữ **đủ cả hai điều kiện kiểm tra** theo đúng thứ tự validate (`input → tồn tại/trạng thái → concurrency → lưu`). Nếu 2 nhánh gán 2 công thức tính tiền khác nhau → **dừng ngay**, báo `NEEDS_CONTEXT` cho BA/Tech Lead.

## 4. Red Flags (Cấm Tuyệt Đối)
| Hành động cấm | Lý do |
| --- | --- |
| *"Chọn đại `ours` hoặc `theirs` cho hết conflict"* | Âm thầm xóa mất code & `REQ-ID` của nhánh kia. |
| *"Sửa tạm conflict trong symbol thuộc `human-edits.lock.json`"* | Vi phạm cứng Ma trận quyền `C.3`. |
| *"Xóa bớt test bị conflict cho dễ compile"* | Bị `LamT1FloorGuard` (`LAMT1-FG-005`) chặn cứng. |
| *"Bỏ qua verify vì chỉ sửa 2 dòng import"* | Lỗi duplicate import hoặc missing comma JSON vẫn làm vỡ build. |
