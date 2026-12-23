package com.geo.erp.inventory.dto.request;

import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import jakarta.validation.constraints.Size;

import java.time.LocalDate;
import java.util.UUID;

public record GoodsReceiptSearchCriteria(
        @Size(max = 100) String keyword,
        GoodsReceiptStatus status,
        UUID supplierId,
        UUID warehouseId,
        LocalDate fromDate,
        LocalDate toDate
) {
}
