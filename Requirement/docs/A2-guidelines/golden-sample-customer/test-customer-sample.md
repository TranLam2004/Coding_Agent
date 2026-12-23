# Golden Sample Test — `Customer`

> **Owner:** Tech Lead | **Version:** 1.0.0

## 1. BE Unit Test (`CustomerServiceTest.java`)
```java
@ExtendWith(MockitoExtension.class)
class CustomerServiceTest {
    @Mock private CustomerRepository customerRepository;
    @Mock private CustomerMapper customerMapper;
    @InjectMocks private CustomerServiceImpl customerService;

    @Test
    @DisplayName("[REQ-CUS-001] Should throw DUPLICATE_RESOURCE when customerCode already exists")
    void create_duplicateCode_throwsBusinessException() {
        var req = new CreateCustomerRequest("CUS-001", "Acme Corp", "0101234567");
        when(customerRepository.existsByCustomerCode("CUS-001")).thenReturn(true);

        assertThatThrownBy(() -> customerService.create(req))
            .isInstanceOf(GeoBusinessException.class)
            .extracting("errorCode")
            .isEqualTo(GeoErrorCode.DUPLICATE_RESOURCE);
    }
}
```

## 2. Base Testcontainers Class (`AbstractPostgresIT.java`) & Integration Test (`CustomerControllerIT.java`)
```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public abstract class AbstractPostgresIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("geo_erp_test")
        .withUsername("test")
        .withPassword("test");

    @DynamicPropertySource
    static void registerProps(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```
```java
class CustomerControllerIT extends AbstractPostgresIT {
    @Autowired private TestRestTemplate restTemplate;

    @Test
    @DisplayName("[REQ-CUS-001] POST /api/v1/customers creates customer and returns 201")
    void createCustomer_validPayload_returns201() {
        var req = new CreateCustomerRequest("CUS-900", "GEO Partner", "0109998888");
        ResponseEntity<ApiResponse<CustomerResponse>> res = postAsAuthorized("/api/v1/customers", req, "CUSTOMER_WRITE");

        assertThat(res.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(res.getBody().data().customerCode()).isEqualTo("CUS-900");
    }
}
```

## 3. FE Component Test (`CustomerForm.test.tsx` — Vitest + RTL)
```tsx
describe('CustomerForm', () => {
  it('[REQ-CUS-001] submits valid customer payload', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    renderWithProviders(<CustomerForm onSubmit={onSubmit} isPending={false} />);

    await user.type(screen.getByLabelText(/customerCode/i), 'CUS-001');
    await user.type(screen.getByLabelText(/name/i), 'Acme Corp');
    await user.click(screen.getByRole('button', { name: /save/i }));

    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ customerCode: 'CUS-001', name: 'Acme Corp' }));
  });
});
```
