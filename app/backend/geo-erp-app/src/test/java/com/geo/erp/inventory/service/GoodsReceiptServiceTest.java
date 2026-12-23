package com.geo.erp.inventory.service;

import com.geo.common.api.exception.GeoBusinessException;
import com.geo.common.api.exception.GeoErrorCode;
import com.geo.common.api.security.GeoSecurityContext;
import com.geo.common.api.web.PageResponse;
import com.geo.erp.inventory.dto.request.GoodsReceiptSearchCriteria;
import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;
import com.geo.erp.inventory.entity.GoodsReceiptEntity;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import com.geo.erp.inventory.fixture.GoodsReceiptTestDataBuilder;
import com.geo.erp.inventory.mapper.GoodsReceiptMapper;
import com.geo.erp.inventory.repository.GoodsReceiptRepository;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.KpiProjection;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.SummaryRowProjection;
import com.geo.erp.inventory.service.impl.GoodsReceiptServiceImpl;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mapstruct.factory.Mappers;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class GoodsReceiptServiceTest {

    @Mock
    private GoodsReceiptRepository goodsReceiptRepository;

    @Spy
    private GoodsReceiptMapper goodsReceiptMapper = Mappers.getMapper(GoodsReceiptMapper.class);

    @InjectMocks
    private GoodsReceiptServiceImpl service;

    @Test
    @DisplayName("[REQ-GRN-001] Trims keyword, escapes SQL wildcards, and maps active page response")
    void search_escapesWildcardsAndReturnsPage() {
        UUID id = UUID.randomUUID();
        UUID supplierId = UUID.randomUUID();
        UUID warehouseId = UUID.randomUUID();
        SummaryRowProjection row = mock(SummaryRowProjection.class);
        when(row.getId()).thenReturn(id);
        when(row.getGrnNumber()).thenReturn("GRN-202612-0001");
        when(row.getSupplierId()).thenReturn(supplierId);
        when(row.getSupplierName()).thenReturn("Acme Supply");
        when(row.getWarehouseId()).thenReturn(warehouseId);
        when(row.getWarehouseName()).thenReturn("Kho HCM");
        when(row.getReceiptDate()).thenReturn(LocalDate.of(2026, 12, 22));
        when(row.getTotalAmount()).thenReturn(new BigDecimal("12500000.55"));
        when(row.getItemCount()).thenReturn(2);
        when(row.getStatus()).thenReturn("DRAFT");
        when(row.getVersion()).thenReturn(1L);
        when(row.getCreatedBy()).thenReturn("user-01");
        when(row.getCreatedAt()).thenReturn(Instant.parse("2026-12-22T01:00:00Z"));

        Page<SummaryRowProjection> springPage = new PageImpl<>(List.of(row));
        when(goodsReceiptRepository.searchActiveSummaries(
                eq("%100\\%\\_test\\\\x%"),
                eq("DRAFT"),
                eq(supplierId),
                eq(warehouseId),
                eq(LocalDate.of(2026, 12, 1)),
                eq(null),
                any(Pageable.class)
        )).thenReturn(springPage);

        GoodsReceiptSearchCriteria criteria = new GoodsReceiptSearchCriteria(
                "  100%_test\\x  ",
                GoodsReceiptStatus.DRAFT,
                supplierId,
                warehouseId,
                LocalDate.of(2026, 12, 1),
                null
        );

        PageResponse<GoodsReceiptSummaryResponse> response = service.search(criteria, 0, 20);

        assertThat(response.totalElements()).isEqualTo(1L);
        assertThat(response.items().getFirst().totalAmount()).isEqualByComparingTo(new BigDecimal("12500000.55"));
        assertThat(response.items().getFirst().status()).isEqualTo(GoodsReceiptStatus.DRAFT);
    }

    @Test
    @DisplayName("[REQ-GRN-001] Rejects fromDate after toDate with VALIDATION_FAILED (GEO-400)")
    void search_invalidDateRange_throwsValidationFailed() {
        GoodsReceiptSearchCriteria criteria = new GoodsReceiptSearchCriteria(
                null, null, null, null, LocalDate.of(2026, 12, 22), LocalDate.of(2026, 12, 1)
        );

        assertThatThrownBy(() -> service.search(criteria, 0, 20))
                .isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.VALIDATION_FAILED);
        verify(goodsReceiptRepository, never()).searchActiveSummaries(any(), any(), any(), any(), any(), any(), any());
    }

    @Test
    @DisplayName("[REQ-GRN-001] Rejects size > 100 and page < 0 with VALIDATION_FAILED (GEO-400)")
    void search_invalidPagination_throwsValidationFailed() {
        assertThatThrownBy(() -> service.search(null, -1, 20))
                .isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.VALIDATION_FAILED);
        assertThatThrownBy(() -> service.search(null, 0, 101))
                .isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.VALIDATION_FAILED);
    }

    @Test
    @DisplayName("[REQ-GRN-001] Treats blank keyword as null and rejects keyword > 100 chars")
    void search_blankAndTooLongKeyword() {
        when(goodsReceiptRepository.searchActiveSummaries(
                eq(null), eq(null), eq(null), eq(null), eq(null), eq(null), any(Pageable.class)
        )).thenReturn(Page.empty());

        PageResponse<GoodsReceiptSummaryResponse> emptyResp = service.search(
                new GoodsReceiptSearchCriteria("   ", null, null, null, null, null), 0, 20
        );
        assertThat(emptyResp.items()).isEmpty();

        String tooLong = "a".repeat(101);
        assertThatThrownBy(() -> service.search(
                new GoodsReceiptSearchCriteria(tooLong, null, null, null, null, null), 0, 20
        )).isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.VALIDATION_FAILED);
    }

    @Test
    @DisplayName("[REQ-GRN-002] Returns KPI counts and confirmedValueThisMonth rounded HALF_UP to scale 2")
    void getSummary_returnsScaledUtcKpi() {
        KpiProjection projection = mock(KpiProjection.class);
        when(projection.getTotalCount()).thenReturn(5L);
        when(projection.getDraftCount()).thenReturn(1L);
        when(projection.getConfirmedCount()).thenReturn(3L);
        when(projection.getCancelledCount()).thenReturn(1L);
        when(projection.getConfirmedValueThisMonth()).thenReturn(new BigDecimal("20700001.005"));

        ArgumentCaptor<Instant> startCaptor = ArgumentCaptor.forClass(Instant.class);
        ArgumentCaptor<Instant> endCaptor = ArgumentCaptor.forClass(Instant.class);
        when(goodsReceiptRepository.fetchActiveKpiSummary(startCaptor.capture(), endCaptor.capture()))
                .thenReturn(projection);

        GoodsReceiptKpiResponse response = service.getSummary();

        assertThat(response.totalCount()).isEqualTo(5L);
        assertThat(response.draftCount()).isEqualTo(1L);
        assertThat(response.confirmedCount()).isEqualTo(3L);
        assertThat(response.cancelledCount()).isEqualTo(1L);
        assertThat(response.confirmedValueThisMonth()).isEqualTo(new BigDecimal("20700001.01"));
        assertThat(startCaptor.getValue()).isBefore(endCaptor.getValue());
    }

    @Test
    @DisplayName("[REQ-GRN-003] Soft-deletes DRAFT receipt with current user id")
    void deleteDraft_validDraft_marksDeleted() {
        GoodsReceiptEntity draft = GoodsReceiptTestDataBuilder.aDraftGoodsReceipt().build();
        when(goodsReceiptRepository.findById(draft.getId())).thenReturn(Optional.of(draft));

        try (MockedStatic<GeoSecurityContext> security = mockStatic(GeoSecurityContext.class)) {
            security.when(GeoSecurityContext::currentUserId).thenReturn("actor-write-01");
            service.deleteDraft(draft.getId());
        }

        assertThat(draft.getDeletedAt()).isNotNull();
        assertThat(draft.getUpdatedBy()).isEqualTo("actor-write-01");
        verify(goodsReceiptRepository).save(draft);
    }

    @Test
    @DisplayName("[REQ-GRN-003] Rejects deleting CONFIRMED or CANCELLED receipt with INVALID_STATE_TRANSITION (422)")
    void deleteDraft_nonDraft_throwsUnprocessableEntity() {
        GoodsReceiptEntity confirmed = GoodsReceiptTestDataBuilder.aConfirmedGoodsReceipt().build();
        when(goodsReceiptRepository.findById(confirmed.getId())).thenReturn(Optional.of(confirmed));

        assertThatThrownBy(() -> service.deleteDraft(confirmed.getId()))
                .isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.INVALID_STATE_TRANSITION);
        verify(goodsReceiptRepository, never()).save(any());
    }

    @Test
    @DisplayName("[REQ-GRN-003] Throws RESOURCE_NOT_FOUND (404) when receipt does not exist")
    void deleteDraft_notFound_throwsNotFound() {
        UUID missingId = UUID.randomUUID();
        when(goodsReceiptRepository.findById(missingId)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.deleteDraft(missingId))
                .isInstanceOf(GeoBusinessException.class)
                .hasFieldOrPropertyWithValue("errorCode", GeoErrorCode.RESOURCE_NOT_FOUND);
        verify(goodsReceiptRepository, never()).save(any());
    }
}
