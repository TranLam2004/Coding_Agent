# Danh mục Tài liệu Dự án GEO-ERP

| Tài liệu | Owner | Phạm vi | Mô tả |
| --- | --- | --- | --- |
| `docs/A1-architecture/01-architecture-overview.md` | Tech Lead | BE, FE, BA | Kiến trúc 3 tầng BE↔FE↔DB, các layer Spring Boot & React |
| `docs/A1-architecture/02-package-folder-structure.md` | Tech Lead | BE, FE | Quy tắc đặt package Java & thư mục React/TS |
| `docs/A1-architecture/03-tech-stack-versions.md` | Tech Lead | BE, FE, QA | Phiên bản cố định JDK 21, Spring Boot 3.3.5, React 18, PG 16 |
| `docs/A1-architecture/04-allowed-dependencies.json` | Tech Lead | BE, FE, CI | Danh sách thư viện Maven & npm được phép sử dụng |
| `docs/A2-guidelines/01-coding-guideline-be.md` | Tech Lead | BE | Naming, exception, logging, transaction, validation, MapStruct |
| `docs/A2-guidelines/02-coding-guideline-fe.md` | FE Lead | FE | Component, hooks, API client, Zod form, i18n, styling |
| `docs/A2-guidelines/03-anti-patterns.md` | Tech Lead | BE, FE | Danh sách anti-pattern cấm dùng kèm ví dụ SAI vs ĐÚNG |
| `docs/A2-guidelines/04-lint-sonar-rules.md` | Tech Lead | BE, FE, CI | Cấu hình Checkstyle, ESLint, Prettier, SonarQube rules |
| `docs/A2-guidelines/lint-configs/` | Tech Lead | BE, FE, CI | File cấu hình thực thi thật (`checkstyle.xml`, `.prettierrc`, `eslint.config.js`) |
| `docs/A2-guidelines/golden-sample-customer/` | Tech Lead | BE, FE, DB, QA | Source mẫu chuẩn CRUD Customer hoàn chỉnh BE+FE+DB+Test |
| `docs/A3-common-framework/01-common-public-api.md` | Framework Team | BE | Public API của `geo-common-framework` v3.4.2 |
| `docs/A3-common-framework/02-usage-guide-and-samples.md` | Framework Team | BE | Hướng dẫn & sample: auth, exception, response wrapper, paging, audit |
| `docs/A3-common-framework/03-version-and-release-notes.md` | Framework Team | BE | Release notes v3.4.2 & danh sách API deprecated từ v3.2 |
| `docs/A3-common-framework/04-known-issues-workarounds.md` | Framework Team | BE | Known issues & workaround đã được duyệt |
| `docs/A3-common-framework/05-fe-shared-components.md` | FE Lead | FE | Shared FE components (`PageContainer`, `DataTable`, `StatusTag`, `ConfirmModal`, `httpClient`) |
| `docs/A4-database/01-current-schema.sql` | DBA / Tech Lead | DB, BE, QA | Schema DDL hiện tại (`customers`, `warehouses`, `products`) |
| `docs/A4-database/02-db-conventions.md` | DBA | DB, BE | Quy ước đặt tên bảng/cột, audit cols, soft delete, index |
| `docs/A4-database/03-migration-rules.md` | DBA | DB | Quy tắc Flyway versioning, rollback & các thao tác cấm |
| `docs/A5-design-guide/01-design-reading-guideline.md` | BA + Tech Lead | BA, BE, FE | Cấu trúc file Design MD & quy tắc map sang API/UI/DB |
| `docs/A5-design-guide/02-business-glossary.json` | BA | All | Từ điển ánh xạ thuật ngữ nghiệp vụ ↔ tên trong code |
| `docs/A5-design-guide/03-requirement-id-rules.md` | BA | All | Quy tắc định dạng `REQ-XX-NNN` & thẻ `@req` / `[REQ-XX-NNN]` |
| `docs/A6-testing/01-test-guideline.md` | Tech Lead / QA | QA, BE, FE | Chiến lược Unit, Testcontainers, FE test, coverage ≥80%, mock |
| `docs/A6-testing/02-test-samples.md` | Tech Lead | QA, BE, FE | Test mẫu BE & FE chuẩn cho chức năng Customer |
| `docs/A6-testing/03-test-data-convention.md` | QA | QA, BE, FE | Quy ước tạo Fixture, Test Data Builder & SQL seed |
| `governance/01-output-format.md` | Tech Lead | All | Quy chuẩn gói bàn giao MR (4 thành phần) |
| `governance/02-definition-of-done.md` | Tech Lead | All | Definition of Done kỹ thuật (build/test/lint/Sonar 0 blocker, ~300 LOC) |
| `governance/03-permission-matrix.md` | Tech Lead | All | Phân quyền thay đổi mã nguồn & ranh giới phạm vi task |
| `governance/04-stop-and-ask-rules.md` | Tech Lead / BA | All | Quy tắc dừng & ghi nhận điểm "Cần xác nhận" khi thiếu thông tin |
| `governance/05-build-test-commands.md` | Tech Lead | BE, FE, QA | Lệnh build, test, Testcontainers, Checkstyle, ESLint, Sonar |
