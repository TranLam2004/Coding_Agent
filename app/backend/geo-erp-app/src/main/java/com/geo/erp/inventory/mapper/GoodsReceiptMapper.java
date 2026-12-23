package com.geo.erp.inventory.mapper;

import com.geo.erp.inventory.dto.response.GoodsReceiptKpiResponse;
import com.geo.erp.inventory.dto.response.GoodsReceiptSummaryResponse;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.KpiProjection;
import com.geo.erp.inventory.repository.GoodsReceiptRepository.SummaryRowProjection;
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

import java.math.BigDecimal;
import java.math.RoundingMode;

@Mapper(componentModel = "spring", unmappedTargetPolicy = ReportingPolicy.ERROR)
public interface GoodsReceiptMapper {

    @Mapping(target = "totalAmount", expression = "java(scaleMoney(row.getTotalAmount()))")
    @Mapping(target = "itemCount", expression = "java(row.getItemCount() == null ? 0 : row.getItemCount())")
    @Mapping(target = "status", expression = "java(toStatus(row.getStatus()))")
    @Mapping(target = "version", expression = "java(row.getVersion() == null ? 0L : row.getVersion())")
    GoodsReceiptSummaryResponse toSummaryResponse(SummaryRowProjection row);

    @Mapping(
            target = "confirmedValueThisMonth",
            expression = "java(scaleMoney(projection.getConfirmedValueThisMonth()))"
    )
    GoodsReceiptKpiResponse toKpiResponse(KpiProjection projection);

    default BigDecimal scaleMoney(BigDecimal value) {
        if (value == null) {
            return BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        }
        return value.setScale(2, RoundingMode.HALF_UP);
    }

    default GoodsReceiptStatus toStatus(String status) {
        return status == null ? GoodsReceiptStatus.DRAFT : GoodsReceiptStatus.valueOf(status);
    }
}
