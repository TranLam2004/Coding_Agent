# A1.3 — Tech Stack & Phiên bản Cố định

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Backend Stack

| Thành phần | Công nghệ | Phiên bản | Ghi chú |
| --- | --- | --- | --- |
| Runtime | OpenJDK (Temurin) | `21 LTS` | Dùng `record` cho DTO immutable, pattern matching |
| Framework | Spring Boot | `3.3.5` | Jakarta EE (`jakarta.validation.*`, KHÔNG dùng `javax.*`) |
| Build Tool | Apache Maven | `3.9.9` | Wrapper `./mvnw` |
| ORM / Persistence | Spring Data JPA / Hibernate | `6.5.x` | Đi kèm Spring Boot 3.3.5 |
| Mapping | MapStruct | `1.6.2` | `componentModel = "spring"`, cấm dùng `BeanUtils.copyProperties` |
| Boilerplate | Lombok | `1.18.34` | Chỉ dùng `@Getter`, `@Setter`, `@Builder`, `@RequiredArgsConstructor`, `@Slf4j` (cấm `@Data` trên Entity) |
| Migration | Flyway | `10.17.0` | Không dùng Liquibase |
| Common Framework | `com.geo:geo-common-framework` | `3.4.2` | Internal BOM |
| Database | PostgreSQL | `16.4` | UTC timezone (`TIMESTAMPTZ`) |
| Testing | JUnit 5 + Mockito + Testcontainers | `5.10.x` / `1.20.1` | `postgres:16-alpine` cho Integration Test |

## 2. Frontend Stack

| Thành phần | Công nghệ | Phiên bản | Ghi chú |
| --- | --- | --- | --- |
| Runtime / Pkg | Node.js / npm | `20 LTS` / `10.x` | Lockfile `package-lock.json` |
| Core | React + TypeScript | `18.3.1` / `5.5.4` | `strict: true` trong `tsconfig.json` |
| Build Tool | Vite | `5.4.8` | |
| UI Library | Ant Design (`antd`) | `5.21.4` | Dùng token theme chuẩn, không viết inline CSS tùy tiện |
| Server State | `@tanstack/react-query` | `5.59.0` | Quản lý cache, pagination, mutation |
| Client State | `zustand` | `4.5.5` | Chỉ dùng cho UI state toàn cục (filter/auth) |
| Form & Validation | `react-hook-form` + `zod` | `7.53.0` / `3.23.8` | Bắt buộc dùng `zodResolver` |
| HTTP Client | `axios` | `1.7.7` | Chỉ gọi qua `src/shared/api/httpClient.ts` |
| i18n | `react-i18next` | `15.0.2` | Cấm hardcode text hiển thị |
| Testing | Vitest + React Testing Library + MSW | `2.1.2` / `16.0.1` / `2.4.9` | Mock API bằng MSW |
