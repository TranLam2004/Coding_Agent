# A6.1 — Test Guideline (BE + FE)

> **Owner:** Tech Lead / QA | **Version:** 1.0.0

## 1. Kim tự tháp Test & Mức Coverage bắt buộc
| Loại Test | Framework | Phạm vi | Coverage tối thiểu |
| --- | --- | --- | :---: |
| **BE Unit Test** | JUnit 5 + Mockito + AssertJ | Service logic, State Machine, Validation, Calculation | `>= 85%` line & branch |
| **BE Integration Test** | SpringBootTest + **Testcontainers (`postgres:16-alpine`)** | Controller → Service → Repo → Flyway → PostgreSQL thật | 100% endpoint & happy/error path |
| **FE Component/Hook Test** | Vitest + React Testing Library + MSW | Form validation (Zod), API states (loading/error/success), Permission UI | `>= 80%` |

## 2. Quy tắc Mock & Tính độc lập
* **BE Unit Test:** Chỉ mock Repository và external Service interface; **KHÔNG** mock Mapper nếu logic đơn giản (hoặc dùng `Mappers.getMapper(...)`).
* **BE Integration Test:** **Cấm dùng H2 in-memory DB** — bắt buộc dùng Testcontainers PostgreSQL để kiểm chứng chính xác Flyway migration, partial unique index và `TIMESTAMPTZ`.
* **FE Test:** Mock HTTP bằng **MSW (`setupServer`)**, không mock trực tiếp nội bộ `antd` trừ khi cần.

## 3. Quy tắc theo Mức rủi ro
* **Medium / High Risk:** Mọi test case trong file B1 (`09-b1-test-scenarios.md`) do Tester viết **bắt buộc** phải có test tự động tương ứng gắn `[REQ-XX-NNN]`.
