# C.1 — Quy chuẩn Gói Bàn giao (Output Format)

> **Owner:** Tech Lead | **Version:** 1.0.0

Mọi Merge Request (MR) hoàn thiện cho một task phải đi kèm đủ **4 thành phần** sau:

1. **Diff hoặc Patch trên feature branch:**
   - Nhánh làm việc sạch `feature/<TASK-ID>-<slug>` (hoặc file `.patch`), chia commit/MR theo từng phần nhỏ khoảng **`~300` dòng** (tối đa `350` dòng) để đảm bảo chất lượng code review.
2. **Danh sách file thay đổi (`Changed File List`):**
   - Liệt kê rõ `[NEW]`, `[MODIFY]`, `[DELETE]` kèm số dòng `+ / -`, khớp 100% với `allowed_files` trong Implementation Plan đã duyệt.
3. **Bảng Mapping `Requirement ID → Code → Test`:**
   - Tổng hợp từ các thẻ `@req(REQ-XX-NNN)` trong mã nguồn và `[REQ-XX-NNN]` trong bộ test, chứng minh đạt `100%` độ phủ yêu cầu.
4. **Danh sách điểm "Cần xác nhận" (`Open Questions`):**
   - Nếu không còn điểm tồn đọng, ghi rõ `Không có điểm Cần xác nhận`. Nếu phát sinh điểm mơ hồ nghiệp vụ hoặc rủi ro kỹ thuật cần quyết định, liệt kê rõ mã câu hỏi, ngữ cảnh và đề xuất phương án để BA / Tech Lead chốt.
