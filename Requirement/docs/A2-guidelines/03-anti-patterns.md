# A2.3 — Anti-Patterns (Cấm dùng — Kèm ví dụ SAI vs ĐÚNG)

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Backend Anti-Patterns

### AP-BE-01: Dùng `@Autowired` trên field
```java
// ❌ SAI
@Service
public class PurchaseOrderServiceImpl {
    @Autowired
    private PurchaseOrderRepository repo;
}

// ✅ ĐÚNG
@Service
@RequiredArgsConstructor
public class PurchaseOrderServiceImpl implements PurchaseOrderService {
    private final PurchaseOrderRepository repo;
}
```

### AP-BE-02: Dùng `@Data` của Lombok trên JPA `@Entity`
```java
// ❌ SAI — gây lỗi LazyInitializationException & hashCode sai khi lưu Set
@Entity
@Data
public class PurchaseOrderEntity extends BaseAuditableEntity { ... }

// ✅ ĐÚNG
@Entity
@Getter
@Setter
@NoArgsConstructor
public class PurchaseOrderEntity extends BaseAuditableEntity { ... }
```

### AP-BE-03: Trả trực tiếp JPA Entity từ Controller hoặc dùng `double` cho tiền tệ
```java
// ❌ SAI
@GetMapping("/{id}")
public PurchaseOrderEntity getById(@PathVariable UUID id) { ... }
private double totalAmount;

// ✅ ĐÚNG
@GetMapping("/{id}")
public ApiResponse<PurchaseOrderResponse> getById(@PathVariable UUID id) { ... }
private BigDecimal totalAmount;
```

### AP-BE-04: Dùng API Deprecated của `geo-common` v3.2 (`LegacyResponse` / `GeoException`)
```java
// ❌ SAI (đã deprecated ở v3.4.2)
throw new GeoException("NOT_FOUND");
return LegacyResponse.ok(data);

// ✅ ĐÚNG (v3.4.2)
throw new GeoBusinessException(GeoErrorCode.RESOURCE_NOT_FOUND, "PurchaseOrder", id);
return ApiResponse.success(data);
```

---

## 2. Frontend Anti-Patterns

### AP-FE-01: Gọi `fetch` trực tiếp hoặc `useEffect` để fetch data thay vì TanStack Query
```ts
// ❌ SAI
useEffect(() => {
  fetch('/api/v1/purchase-orders').then(r => r.json()).then(setData);
}, []);

// ✅ ĐÚNG
const { data, isLoading } = usePurchaseOrderList(searchParams);
```

### AP-FE-02: Hardcode text hiển thị hoặc dùng `any`
```tsx
// ❌ SAI
<Button onClick={(e: any) => submit(e)}>Tạo đơn hàng</Button>

// ✅ ĐÚNG
<Button loading={isPending} htmlType="submit">{t('actions.create')}</Button>
```
