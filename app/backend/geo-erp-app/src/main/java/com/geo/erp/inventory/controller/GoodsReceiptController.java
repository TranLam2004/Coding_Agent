package com.geo.erp.inventory.controller;

import com.geo.common.api.web.ApiResponse;
import com.geo.common.api.web.PageResponse;
import com.geo.erp.inventory.dto.request.GoodsReceiptSearchCriteria;
import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import com.geo.erp.inventory.service.GoodsReceiptService;
import lombok.RequiredArgsConstructor;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDate;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/goods-receipts")
@RequiredArgsConstructor
public class GoodsReceiptController {

    private final GoodsReceiptService goodsReceiptService;

    // @req(REQ-GRN-001)
    @GetMapping
    @PreAuthorize("hasAuthority('GRN_READ')")
    public ApiResponse<PageResponse<GoodsReceiptSummaryResponse>> search(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) GoodsReceiptStatus status,
            @RequestParam(required = false) UUID supplierId,
            @RequestParam(required = false) UUID warehouseId,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fromDate,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate toDate,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        GoodsReceiptSearchCriteria criteria = new GoodsReceiptSearchCriteria(
                keyword, status, supplierId, warehouseId, fromDate, toDate
        );
        return ApiResponse.success(goodsReceiptService.search(criteria, page, size));
    }

    // @req(REQ-GRN-002)
    @GetMapping("/summary")
    @PreAuthorize("hasAuthority('GRN_READ')")
    public ApiResponse<GoodsReceiptKpiResponse> getSummary() {
        return ApiResponse.success(goodsReceiptService.getSummary());
    }

    // @req(REQ-GRN-003)
    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @PreAuthorize("hasAuthority('GRN_WRITE')")
    public void deleteDraft(@PathVariable UUID id) {
        goodsReceiptService.deleteDraft(id);
    }
}
