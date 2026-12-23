package com.geo.erp.inventory.service;

import com.geo.common.api.web.PageResponse;
import com.geo.erp.inventory.dto.request.GoodsReceiptSearchCriteria;
import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;

import java.util.UUID;

public interface GoodsReceiptService {

    // @req(REQ-GRN-001)
    PageResponse<GoodsReceiptSummaryResponse> search(GoodsReceiptSearchCriteria criteria, int page, int size);

    // @req(REQ-GRN-002)
    GoodsReceiptKpiResponse getSummary();

    // @req(REQ-GRN-003)
    void deleteDraft(UUID id);
}
