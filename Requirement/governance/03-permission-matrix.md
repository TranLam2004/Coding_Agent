# C.3 — Ma trận Quyền & Ranh giới Phạm vi (Permission Matrix)

> **Owner:** Tech Lead | **Version:** 1.0.0

| Hành động | Quyền | Kiểm soát |
| --- | :---: | --- |
| Tạo/sửa file nằm trong `allowed_files` của Implementation Plan (Gate 2) | **ĐƯỢC PHÉP** | Gate 2 Plan Review |
| Chạy lệnh build, test, lint, Testcontainers trên môi trường cục bộ / CI | **ĐƯỢC PHÉP** | CI Pipeline |
| Sửa bất kỳ file nào trong `backend/geo-common/**` hoặc `frontend/src/shared/**` khi làm feature task | **CẤM TUYỆT ĐỐI** | Framework Team Ownership |
| Sửa file nằm ngoài `allowed_files` của task | **CẤM TUYỆT ĐỐI** | MR Scope Check |
| Thêm dependency ngoài `A1/04-allowed-dependencies.json` | **CẤM TUYỆT ĐỐI** | Dependency Whitelist Check |
| Ghi đè dòng code đã được Tech Lead/Dev chỉnh sửa thủ công trên branch mà không có review comment chỉ định | **CẤM TUYỆT ĐỐI** | Git Diff Protection |
| Tự quyết định quy tắc nghiệp vụ khi Design thiếu hoặc mâu thuẫn | **CẤM TUYỆT ĐỐI** | Escalation & BA Gate 1 |
| Push trực tiếp lên `main`/`develop` hoặc merge MR chưa qua duyệt | **CẤM TUYỆT ĐỐI** | Git Branch Protection |
