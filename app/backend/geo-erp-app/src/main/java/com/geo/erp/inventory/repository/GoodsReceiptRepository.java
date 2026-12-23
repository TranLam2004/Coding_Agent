package com.geo.erp.inventory.repository;

import com.geo.erp.inventory.entity.GoodsReceiptEntity;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public interface GoodsReceiptRepository extends JpaRepository<GoodsReceiptEntity, UUID> {

    interface SummaryRowProjection {
        UUID getId();

        String getGrnNumber();

        String getReferenceDocNo();

        UUID getSupplierId();

        String getSupplierName();

        UUID getWarehouseId();

        String getWarehouseName();

        LocalDate getReceiptDate();

        BigDecimal getTotalAmount();

        Integer getItemCount();

        String getStatus();

        Long getVersion();

        String getCreatedBy();

        Instant getCreatedAt();
    }

    interface KpiProjection {
        long getTotalCount();

        long getDraftCount();

        long getConfirmedCount();

        long getCancelledCount();

        BigDecimal getConfirmedValueThisMonth();
    }

    @Query(
            value = """
                    SELECT g.id AS id,
                           g.grn_number AS grnNumber,
                           g.reference_doc_no AS referenceDocNo,
                           g.supplier_id AS supplierId,
                           c.name AS supplierName,
                           g.warehouse_id AS warehouseId,
                           w.name AS warehouseName,
                           g.receipt_date AS receiptDate,
                           g.total_amount AS totalAmount,
                           COALESCE(cnt.item_count, 0) AS itemCount,
                           g.status AS status,
                           g.version AS version,
                           g.created_by AS createdBy,
                           g.created_at AS createdAt
                    FROM goods_receipts g
                    JOIN customers c ON c.id = g.supplier_id
                    JOIN warehouses w ON w.id = g.warehouse_id
                    LEFT JOIN (
                        SELECT goods_receipt_id, COUNT(*)::int AS item_count
                        FROM goods_receipt_items
                        WHERE deleted_at IS NULL
                        GROUP BY goods_receipt_id
                    ) cnt ON cnt.goods_receipt_id = g.id
                    WHERE g.deleted_at IS NULL
                      AND (:keyword IS NULL OR
                           LOWER(g.grn_number) LIKE LOWER(:keyword) ESCAPE '\\' OR
                           LOWER(COALESCE(g.reference_doc_no, '')) LIKE LOWER(:keyword) ESCAPE '\\' OR
                           LOWER(c.name) LIKE LOWER(:keyword) ESCAPE '\\')
                      AND (:status IS NULL OR g.status = :status)
                      AND (:supplierId IS NULL OR g.supplier_id = :supplierId)
                      AND (:warehouseId IS NULL OR g.warehouse_id = :warehouseId)
                      AND (:fromDate IS NULL OR g.receipt_date >= :fromDate)
                      AND (:toDate IS NULL OR g.receipt_date <= :toDate)
                    ORDER BY g.created_at DESC
                    """,
            countQuery = """
                    SELECT COUNT(*)
                    FROM goods_receipts g
                    JOIN customers c ON c.id = g.supplier_id
                    WHERE g.deleted_at IS NULL
                      AND (:keyword IS NULL OR
                           LOWER(g.grn_number) LIKE LOWER(:keyword) ESCAPE '\\' OR
                           LOWER(COALESCE(g.reference_doc_no, '')) LIKE LOWER(:keyword) ESCAPE '\\' OR
                           LOWER(c.name) LIKE LOWER(:keyword) ESCAPE '\\')
                      AND (:status IS NULL OR g.status = :status)
                      AND (:supplierId IS NULL OR g.supplier_id = :supplierId)
                      AND (:warehouseId IS NULL OR g.warehouse_id = :warehouseId)
                      AND (:fromDate IS NULL OR g.receipt_date >= :fromDate)
                      AND (:toDate IS NULL OR g.receipt_date <= :toDate)
                    """,
            nativeQuery = true
    )
    Page<SummaryRowProjection> searchActiveSummaries(
            @Param("keyword") String keyword,
            @Param("status") String status,
            @Param("supplierId") UUID supplierId,
            @Param("warehouseId") UUID warehouseId,
            @Param("fromDate") LocalDate fromDate,
            @Param("toDate") LocalDate toDate,
            Pageable pageable
    );

    @Query(
            value = """
                    SELECT COUNT(*) AS totalCount,
                           COUNT(*) FILTER (WHERE g.status = 'DRAFT') AS draftCount,
                           COUNT(*) FILTER (WHERE g.status = 'CONFIRMED') AS confirmedCount,
                           COUNT(*) FILTER (WHERE g.status = 'CANCELLED') AS cancelledCount,
                           COALESCE(SUM(g.total_amount) FILTER (
                               WHERE g.status = 'CONFIRMED'
                                 AND g.confirmed_at >= :monthStart
                                 AND g.confirmed_at < :nextMonthStart
                           ), 0.00) AS confirmedValueThisMonth
                    FROM goods_receipts g
                    WHERE g.deleted_at IS NULL
                    """,
            nativeQuery = true
    )
    KpiProjection fetchActiveKpiSummary(
            @Param("monthStart") Instant monthStart,
            @Param("nextMonthStart") Instant nextMonthStart
    );
}
