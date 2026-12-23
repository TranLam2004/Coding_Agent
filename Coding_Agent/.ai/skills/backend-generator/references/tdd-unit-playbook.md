# Backend TDD & High-Signal Unit Testing Playbook (JUnit 5 + Mockito)

> **On-demand reference for `backend-generator`.** Nạp khi viết Unit Test TDD ở Wave 2 (`*ServiceTest.java`) cho chunk `Medium`/`High` hoặc khi review độ chắc chắn của test.

## 1. Chu Trình TDD Red → Green → Refactor (Bắt Buộc)
1. **RED:** Viết Unit Test tối thiểu cho 1 hành vi → chạy lệnh verify thấy test **FAIL đúng lý do nghiệp vụ** (không phải lỗi compile ngẫu nhiên).
2. **GREEN:** Viết lượng code production tối thiểu để test PASS.
3. **REFACTOR:** Dọn trùng lặp, tách helper rõ nghĩa, chạy lại verify xác nhận vẫn xanh.
- **Không** viết `ServiceImpl` xong rồi mới viết test đối phó lấy coverage.

## 2. Gate Function — Name the Break & Hand-Derived Literals
Trước khi viết mỗi `@Test`, trả lời 2 câu:
1. **Lỗi production cụ thể nào sẽ làm test này FAIL?** (Sai nhánh `if`, thiếu tính `HALF_UP`, quên chặn tự duyệt `403`, quên check `@Version` `409`, quên `markDeleted()`).
2. **Giá trị mong đợi có được tính độc lập không?**
   - ❌ **Mirror assertion (sai):** `assertEquals(service.calcTotal(items), calcTotal(items));`
   - ✅ **Literal tự tính (đúng):** `assertEquals(new BigDecimal("125.50"), resp.totalAmount());` (với `2 * 33.33 + 1 * 58.84`).

## 3. Bộ Case Tối Thiểu Cho Một Service Nghiệp Vụ ERP
| Nhóm case | Ví dụ cụ thể | HTTP / Exception |
| --- | --- | --- |
| Happy path | Tạo `DRAFT`, tính đúng `totalAmount` `HALF_UP`, gọi `repo.save` 1 lần | `201` / `DRAFT` |
| Boundary | `quantity = 0.001`, `items` đúng 1 dòng / 100 dòng, làm tròn `.005` | Pass / `400` |
| Not found / soft-deleted | `supplierId` không tồn tại hoặc đã xóa mềm | `ErrorCode.RESOURCE_NOT_FOUND` (`404`) |
| Self-approval / RBAC | `creator == currentUserId` gọi `approve()` | `ErrorCode.FORBIDDEN` (`403`) |
| Optimistic Locking | `request.version != entity.version` | `ErrorCode.OPTIMISTIC_LOCK_CONFLICT` (`409`) |
| Invalid state transition | `approve()` trên đơn `DRAFT`/`CANCELLED`, `update()` trên đơn `SUBMITTED` | `ErrorCode.INVALID_STATE` (`422`) |

## 4. Mẫu Chuẩn `@DisplayName("[REQ-XX-NNN] ...")` & Chống Mock Thừa
```java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock private OrderRepository orderRepo;
    @InjectMocks private OrderServiceImpl service;

    @Test
    @DisplayName("[REQ-ORD-003] Rejects self-approval when approver equals creator")
    void approve_selfApproval_throwsForbidden() {
        OrderEntity entity = OrderTestDataBuilder.aSubmittedOrder()
                .withCreatedBy("user-101")
                .build();
        when(orderRepo.findById(entity.getId())).thenReturn(Optional.of(entity));

        assertThatThrownBy(() -> service.approve(entity.getId(), new VersionedActionRequest(0L)))
                .isInstanceOf(DomainException.class)
                .hasFieldOrPropertyWithValue("errorCode", ErrorCode.FORBIDDEN);

        verify(orderRepo, never()).save(any());
    }
}
```
- **Chờ bất đồng bộ (nếu có):** **Cấm `Thread.sleep(...)`** (`LamT1FloorGuard` chặn cứng) → dùng `Awaitility.await().atMost(Duration.ofSeconds(3)).untilAsserted(...)`.
- **Chỉ viết Unit Test ở Wave 2** — Integration Test với PostgreSQL thật (`*ControllerIT extends AbstractPostgresIT`) thuộc Wave 3 (`test-generator`).

## 5. Mutation Check Trước Khi Báo `DONE`
Tự thử "gây lỗi giả" trong đầu trên code vừa viết: nếu đổi `>=` thành `>`, bỏ check `creator.equals(actor)`, đổi `HALF_UP` thành `DOWN`, hoặc trả `BigDecimal.ZERO` — có ít nhất 1 test FAIL ngay không? Nếu không, bổ sung test đúng điểm hở đó.
