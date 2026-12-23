# A1.2 — Cấu trúc Package & Thư mục (BE & FE)

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Backend (`backend/` — Maven Multi-module)

```text
backend/
├── geo-common/                                  # [READ-ONLY] Do Framework Team quản lý, không chỉnh sửa trong feature task
└── geo-erp-app/
    └── src/
        ├── main/
        │   ├── java/com/geo/erp/
        │   │   └── <module>/                    # VD: customer, purchase
        │   │       ├── controller/              # *Controller.java
        │   │       ├── service/                 # *Service.java (interface) & impl/*ServiceImpl.java
        │   │       ├── repository/              # *Repository.java
        │   │       ├── entity/                  # *Entity.java (extends BaseAuditableEntity)
        │   │       ├── dto/
        │   │       │   ├── request/             # Create*Request.java, Update*Request.java, *SearchCriteria.java
        │   │       │   └── response/            # *Response.java, *SummaryResponse.java
        │   │       ├── mapper/                  # *Mapper.java (MapStruct)
        │   │       └── enums/                   # *Status.java
        │   └── resources/
        │       └── db/migration/                # VYYYYMMDDHHMM__<action>_<object>.sql (Flyway)
        └── test/
            └── java/com/geo/erp/<module>/
                ├── service/                     # *ServiceTest.java (Unit Test - Mockito)
                ├── controller/                  # *ControllerIT.java (Integration Test - Testcontainers)
                └── fixture/                     # *TestDataBuilder.java
```

## 2. Frontend (`frontend/` — Feature-Based Architecture)

```text
frontend/src/
├── shared/                                      # [SHARED] Dùng chung, không tự ý sửa khi làm feature
│   ├── api/httpClient.ts                        # Axios wrapper chuẩn (auto attach JWT + unwrap ApiResponse)
│   ├── components/                              # PageContainer, DataTable, StatusTag, ConfirmModal
│   └── types/pagination.ts                      # PageResponse<T>, ApiResponse<T>
└── features/
    └── <feature>/                               # VD: customer, purchase-order
        ├── api/                                 # <feature>Api.ts (gọi httpClient)
        ├── hooks/                               # use<Feature>List.ts, useCreate<Feature>.ts (TanStack Query)
        ├── components/                          # <Feature>Form.tsx, <Feature>Table.tsx, <Feature>StatusTag.tsx
        ├── pages/                               # <Feature>ListPage.tsx, <Feature>DetailPage.tsx
        ├── schemas/                             # <feature>Schema.ts (Zod validation)
        ├── types/                               # <feature>.types.ts (khớp OpenAPI Spec)
        ├── locales/                             # vi.json, en.json (i18n keys)
        └── __tests__/                           # <Feature>Form.test.tsx, <Feature>ListPage.test.tsx
```

## 3. Quy tắc đặt tên file

* **Java:** `PascalCase`, hậu tố rõ vai trò (`PurchaseOrderController`, `PurchaseOrderServiceImpl`, `PurchaseOrderEntity`).
* **TypeScript / React:** Component & Page dùng `PascalCase.tsx`; hooks dùng `useCamelCase.ts`; api/schema/types dùng `camelCase.ts`.
