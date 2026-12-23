# GEO-ERP Project (POC — `SCR-GRN-001`)

Cấu trúc đóng gói gọn toàn bộ ứng dụng chạy được:

```text
app/
├── docker-compose.yml   # PostgreSQL 16 (port 5432, db: geo_erp, user/pass: geo/geo)
├── backend/             # Spring Boot 3.3.5 / Java 21 / Maven multi-module
│   ├── geo-common/      # Shared stubs (ApiResponse, PageResponse, BaseAuditableEntity, ...)
│   └── geo-erp-app/     # GoodsReceipt API + Flyway migrations + UT + IT (Testcontainers)
└── frontend/            # React 18 / TypeScript 5.5 / Vite 5 / AntD 5 / Vitest
```

## Quickstart (PowerShell)

### 1. Khởi động PostgreSQL 16
```powershell
Set-Location "C:\Users\User\Downloads\GEO\GEO\app"
docker compose up -d postgres
```

### 2. Chạy Backend (`http://localhost:8080`, tự chạy Flyway)
```powershell
Set-Location "C:\Users\User\Downloads\GEO\GEO\app\backend"
mvn install -DskipTests
mvn -pl geo-erp-app spring-boot:run "-Dspring-boot.run.profiles=dev"
```

### 3. Nạp dữ liệu mẫu (`SCR-GRN-001-seed.sql`, chạy 1 lần)
```powershell
Get-Content "C:\Users\User\Downloads\GEO\GEO\app\backend\geo-erp-app\src\test\resources\db\seed\SCR-GRN-001-seed.sql" -Raw | docker exec -i geo-erp-postgres psql -U geo -d geo_erp
```

### 4. Chạy Frontend (`http://localhost:5173/goods-receipts`)
```powershell
Set-Location "C:\Users\User\Downloads\GEO\GEO\app\frontend"
npm run dev
```

## Chạy Test

```powershell
# Backend Unit Test (Mockito)
Set-Location "C:\Users\User\Downloads\GEO\GEO\app\backend"
mvn test "-Dtest=GoodsReceiptServiceTest" "-Dsurefire.failIfNoSpecifiedTests=false" -pl geo-erp-app -am

# Backend Integration Test (Testcontainers Postgres 16 — cần bật Docker Desktop)
mvn verify "-Dtest=GoodsReceiptControllerIT" "-Dit.test=GoodsReceiptControllerIT" "-Dsurefire.failIfNoSpecifiedTests=false" "-Dfailsafe.failIfNoSpecifiedTests=false" -pl geo-erp-app -am

# Frontend Typecheck & Tests (Vitest + RTL + MSW)
Set-Location "C:\Users\User\Downloads\GEO\GEO\app\frontend"
npx tsc --noEmit
npm run test -- --run
```
