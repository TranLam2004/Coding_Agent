# A2.4 — Checkstyle, ESLint, Prettier & Sonar Rules

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Backend — Checkstyle & SonarQube
* **Line length:** Tối đa `120` ký tự.
* **Imports:** Cấm wildcard import (`import java.util.*;`) và cấm unused imports.
* **Method complexity:** Cognitive Complexity ≤ `15` (Sonar rule `java:S3776`); độ dài method ≤ `50` dòng.
* **Null safety & Optional:** Không gọi `Optional.get()` mà chưa kiểm tra; ưu tiên `.orElseThrow(() -> new GeoBusinessException(...))`.
* **Sonar Quality Gate:** `0 Blocker`, `0 Critical`, `0 Security Hotspot` mới, Duplicated Lines ≤ `3%`, Line Coverage trên code mới ≥ `80%`.

## 2. Frontend — ESLint & Prettier
* **ESLint rules bật cứng (`error`):**
  - `@typescript-eslint/no-explicit-any`: `error`
  - `@typescript-eslint/no-unused-vars`: `error`
  - `react-hooks/rules-of-hooks`: `error`
  - `react-hooks/exhaustive-deps`: `warn`
  - `no-console`: `error` (trừ `console.error` trong ErrorBoundary)
* **Prettier config:** `singleQuote: true`, `semi: true`, `printWidth: 100`, `tabWidth: 2`, `trailingComma: "all"`.

## 3. ArchUnit & ast-grep Rules (Chạy tự động ở `/verify`)
* `ArchUnit`: Chặn `Controller → Repository`, chặn import `com.geo.common.internal.*`, chặn field injection `@Autowired`.
* `ast-grep`: Chặn `@Data` trên `@Entity`, chặn `fetch(` trong `src/features/**`, chặn `new Date()` cho business timestamp BE.
