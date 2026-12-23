package com.geo.erp.inventory.dto.response;

import java.math.BigDecimal;

public record GoodsReceiptKpiResponse(
        long totalCount,
        long draftCount,
        long confirmedCount,
        long cancelledCount,
        BigDecimal confirmedValueThisMonth
) {
}
