package com.geo.erp.inventory.controller;

import lombok.RequiredArgsConstructor;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestConstructor;
import org.springframework.test.context.TestConstructor.AutowireMode;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureMockMvc
@TestConstructor(autowireMode = AutowireMode.ALL)
@RequiredArgsConstructor
class GoodsReceiptControllerIT {

    private static final String DRAFT_ID = "44444444-4444-4444-4444-444444444401";
    private static final String CONFIRMED_ID = "44444444-4444-4444-4444-444444444402";
    private static final String CANCELLED_ID = "44444444-4444-4444-4444-444444444405";
    private static final String SOFT_DELETED_ID = "44444444-4444-4444-4444-444444444406";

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

    private final MockMvc mockMvc;

    private final JdbcTemplate jdbcTemplate;

    @AfterEach
    void cleanup() {
        jdbcTemplate.execute("DELETE FROM goods_receipt_items");
        jdbcTemplate.execute("DELETE FROM goods_receipts");
        jdbcTemplate.execute("DELETE FROM grn_number_sequences");
        jdbcTemplate.execute("DELETE FROM products");
        jdbcTemplate.execute("DELETE FROM warehouses");
        jdbcTemplate.execute("DELETE FROM customers");
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-001")
    @DisplayName("[REQ-GRN-001] GET /api/v1/goods-receipts excludes soft-deleted rows and returns active page")
    void search_excludesSoftDeletedRows() throws Exception {
        mockMvc.perform(get("/api/v1/goods-receipts")
                        .param("page", "0")
                        .param("size", "20")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.totalElements").value(5))
                .andExpect(jsonPath("$.data.items.length()").value(5))
                .andExpect(jsonPath("$.data.items[0].grnNumber").value("GRN-202612-0001"));
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-001")
    @DisplayName("[REQ-GRN-001] GET /api/v1/goods-receipts returns 400 on invalid date range or size > 100")
    void search_invalidFilters_returns400() throws Exception {
        mockMvc.perform(get("/api/v1/goods-receipts")
                        .param("fromDate", "2026-12-22")
                        .param("toDate", "2026-12-01")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("GEO-400"));

        mockMvc.perform(get("/api/v1/goods-receipts")
                        .param("size", "101")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("GEO-400"));
    }

    @Test
    @Tag("REQ-GRN-001")
    @DisplayName("[REQ-GRN-001] GET /api/v1/goods-receipts returns 403 when missing GRN_READ")
    void search_missingAuthority_returns403() throws Exception {
        mockMvc.perform(get("/api/v1/goods-receipts")
                        .with(jwt().authorities(new SimpleGrantedAuthority("OTHER_READ"))))
                .andExpect(status().isForbidden());
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-002")
    @DisplayName("[REQ-GRN-002] GET /api/v1/goods-receipts/summary computes UTC confirmedValueThisMonth accurately")
    void summary_computesUtcActiveKpi() throws Exception {
        mockMvc.perform(get("/api/v1/goods-receipts/summary")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalCount").value(5))
                .andExpect(jsonPath("$.data.draftCount").value(1))
                .andExpect(jsonPath("$.data.confirmedCount").value(3))
                .andExpect(jsonPath("$.data.cancelledCount").value(1))
                .andExpect(jsonPath("$.data.confirmedValueThisMonth").value(20700001.00));
    }

    @Test
    @Tag("REQ-GRN-002")
    @DisplayName("[REQ-GRN-002] GET /api/v1/goods-receipts/summary returns zeros on empty database")
    void summary_emptyDb_returnsZeros() throws Exception {
        mockMvc.perform(get("/api/v1/goods-receipts/summary")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalCount").value(0))
                .andExpect(jsonPath("$.data.confirmedValueThisMonth").value(0.00));
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-003")
    @DisplayName("[REQ-GRN-003] DELETE DRAFT soft-deletes row and allows reusing grn_number via partial unique index")
    void deleteDraft_softDeletesAndAllowsCodeReuse() throws Exception {
        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", DRAFT_ID)
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_WRITE"))))
                .andExpect(status().isNoContent());

        Integer physicalCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM goods_receipts WHERE id = ? AND deleted_at IS NOT NULL",
                Integer.class,
                UUID.fromString(DRAFT_ID)
        );
        assertThat(physicalCount).isEqualTo(1);

        mockMvc.perform(get("/api/v1/goods-receipts/summary")
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalCount").value(4))
                .andExpect(jsonPath("$.data.draftCount").value(0));

        // Partial unique index uq_goods_receipts_grn_number_active allows reusing GRN-202612-0001
        UUID replacementId = UUID.randomUUID();
        jdbcTemplate.update(
                """
                        INSERT INTO goods_receipts (
                            id, grn_number, supplier_id, warehouse_id, receipt_date, status, total_amount,
                            version, created_at, created_by, updated_at, updated_by, deleted_at
                        ) VALUES (?, ?, ?, ?, CURRENT_DATE, 'DRAFT', ?, 0, ?, 'it-bot', ?, 'it-bot', NULL)
                        """,
                replacementId,
                "GRN-202612-0001",
                UUID.fromString("11111111-1111-1111-1111-111111111101"),
                UUID.fromString("22222222-2222-2222-2222-222222222201"),
                new BigDecimal("1000000.00"),
                Timestamp.from(Instant.now()),
                Timestamp.from(Instant.now())
        );

        Integer activeReuseCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM goods_receipts WHERE grn_number = 'GRN-202612-0001' AND deleted_at IS NULL",
                Integer.class
        );
        assertThat(activeReuseCount).isEqualTo(1);
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-003")
    @DisplayName("[REQ-GRN-003] DELETE returns 422 on CONFIRMED/CANCELLED and 404 on missing/soft-deleted")
    void deleteDraft_invalidStateOrMissing_returns422And404() throws Exception {
        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", CONFIRMED_ID)
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_WRITE"))))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("GEO-422-STATE"));

        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", CANCELLED_ID)
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_WRITE"))))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("GEO-422-STATE"));

        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", SOFT_DELETED_ID)
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_WRITE"))))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("GEO-404"));

        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", UUID.randomUUID())
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_WRITE"))))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("GEO-404"));
    }

    @Test
    @Sql("/db/seed/SCR-GRN-001-seed.sql")
    @Tag("REQ-GRN-003")
    @DisplayName("[REQ-GRN-003] DELETE returns 403 when user lacks GRN_WRITE")
    void deleteDraft_readOnlyAuthority_returns403() throws Exception {
        mockMvc.perform(delete("/api/v1/goods-receipts/{id}", DRAFT_ID)
                        .with(jwt().authorities(new SimpleGrantedAuthority("GRN_READ"))))
                .andExpect(status().isForbidden());
    }
}
