# A1.1 — Architecture Overview (GEO-ERP)

> **Owner:** Tech Lead | **Version:** 1.0.0

> **Bối cảnh cho Dev mới:** GEO-ERP là hệ thống quản lý bán hàng, mua hàng và kho vận nội bộ chạy trên Kubernetes. Hệ thống dùng mô hình Modular Monolith ở Backend (tách module theo nghiệp vụ) kết hợp React SPA ở Frontend để đơn giản hóa transaction ACID trên PostgreSQL.

## 1. Kiến trúc tổng thể & Luồng gọi BE ↔ FE ↔ DB

```text
[React 18 + TS SPA]
        │  HTTPS / JSON (OpenAPI 3.0 Contract, Bearer JWT)
        ▼
[API Gateway / Ingress]
        │
        ▼
[Spring Boot 3.3 Backend — Layered Architecture]
  ├── Controller Layer  (@RestController: Validate DTO, Authz, Map Response via ApiResponse<T>)
  ├── Service Layer     (@Service, @Transactional: Business logic, gọi Repository & Common)
  ├── Mapper Layer      (MapStruct: chuyển đổi Entity ↔ Request/Response DTO)
  └── Repository Layer  (Spring Data JPA: truy vấn PostgreSQL, tuyệt đối không chứa business logic)
        │  JDBC / Hibernate + Flyway Migrations
        ▼
[PostgreSQL 16 Database]
```

## 2. Các Module Nghiệp vụ

| Module | Prefix Package (BE) | Prefix Folder (FE) | Trách nhiệm |
| --- | --- | --- | --- |
| `common` *(READ-ONLY)* | `com.geo.common.*` | `src/shared/*` | Base classes, Auth, Exception, Paging, Audit, UI Kit |
| `customer` *(Mẫu chuẩn)* | `com.geo.erp.customer.*` | `src/features/customer/*` | Quản lý khách hàng & nhà cung cấp |
| `inventory` | `com.geo.erp.inventory.*` | `src/features/inventory/*` | Sản phẩm & tồn kho theo kho |
| `purchase` | `com.geo.erp.purchase.*` | `src/features/purchase/*` | Quản lý đơn mua hàng (`PurchaseOrder`) |

## 3. Quy tắc phụ thuộc cứng (Enforced by ArchUnit)

1. `Controller` **CHỈ** được gọi `Service` (cấm gọi trực tiếp `Repository` hoặc trả về JPA `Entity`).
2. `Service` **KHÔNG** được phụ thuộc `Controller` hoặc `HttpServletRequest`.
3. `Repository` **CHỈ** được gọi từ `Service` trong cùng module (gọi chéo module phải đi qua `Service` public interface).
4. Mọi module nghiệp vụ **CHỈ** được import các class public của `com.geo.common.api.*` — **CẤM** import `com.geo.common.internal.*`.
