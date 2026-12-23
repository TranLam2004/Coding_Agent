package com.geo.erp.inventory.repository;

import com.geo.erp.inventory.entity.GoodsReceiptItemEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.UUID;

public interface GoodsReceiptItemRepository extends JpaRepository<GoodsReceiptItemEntity, UUID> {

    @Query("""
            SELECT i FROM GoodsReceiptItemEntity i
            JOIN GoodsReceiptEntity g ON g.id = i.goodsReceiptId
            WHERE i.goodsReceiptId = :goodsReceiptId
              AND g.deletedAt IS NULL
            """)
    List<GoodsReceiptItemEntity> findActiveItemsByReceiptId(@Param("goodsReceiptId") UUID goodsReceiptId);
}
