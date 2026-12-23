# C.5 — Lệnh Build, Test & Lint Chuẩn của Dự án

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Backend (Maven — chạy tại `backend/`)
* **Compile & Checkstyle:** `./mvnw test-compile checkstyle:check`
* **Unit Test + ArchUnit:** `./mvnw test -Dtest="*Test,*ArchTest"`
* **Integration Test (Testcontainers PostgreSQL):** `./mvnw verify -Dtest="*IT"`
* **Full BE Verify + Coverage (JaCoCo):** `./mvnw clean verify`

## 2. Frontend (npm — chạy tại `frontend/`)
* **Type Check:** `npm run typecheck` (`tsc --noEmit`)
* **Lint & Format Check:** `npm run lint && npm run format:check`
* **Unit & Component Test (Vitest):** `npm run test -- --run --coverage`
* **Production Build:** `npm run build`

## 3. Database & Contract Validation
* **SQL Migration Lint:** `sqlfluff lint backend/geo-erp-app/src/main/resources/db/migration --dialect postgres`
* **OpenAPI Diff Check:** `oasdiff breaking base-openapi.yaml new-openapi.yaml`
