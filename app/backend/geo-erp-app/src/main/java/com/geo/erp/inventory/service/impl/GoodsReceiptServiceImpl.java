package com.geo.erp.inventory.service.impl;

import com.geo.common.api.audit.GeoAuditLog;
import com.geo.common.api.exception.GeoBusinessException;
import com.geo.common.api.exception.GeoErrorCode;
import com.geo.common.api.security.GeoSecurityContext;
import com.geo.common.api.web.PageResponse;
import com.geo.erp.inventory.dto.request.GoodsReceiptSearchCriteria;
import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;
import com.geo.erp.inventory.entity.GoodsReceiptEntity;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import com.geo.erp.inventory.mapper.GoodsReceiptMapper;
import com.geo.erp.inventory.repository.GoodsReceiptRepository;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.KpiProjection;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.SummaryRowProjection;
import com.geo.erp.inventory.service.GoodsReceiptService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class GoodsReceiptServiceImpl implements GoodsReceiptService {

    private static final int MAX_KEYWORD_LENGTH = 100;
    private static final int MAX_PAGE_SIZE = 100;

    private final GoodsReceiptRepository goodsReceiptRepository;
    private final GoodsReceiptMapper goodsReceiptMapper;

    // @req(REQ-GRN-001)
    @Override
    public PageResponse<GoodsReceiptSummaryResponse> search(GoodsReceiptSearchCriteria criteria, int page, int size) {
        validatePagination(page, size);
        validateDateRange(criteria);
        String likeKeyword = normalizeAndEscapeKeyword(criteria == null ? null : criteria.keyword());
        String statusValue = criteria == null || criteria.status() == null ? null : criteria.status().name();
        Pageable pageable = PageRequest.of(page, size);

        Page<SummaryRowProjection> result = goodsReceiptRepository.searchActiveSummaries(
                likeKeyword,
                statusValue,
                criteria == null ? null : criteria.supplierId(),
                criteria == null ? null : criteria.warehouseId(),
                criteria == null ? null : criteria.fromDate(),
                criteria == null ? null : criteria.toDate(),
                pageable
        );
        return PageResponse.from(result.map(goodsReceiptMapper::toSummaryResponse));
    }

    // @req(REQ-GRN-002)
    @Override
    public GoodsReceiptKpiResponse getSummary() {
        YearMonth currentUtcMonth = YearMonth.from(Instant.now().atOffset(ZoneOffset.UTC));
        Instant monthStart = currentUtcMonth.atDay(1).atStartOfDay(ZoneOffset.UTC).toInstant();
        Instant nextMonthStart = currentUtcMonth.plusMonths(1).atDay(1).atStartOfDay(ZoneOffset.UTC).toInstant();
        KpiProjection projection = goodsReceiptRepository.fetchActiveKpiSummary(monthStart, nextMonthStart);
        return goodsReceiptMapper.toKpiResponse(projection);
    }

    // @req(REQ-GRN-003)
    @Override
    @Transactional
    @GeoAuditLog(action = "GRN_DELETE_DRAFT", resource = "GoodsReceipt")
    public void deleteDraft(UUID id) {
        GoodsReceiptEntity entity = goodsReceiptRepository.findById(id)
                .orElseThrow(() -> new GeoBusinessException(GeoErrorCode.RESOURCE_NOT_FOUND, "GoodsReceipt", id));
        if (entity.getStatus() != GoodsReceiptStatus.DRAFT) {
            throw new GeoBusinessException(
                    GeoErrorCode.INVALID_STATE_TRANSITION,
                    "GoodsReceipt",
                    entity.getStatus(),
                    "DELETED"
            );
        }
        String actorId = GeoSecurityContext.currentUserId();
        entity.markDeleted(actorId);
        goodsReceiptRepository.save(entity);
        log.info("Soft-deleted draft goods receipt id={} grnNumber={} actor={}",
                entity.getId(), entity.getGrnNumber(), actorId);
    }

    private void validatePagination(int page, int size) {
        if (page < 0 || size < 1 || size > MAX_PAGE_SIZE) {
            throw new GeoBusinessException(
                    GeoErrorCode.VALIDATION_FAILED,
                    "Pagination must satisfy page >= 0 and 1 <= size <= " + MAX_PAGE_SIZE
            );
        }
    }

    private void validateDateRange(GoodsReceiptSearchCriteria criteria) {
        if (criteria == null) {
            return;
        }
        if (criteria.fromDate() != null && criteria.toDate() != null
                && criteria.fromDate().isAfter(criteria.toDate())) {
            throw new GeoBusinessException(
                    GeoErrorCode.VALIDATION_FAILED,
                    "fromDate must not be after toDate"
            );
        }
    }

    private String normalizeAndEscapeKeyword(String rawKeyword) {
        if (rawKeyword == null) {
            return null;
        }
        String trimmed = rawKeyword.trim();
        if (trimmed.isEmpty()) {
            return null;
        }
        if (trimmed.length() > MAX_KEYWORD_LENGTH) {
            throw new GeoBusinessException(
                    GeoErrorCode.VALIDATION_FAILED,
                    "keyword length must not exceed " + MAX_KEYWORD_LENGTH
            );
        }
        String escaped = trimmed
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_");
        return "%" + escaped + "%";
    }
}
