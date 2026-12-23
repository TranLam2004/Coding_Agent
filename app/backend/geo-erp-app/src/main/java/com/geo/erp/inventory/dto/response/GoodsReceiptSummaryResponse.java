package com.geo.erp.inventory.dto.response;

import com.geo.erp.inventory.enums.GoodsReceiptStatus;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record GoodsReceiptSummaryResponse(
        UUID id,
        String grnNumber,
        String referenceDocNo,
        UUID supplierId,
        String supplierName,
        UUID warehouseId,
        String warehouseName,
        LocalDate receiptDate,
        BigDecimal totalAmount,
        int itemCount,
        GoodsReceiptStatus status,
        long version,
        String createdBy,
        Instant createdAt
) {
}
