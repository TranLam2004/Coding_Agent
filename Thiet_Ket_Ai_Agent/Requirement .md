## A. Input cấp dự án

### A1. Kiến trúc và công nghệ

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| Architecture overview | Các layer (controller/service/repository), module, luồng gọi BE↔FE↔DB | Tech Lead | ★ |
| Cấu trúc package/thư mục | Quy tắc đặt file BE và FE, tên package | Tech Lead | ★ |
| Tech stack và phiên bản | JDK, Spring Boot, build tool, React, TypeScript, thư viện UI, state management, PostgreSQL | Tech Lead | ★ |
| Danh sách dependency được phép dùng | Tránh để AI tự thêm thư viện lạ | Tech Lead | ★ |

### A2. Coding guideline và code mẫu

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| Coding guideline BE | Naming, exception handling, logging, transaction, validation, DTO/Entity mapping | Tech Lead | ★ |
| Coding guideline FE | Cấu trúc component, hooks, gọi API, form/validation, i18n, style | FE Lead | ★ |
| Source mẫu chuẩn | 1 chức năng CRUD hoàn chỉnh BE+FE+DB+test, là "đáp án mẫu" cho AI bắt chước | Tech Lead | ★ |
| Anti-pattern | Những cách viết cấm dùng, kèm ví dụ sai và đúng | Tech Lead | |
| Checkstyle, ESLint, Prettier, Sonar rule | Để AI tự kiểm tra trước khi giao | Tech Lead | ★ |

### A3. Common/Framework

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| API public của Common | Class, method, annotation, base class phải kế thừa | Framework team | ★ |
| Hướng dẫn sử dụng và sample | Cách dùng đúng: auth, exception handler, response wrapper, paging, audit | Framework team | ★ |
| Phiên bản Common đang dùng và release notes | Để AI không dùng API cũ hoặc API chưa có | Framework team | ★ |
| Known issues và workaround đã được duyệt | Tránh việc AI tự chế workaround | Framework team / Tech Lead | |

### A4. Database

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| Schema hiện tại (DDL) | Bảng, cột, kiểu, constraint, index | DBA / Tech Lead | ★ |
| Quy ước DB | Đặt tên, kiểu dữ liệu chuẩn, cột audit, soft delete, quy tắc index | DBA | ★ |
| Quy tắc migration | Flyway hay Liquibase, cách đánh version, chính sách rollback, việc gì cấm làm | DBA | ★ |

### A5. Hướng dẫn đọc Design

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| Design-reading guideline | Cấu trúc file Design Markdown, ý nghĩa từng mục, cách map sang API/màn hình/DB | BA + Tech Lead | ★ |
| Glossary nghiệp vụ | Thuật ngữ, mapping tên nghiệp vụ sang tên trong code | BA | ★ |
| Quy tắc requirement ID | Để truy vết Design → code → test | BA | ★ |

### A6. Test

| Input | Nội dung | Owner | ★ |
| --- | --- | --- | :---: |
| Test guideline | Unit test, integration test (Testcontainers), FE test; mức coverage; cách mock | Tech Lead / QA | ★ |
| Test mẫu | Test BE và FE theo chuẩn, đi kèm source mẫu ở A2 | Tech Lead | ★ |
| Test data convention | Cách tạo dữ liệu test, fixture | QA | |

---

## B. Input cho từng task

| Input | Nội dung | Nguồn | ★ |
| --- | --- | --- | :---: |
| Task ID và mức rủi ro | Low/Medium/High (theo workflow) | Tech Lead | ★ |
| Design Markdown, đúng phiên bản | Chỉ các section của task, kèm requirement ID | BA | ★ |
| Acceptance criteria | Điều kiện để coi là xong | BA | ★ |
| Q&A đã được BA chốt | Câu trả lời cho các điểm mơ hồ (Gate 1) | BA | ★ |
| Implementation Plan đã duyệt | File, class, API, DB cần sửa; chia thành các phần nhỏ | Dev (Gate 2) | ★ |
| Spec API | OpenAPI: request/response, mã lỗi | Dev / BA | ★ |
| Spec UI | Wireframe, màn hình, item, validation, message | BA / Designer | FE ★ |
| Thay đổi DB | Bảng hoặc cột mới, migration cần tạo | Dev / DBA | khi có |
| Source hiện tại | Branch và commit gốc, các file liên quan (code có sẵn, code đã sửa tay) | Git | ★ |
| Test scenario do người viết | Từ acceptance criteria (B1 trong workflow) | Dev / Tester | Medium, High |
| Manifest phiên bản | Phiên bản Design, Common, Skill và commit gốc | Tự động | ★ |
| Feedback vòng trước | Review comment, phần sửa tay (khi sinh lại hoặc patch) | Git / MR | khi có |

---

## C. Quy tắc output và giới hạn

| Input | Nội dung | ★ |
| --- | --- | :---: |
| Định dạng output | Diff hoặc patch trên branch; danh sách file thay đổi; mapping requirement → code → test; danh sách điểm "Cần xác nhận" | ★ |
| Definition of Done kỹ thuật | Build pass, test pass, lint và Sonar không có blocker, độ dài mỗi phần code khoảng 300 dòng | ★ |
| Ma trận quyền | Được và không được làm gì: không sửa Common, không sửa ngoài phạm vi task, không ghi đè phần sửa tay, không tự quyết nghiệp vụ | ★ |
| Quy tắc khi thiếu thông tin | Dừng lại và ghi câu hỏi, không tự đoán | ★ |
| Lệnh build/test | Lệnh Maven/Gradle, npm, chạy Testcontainers, để AI tự kiểm tra | ★ |

---

## Input riêng theo từng skill

| Skill | Input chính |
| --- | --- |
| Backend Generator | A1–A4 phần BE, source mẫu BE, spec API, Plan, Common API |
| Frontend Generator | Guideline FE, source mẫu FE, spec UI, spec API (để gọi API), component chung |
| DB Migration Generator | Schema hiện tại, quy ước DB, quy tắc migration, thay đổi DB của task |
| Test Generator | Test guideline, test mẫu, acceptance criteria, test scenario do người viết |
