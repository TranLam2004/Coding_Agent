package com.geo.erp.inventory.entity;

import com.geo.common.api.persistence.BaseAuditableEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.SQLRestriction;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.UUID;

@Entity
@Table(name = "goods_receipt_items")
@SQLRestriction("deleted_at IS NULL")
@Getter
@Setter
@NoArgsConstructor
public class GoodsReceiptItemEntity extends BaseAuditableEntity {

    @Column(name = "goods_receipt_id", nullable = false)
    private UUID goodsReceiptId;

    @Column(name = "product_id", nullable = false)
    private UUID productId;

    @Column(name = "ordered_qty", nullable = false, precision = 15, scale = 3)
    private BigDecimal orderedQty;

    @Column(name = "received_qty", nullable = false, precision = 15, scale = 3)
    private BigDecimal receivedQty;

    @Column(name = "rejected_qty", nullable = false, precision = 15, scale = 3)
    private BigDecimal rejectedQty = BigDecimal.ZERO;

    @Column(name = "unit_price", nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "line_total", nullable = false, precision = 18, scale = 2)
    private BigDecimal lineTotal;

    @Column(name = "lot_number", length = 64)
    private String lotNumber;

    @Column(name = "expiry_date")
    private LocalDate expiryDate;
}
