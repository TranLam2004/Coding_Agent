# Security Review Checklist (Spring Boot 3.3 + React 18 + OWASP Top 10:2025)

> **On-demand reference for `two-stage-reviewer` (and `backend-generator` / `frontend-generator`).** Nạp khi review thay đổi liên quan Auth, RBAC, API input, SQL/JPQL, file upload, tích hợp ngoài, dependency mới hoặc dữ liệu nhạy cảm/PII.

## 1. Threat Modeling Nhanh (Kiểm Trước Khi Đọc Từng Dòng)
- [ ] Đã xác định rõ trust boundaries (HTTP request, webhook, file upload, batch/queue, LLM output).
- [ ] Đã điểm danh tài sản nhạy cảm (tiền tệ, quyền duyệt, PII, JWT, khóa API).
- [ ] Đã kiểm abuse cases cốt lõi: IDOR đổi `{id}`, tự duyệt đơn của mình, mass assignment trường `status`/`totalAmount`/`approvedBy`, replay request.

## 2. Authentication & Authorization (`A01:2025`, `A07:2025`)
- [ ] Mọi endpoint bảo vệ đều có `@PreAuthorize` / scope đúng OpenAPI (`ORDER_READ`, `ORDER_WRITE`, `ORDER_APPROVE`).
- [ ] Có kiểm tra **ownership / tenant / creator != approver** ở tầng **Service** (không chỉ ẩn nút trên FE!).
- [ ] Không có endpoint vô tình mở `permitAll()` hoặc bỏ quên kế thừa `security:` toàn cục.
- [ ] JWT được kiểm chữ ký, expiration, issuer; mật khẩu hash bằng bcrypt (≥12 rounds) / argon2 / scrypt; cookie (nếu dùng) có `HttpOnly`, `Secure`, `SameSite=Lax`.
- [ ] Endpoint đăng nhập / reset / xuất dữ liệu nhạy cảm có giới hạn tần suất (rate limit).

## 3. Input Validation, Injection & SSRF (`A01:2025`, `A05:2025`)
- [ ] Controller dùng `@Valid` với DTO allowlist rõ ràng (cấm bind thẳng JPA `@Entity` tránh mass assignment).
- [ ] Ràng buộc `min`/`max`/`minLength`/`maxLength`/`pattern` bằng Jakarta Validation khớp OpenAPI.
- [ ] **100% SQL/JPQL parameterized** — cấm nối chuỗi vào `@Query` hoặc `EntityManager.createNativeQuery(...)`.
- [ ] Mọi `@Query(nativeQuery = true)` phải có `deleted_at IS NULL` (Hibernate `@SQLRestriction` bypass) để tránh rò rỉ bản ghi đã xóa mềm.
- [ ] Frontend **không** dùng `dangerouslySetInnerHTML`, `innerHTML`, `eval()`, hoặc redirect URL chưa kiểm tra allowlist (chống XSS & Open Redirect).
- [ ] Mọi HTTP call phía server tới URL do dữ liệu cung cấp phải qua domain allowlist & chặn IP nội bộ/metadata (chống SSRF).
- [ ] Thao tác file path xóa/ghi/đọc động phải resolve canonical path và xác nhận nằm trong thư mục gốc cho phép (chống Path Traversal).

## 4. Cryptography, Secrets & Data Protection (`A04:2025`, `A09:2025`)
- [ ] 0 secret/token/JWT/password/JDBC credentials/private key trong code, test, config YAML/properties hay log (`LamT1SecretGuard` pass).
- [ ] Placeholder môi trường dùng `${ENV_VAR}` — không commit file `.env*`, `.jks`, `.p12`, `.pfx`, `.pem`, `.key`.
- [ ] API response **không** trả trường nhạy cảm (`passwordHash`, `secret`, internal stacktrace, raw SQL).
- [ ] Log `@Slf4j` không in `Authorization` header, token, password hoặc payload PII đầy đủ.

## 5. Error Handling, Supply Chain & AI/LLM Security (`A03:2025`, `A08:2025`, `A10:2025`)
- [ ] **Fail closed:** Mọi nhánh catch/error xử lý rõ ràng, không swallow exception (`catch (Exception e) {}`), trả `ApiErrorResponse` chung kèm `traceId` (không lộ internals).
- [ ] Dependency mới (Maven/npm) nằm 100% trong `docs/A1-architecture/04-allowed-dependencies.json` (cấm `lodash`, `moment`, `modelmapper`, `commons-beanutils`, `jquery`).
- [ ] **Nếu có tính năng gọi LLM:** Output LLM được xem là dữ liệu untrusted (không đưa thẳng vào SQL/shell/HTML/file path); prompt injection được giả định nên quyền hạn bắt buộc ép cứng trong code; có giới hạn token/rate/retry.

## 6. Bảng Đối Chiếu Nhanh OWASP Top 10:2025
| Mã | Nhóm lỗ hổng | Điểm chặn chính trong Project |
| --- | --- | --- |
| `A01:2025` | Broken Access Control & SSRF | `@PreAuthorize` + Service ownership/self-approval check + URL allowlist |
| `A02:2025` | Security Misconfiguration | Restrictive CORS (cấm `*` kèm credentials), CSP/security headers, fail-closed defaults |
| `A03:2025` | Software Supply Chain Failures | `04-allowed-dependencies.json` + lockfile bất biến + `permission_guard --post` |
| `A04:2025` | Cryptographic Failures | `LamT1SecretGuard` + HTTPS + bcrypt/argon2 + cấm `.p12`/`.jks` |
| `A05:2025` | Injection | Parameterized JPQL/SQL + Jakarta `@Valid` + React auto-escape |
| `A08:2025` | Software/Data Integrity | `@Version` optimistic lock + cấm unsafe deserialization |
| `A09:2025` | Security Logging Failures | `@AuditLog` đúng bean (tránh Spring AOP self-invocation) + log structured không chứa secret |
| `A10:2025` | Exceptional Conditions | Cấm empty catch + `ApiErrorResponse` chuẩn kèm `traceId` |
