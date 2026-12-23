# C.4 — Quy tắc Khi Thiếu Thông Tin (Stop-and-Ask)

> **Owner:** Tech Lead / BA | **Version:** 1.0.0

1. **Nguyên tắc tuyệt đối:** *Không tự đoán, không tự bịa default value nghiệp vụ, không âm thầm bỏ qua acceptance criteria.*
2. **Khi nào PHẢI DỪNG NGAY:**
   - Thiếu input bắt buộc (chưa có Q&A Gate 1, chưa có Plan Gate 2, hoặc task Medium/High chưa có B1 Test Scenario).
   - Phát hiện mâu thuẫn giữa Design Markdown, Spec API (`OpenAPI`), Spec UI hoặc DB Schema.
   - Gặp yêu cầu cần thay đổi `geo-common` hoặc thêm thư viện ngoài whitelist.
   - Merge conflict chạm vào vùng người đã sửa tay (`human-edits.lock.json`).
   - Vòng lặp tự sửa lỗi build/test thất bại quá **3 lần liên tiếp**.
3. **Định dạng ghi điểm "Cần xác nhận":**
   ```markdown
   ### [Q-01] <Tóm tắt ngắn vấn đề>
   - **Nguồn phát hiện:** `01-design-spec.md#REQ-PO-004` vs `05-api-spec-openapi.yaml`
   - **Điểm chưa rõ:** <Mô tả cụ thể>
   - **Đề xuất phương án (nếu có):** Phương án A / Phương án B
   - **Người cần chốt:** BA / Tech Lead / DBA
   ```
