# Writing Good Tests — Enterprise QA Bible (`LamT1*`)

> **On-demand reference for `test-generator` (shared with `test-scenario-b1` & `test-data-generator`).** Nạp khi thiết kế kịch bản B1, viết Data Builder/MSW fixture, hoặc sinh Integration Test (Testcontainers) & FE Screen Test ở Wave 3.

## 1. Hai Nguyên Lý Cốt Lõi
1. **Every test names the break it catches:** Trước khi viết test, chỉ rõ *thay đổi lỗi nào trong production* phải làm test này FAIL.
2. **Every test exercises the real thing:** Không kiểm tra tồn tại của mock; chỉ mock ranh giới chậm/bên ngoài (server bên thứ 3) và giữ real DB (`postgres:16-alpine` Testcontainers) ở `*IT`.

## 2. Gate Function — Name the Break & Hand-Derived Literals
- **Tự tính giá trị mong đợi độc lập** (dùng literal hoặc bảng fixture viết tay). Không dùng lại chính hàm/builder của code đang test để tính `expected`!
  - ❌ **Mirror assertion:** `expect(calcPoTotal(items)).toBe(calcPoTotal(items));`
  - ✅ **Hand-derived literal:** `expect(calcPoTotal([{ qty: 2, price: 33.33 }])).toBe(66.66);`
- **No change detectors:** Không test cứng hằng số nội bộ (`expect(MAX_ITEMS).toBe(100)`); hãy test hành vi phụ thuộc vào quyết định đó (*"gửi 101 dòng hàng bị từ chối với HTTP 400"*).
- **Test contract của bạn, không test framework:** Không viết test chỉ để chứng minh Spring router map `@GetMapping` hay React render `<div>`.

## 3. Gate Function — Mock Hygiene & Real Components
- Học đủ side effects của hàm thật trước khi mock. Không để mock nuốt mất side effect quan trọng (VD: ghi audit log, tăng `@Version`).
- Mock response phải **phản chiếu đầy đủ cấu trúc thật** (mọi field trong OpenAPI `api-types.ts`), tránh mock thiếu trường khiến test xanh giả còn tích hợp vỡ.
- Helper cleanup chỉ phục vụ test đặt trong `src/test/` / `__tests__/`, **không** nhét hàm `destroyForTest()` vào class production.
- Khi mock setup dài hơn logic test → chuyển sang Integration Test với component/DB thật.

## 4. Condition-Based Waiting (Cấm `Thread.sleep` / `setTimeout`)
`LamT1FloorGuard` chặn cứng `Thread.sleep()` & `setTimeout()` trong mọi file test:
- **Backend (Java):**
  ```java
  await().atMost(Duration.ofSeconds(3))
         .pollInterval(Duration.ofMillis(100))
         .untilAsserted(() -> assertThat(auditRepo.countByEntityId(poId)).isEqualTo(1));
  ```
- **Frontend (Vitest + RTL):**
  ```ts
  await waitFor(() => {
    expect(screen.getByRole('status')).toHaveTextContent(/approved/i);
  });
  ```

## 5. Mẫu Chuẩn Integration Test (Testcontainers PostgreSQL 16) & FE Screen Test
- **Backend `*ControllerIT extends AbstractPostgresIT`** (cấm H2 in-memory!):
  - Xác thực trọn luồng Flyway migration + HTTP status + `ApiErrorResponse` (`code`, `traceId`) + DB state thật + `@Version` optimistic lock (`409`) + creator self-approval (`403`) + invalid transition (`422`) + **soft-delete isolation** (bản ghi đã `markDeleted()` không xuất hiện trên GET/list và cho phép tạo lại cùng `po_number`).
  - Mọi test method gắn `@DisplayName("[REQ-XX-NNN] ...")` (và `@Tag("REQ-XX-NNN")`).
- **Frontend Screen Test (Vitest + RTL + MSW):**
  - Mock HTTP ở tầng mạng bằng **MSW** khớp `generated/api-types.ts`.
  - Test hành vi người dùng nhìn thấy (`getByRole`, `getByLabelText`): phân quyền nút bấm, validation lỗi form, gọi API đúng payload, i18n không sót key thô (`actions.addItem`), trạng thái empty/error/loading.
  - Mọi `it('[REQ-XX-NNN] ...', ...)` bắt buộc gắn đúng Requirement ID.

## 6. Mutation Check & Danh Sách Dấu Hiệu Cảnh Báo
Trước khi kết thúc file test, kiểm tra tâm trí từng phép đột biến trên code thật — ít nhất 1 test phải FAIL cho mỗi loại:
- Đổi sai hằng số / boundary (`>=` thành `>`, `100` thành `99`)
- Bỏ mất 1 nhánh validation (`supplier.status == ACTIVE`, `creator != approver`)
- Bỏ mất side effect (không ghi `approved_at`, không invalidate query cache)
- Trả default/empty khi có lỗi thay vì throw `DomainException`

**Warning Signs (phải sửa ngay nếu thấy):**
- Setup và assertion dùng chung 1 biến tham chiếu (tự so sánh với chính nó).
- Test chỉ kiểm `*-mock` testId hoặc chỉ check *"không throw exception"*.
- Có `@Disabled`, `@Ignore`, `it.skip()`, `Thread.sleep()`, hoặc xóa bớt assertion cũ.
- Mock setup chiếm hơn 50% độ dài test file.
