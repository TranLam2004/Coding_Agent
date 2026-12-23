package com.geo.erp.inventory.fixture;

import com.geo.erp.inventory.entity.GoodsReceiptEntity;
import com.geo.erp.inventory.enums.GoodsReceiptStatus;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Deterministic fluent Test Data Builder for GoodsReceiptEntity (SCR-GRN-001).
 * Uses AtomicInteger + short UUID suffix to prevent partial unique index collisions in parallel tests.
 */
public final class GoodsReceiptTestDataBuilder {

    private static final AtomicInteger SEQ = new AtomicInteger(1000);

    private UUID id = UUID.randomUUID();
    private String grnNumber = "GRN-202612-" + SEQ.incrementAndGet() + "-"
            + UUID.randomUUID().toString().substring(0, 6);
    private String referenceDocNo = "PO-202612-" + SEQ.get();
    private UUID supplierId = UUID.fromString("11111111-1111-1111-1111-111111111101");
    private UUID warehouseId = UUID.fromString("22222222-2222-2222-2222-222222222201");
    private LocalDate receiptDate = LocalDate.of(2026, 12, 22);
    private GoodsReceiptStatus status = GoodsReceiptStatus.DRAFT;
    private BigDecimal totalAmount = new BigDecimal("12500000.55");
    private String note = "Synthetic goods receipt fixture";
    private String cancelReason = null;
    private String confirmedBy = null;
    private Instant confirmedAt = null;
    private Long version = 0L;
    private Instant createdAt = Instant.parse("2026-12-22T01:00:00Z");
    private String createdBy = "warehouse-test-01";
    private Instant updatedAt = Instant.parse("2026-12-22T01:00:00Z");
    private String updatedBy = "warehouse-test-01";
    private Instant deletedAt = null;

    private GoodsReceiptTestDataBuilder() {
    }

    public static GoodsReceiptTestDataBuilder aDraftGoodsReceipt() {
        return new GoodsReceiptTestDataBuilder()
                .withStatus(GoodsReceiptStatus.DRAFT);
    }

    public static GoodsReceiptTestDataBuilder aConfirmedGoodsReceipt() {
        return new GoodsReceiptTestDataBuilder()
                .withStatus(GoodsReceiptStatus.CONFIRMED)
                .withConfirmedBy("manager-test-01")
                .withConfirmedAt(Instant.parse("2026-12-22T02:00:00Z"));
    }

    public static GoodsReceiptTestDataBuilder aCancelledGoodsReceipt() {
        return new GoodsReceiptTestDataBuilder()
                .withStatus(GoodsReceiptStatus.CANCELLED)
                .withCancelReason("Synthetic supplier cancellation");
    }

    public static GoodsReceiptTestDataBuilder aSoftDeletedGoodsReceipt() {
        return new GoodsReceiptTestDataBuilder()
                .withStatus(GoodsReceiptStatus.DRAFT)
                .withDeletedAt(Instant.parse("2026-12-22T03:00:00Z"));
    }

    public GoodsReceiptTestDataBuilder withId(UUID id) {
        this.id = id;
        return this;
    }

    public GoodsReceiptTestDataBuilder withGrnNumber(String grnNumber) {
        this.grnNumber = grnNumber;
        return this;
    }

    public GoodsReceiptTestDataBuilder withReferenceDocNo(String referenceDocNo) {
        this.referenceDocNo = referenceDocNo;
        return this;
    }

    public GoodsReceiptTestDataBuilder withSupplierId(UUID supplierId) {
        this.supplierId = supplierId;
        return this;
    }

    public GoodsReceiptTestDataBuilder withWarehouseId(UUID warehouseId) {
        this.warehouseId = warehouseId;
        return this;
    }

    public GoodsReceiptTestDataBuilder withReceiptDate(LocalDate receiptDate) {
        this.receiptDate = receiptDate;
        return this;
    }

    public GoodsReceiptTestDataBuilder withStatus(GoodsReceiptStatus status) {
        this.status = status;
        return this;
    }

    public GoodsReceiptTestDataBuilder withTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
        return this;
    }

    public GoodsReceiptTestDataBuilder withNote(String note) {
        this.note = note;
        return this;
    }

    public GoodsReceiptTestDataBuilder withCancelReason(String cancelReason) {
        this.cancelReason = cancelReason;
        return this;
    }

    public GoodsReceiptTestDataBuilder withConfirmedBy(String confirmedBy) {
        this.confirmedBy = confirmedBy;
        return this;
    }

    public GoodsReceiptTestDataBuilder withConfirmedAt(Instant confirmedAt) {
        this.confirmedAt = confirmedAt;
        return this;
    }

    public GoodsReceiptTestDataBuilder withVersion(Long version) {
        this.version = version;
        return this;
    }

    public GoodsReceiptTestDataBuilder withCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
        return this;
    }

    public GoodsReceiptTestDataBuilder withCreatedBy(String createdBy) {
        this.createdBy = createdBy;
        return this;
    }

    public GoodsReceiptTestDataBuilder withUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
        return this;
    }

    public GoodsReceiptTestDataBuilder withUpdatedBy(String updatedBy) {
        this.updatedBy = updatedBy;
        return this;
    }

    public GoodsReceiptTestDataBuilder withDeletedAt(Instant deletedAt) {
        this.deletedAt = deletedAt;
        return this;
    }

    public GoodsReceiptEntity build() {
        GoodsReceiptEntity entity = new GoodsReceiptEntity();
        entity.setId(id);
        entity.setGrnNumber(grnNumber);
        entity.setReferenceDocNo(referenceDocNo);
        entity.setSupplierId(supplierId);
        entity.setWarehouseId(warehouseId);
        entity.setReceiptDate(receiptDate);
        entity.setStatus(status);
        entity.setTotalAmount(totalAmount);
        entity.setNote(note);
        entity.setCancelReason(cancelReason);
        entity.setConfirmedBy(confirmedBy);
        entity.setConfirmedAt(confirmedAt);
        entity.setVersion(version);
        entity.setCreatedAt(createdAt);
        entity.setCreatedBy(createdBy);
        entity.setUpdatedAt(updatedAt);
        entity.setUpdatedBy(updatedBy);
        entity.setDeletedAt(deletedAt);
        return entity;
    }
}
