# Golden Sample BE — `Customer` (Spring Boot 3.3 + `geo-common` v3.4.2)

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. Entity (`CustomerEntity.java`)
```java
@Entity
@Table(name = "customers")
@SQLRestriction("deleted_at IS NULL")
@Getter
@Setter
@NoArgsConstructor
public class CustomerEntity extends BaseAuditableEntity {

    @Column(name = "customer_code", nullable = false, length = 32, unique = true)
    private String customerCode;

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "tax_code", length = 32)
    private String taxCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private CustomerStatus status = CustomerStatus.ACTIVE;
}
```

## 2. DTOs (`CreateCustomerRequest.java` & `CustomerResponse.java`)
```java
public record CreateCustomerRequest(
    @NotBlank @Size(max = 32) String customerCode,
    @NotBlank @Size(max = 200) String name,
    @Size(max = 32) String taxCode
) {}

public record CustomerResponse(
    UUID id,
    String customerCode,
    String name,
    String taxCode,
    CustomerStatus status,
    Instant createdAt,
    String createdBy
) {}
```

## 3. Repository & Service Interface (`CustomerRepository.java` & `CustomerService.java`)
```java
public interface CustomerRepository extends JpaRepository<CustomerEntity, UUID> {
    boolean existsByCustomerCode(String customerCode);

    @Query("""
        SELECT c FROM CustomerEntity c
        WHERE (:keyword IS NULL OR :keyword = ''
               OR LOWER(c.customerCode) LIKE LOWER(CONCAT('%', :keyword, '%'))
               OR LOWER(c.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
        """)
    Page<CustomerEntity> searchByKeyword(@Param("keyword") String keyword, Pageable pageable);
}

public interface CustomerService {
    CustomerResponse create(CreateCustomerRequest request);
    PageResponse<CustomerResponse> search(String keyword, Pageable pageable);
}
```

## 4. Mapper (`CustomerMapper.java`)
```java
@Mapper(componentModel = "spring", unmappedTargetPolicy = ReportingPolicy.ERROR)
public interface CustomerMapper {
    @Mapping(target = "id", ignore = true)
    @Mapping(target = "status", constant = "ACTIVE")
    @Mapping(target = "createdAt", ignore = true)
    @Mapping(target = "createdBy", ignore = true)
    @Mapping(target = "updatedAt", ignore = true)
    @Mapping(target = "updatedBy", ignore = true)
    @Mapping(target = "deletedAt", ignore = true)
    @Mapping(target = "version", ignore = true)
    CustomerEntity toEntity(CreateCustomerRequest request);

    CustomerResponse toResponse(CustomerEntity entity);
}
```

## 4. Service (`CustomerServiceImpl.java`)
```java
@Slf4j
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class CustomerServiceImpl implements CustomerService {

    private final CustomerRepository customerRepository;
    private final CustomerMapper customerMapper;

    // @req(REQ-CUS-001)
    @Override
    @Transactional
    @GeoAuditLog(action = "CUSTOMER_CREATE", resource = "Customer")
    public CustomerResponse create(CreateCustomerRequest request) {
        if (customerRepository.existsByCustomerCode(request.customerCode())) {
            throw new GeoBusinessException(GeoErrorCode.DUPLICATE_RESOURCE, "Customer", request.customerCode());
        }
        CustomerEntity saved = customerRepository.save(customerMapper.toEntity(request));
        log.info("Created customer id={} code={}", saved.getId(), saved.getCustomerCode());
        return customerMapper.toResponse(saved);
    }

    // @req(REQ-CUS-002)
    @Override
    public PageResponse<CustomerResponse> search(String keyword, Pageable pageable) {
        Page<CustomerEntity> page = customerRepository.searchByKeyword(keyword, pageable);
        return PageResponse.from(page.map(customerMapper::toResponse));
    }
}
```

## 5. Controller (`CustomerController.java`)
```java
@RestController
@RequestMapping("/api/v1/customers")
@RequiredArgsConstructor
public class CustomerController {

    private final CustomerService customerService;

    // @req(REQ-CUS-001)
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @PreAuthorize("hasAuthority('CUSTOMER_WRITE')")
    public ApiResponse<CustomerResponse> create(@Valid @RequestBody CreateCustomerRequest request) {
        return ApiResponse.success(customerService.create(request));
    }

    // @req(REQ-CUS-002)
    @GetMapping
    @PreAuthorize("hasAuthority('CUSTOMER_READ')")
    public ApiResponse<PageResponse<CustomerResponse>> search(
            @RequestParam(required = false) String keyword,
            @PageableDefault(size = 20, sort = "createdAt", direction = Sort.Direction.DESC) Pageable pageable) {
        return ApiResponse.success(customerService.search(keyword, pageable));
    }
}
```
