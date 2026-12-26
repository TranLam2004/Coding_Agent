package com.geo.erp.inventory.mapper;

import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import com.geo.erp.inventory.repository.GoodsReceiptRepository;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import javax.annotation.processing.Generated;
import org.springframework.stereotype.Component;

@Generated(
    value = "org.mapstruct.ap.MappingProcessor",
    date = "2026-12-26T20:27:20+0700",
    comments = "version: 1.6.2, compiler: Eclipse JDT (IDE) 3.47.100.v20261201-0841, environment: Java 25.0.5.1 (Eclipse Adoptium)"
)
@Component
public class GoodsReceiptMapperImpl implements GoodsReceiptMapper {

    @Override
    public GoodsReceiptSummaryResponse toSummaryResponse(GoodsReceiptRepository.SummaryRowProjection row) {
        if ( row == null ) {
            return null;
        }

        UUID id = null;
        String grnNumber = null;
        String referenceDocNo = null;
        UUID supplierId = null;
        String supplierName = null;
        UUID warehouseId = null;
        String warehouseName = null;
        LocalDate receiptDate = null;
        String createdBy = null;
        Instant createdAt = null;

        id = row.getId();
        grnNumber = row.getGrnNumber();
        referenceDocNo = row.getReferenceDocNo();
        supplierId = row.getSupplierId();
        supplierName = row.getSupplierName();
        warehouseId = row.getWarehouseId();
        warehouseName = row.getWarehouseName();
        receiptDate = row.getReceiptDate();
        createdBy = row.getCreatedBy();
        createdAt = row.getCreatedAt();

        BigDecimal totalAmount = scaleMoney(row.getTotalAmount());
        int itemCount = row.getItemCount() == null ? 0 : row.getItemCount();
        GoodsReceiptStatus status = toStatus(row.getStatus());
        long version = row.getVersion() == null ? 0L : row.getVersion();

        GoodsReceiptSummaryResponse goodsReceiptSummaryResponse = new GoodsReceiptSummaryResponse( id, grnNumber, referenceDocNo, supplierId, supplierName, warehouseId, warehouseName, receiptDate, totalAmount, itemCount, status, version, createdBy, createdAt );

        return goodsReceiptSummaryResponse;
    }

    @Override
    public GoodsReceiptKpiResponse toKpiResponse(GoodsReceiptRepository.KpiProjection projection) {
        if ( projection == null ) {
            return null;
        }

        long totalCount = 0L;
        long draftCount = 0L;
        long confirmedCount = 0L;
        long cancelledCount = 0L;

        totalCount = projection.getTotalCount();
        draftCount = projection.getDraftCount();
        confirmedCount = projection.getConfirmedCount();
        cancelledCount = projection.getCancelledCount();

        BigDecimal confirmedValueThisMonth = scaleMoney(projection.getConfirmedValueThisMonth());

        GoodsReceiptKpiResponse goodsReceiptKpiResponse = new GoodsReceiptKpiResponse( totalCount, draftCount, confirmedCount, cancelledCount, confirmedValueThisMonth );

        return goodsReceiptKpiResponse;
    }
}
