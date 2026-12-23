# Expand / Contract & Safe Brownfield Migration Playbook

> **On-demand reference for `gate2-planner` (and `db-migration-generator`).** Nạp mỗi khi task cần đổi tên cột, xóa cột/bảng, đổi kiểu dữ liệu, gỡ API cũ, hoặc thay thế một service đang chạy trên production.

## 1. Vì sao cấm sửa Schema / API tại chỗ?
Trong rolling deployment trên Spring Boot + PostgreSQL, phiên bản code cũ (**v1**) và code mới (**v2**) **luôn chạy song song** trong một khoảng thời gian. Nếu đổi tên cột `name → full_name` hoặc `DROP COLUMN` trong cùng 1 đợt release:
- Code **v1** vẫn `SELECT name` → lỗi SQL `column "name" does not exist` (outage ngay lập tức!).
- Dữ liệu DB là thứ **không thể rollback** chỉ bằng cách revert container.

## 2. Quy Trình 5 Pha Expand → Contract (PostgreSQL 16 + Flyway)

```text
[1. EXPAND]  ──→  [2. DUAL-WRITE]  ──→  [3. BACKFILL]  ──→  [4. SWITCH READS]  ──→  [5. CONTRACT]
Thêm cột mới      App ghi cả cũ+mới    Cập nhật theo lô     Đọc từ cột mới,        Dừng ghi cũ, sau đó
(nullable)        trên mọi INSERT/UPD   nhỏ (tránh lock)    vẫn ghi cả 2 cột       DROP cột cũ ở MR riêng
```

### Ví dụ thực tế: Đổi tên cột `note` → `remarks` trên `orders`
1. **Release 1 — Expand:** Flyway `ALTER TABLE orders ADD COLUMN remarks TEXT;` (nullable, không default volatile → metadata-only trong PG 11+, không lock dài).
2. **Release 2 — Dual-Write:** Spring Boot `OrderEntity` giữ cả `note` & `remarks`; Service ghi cả hai khi tạo/sửa.
3. **Release 3 — Backfill (ngoài hot path):** Script/batch job cập nhật `WHERE remarks IS NULL` theo lô `1,000–5,000` dòng mỗi transaction, có nghỉ ngắn giữa các lô để tránh phình WAL & autovacuum.
4. **Release 4 — Switch Reads + Bake:** Chuyển DTO/Repository sang đọc `remarks` (fallback `COALESCE(remarks, note)` nếu cần), giữ dual-write để có thể rollback code tức thì.
5. **Release 5 — Contract (MR/deploy riêng sau khi 0 consumer đọc `note`):** Dừng ghi `note`, xác minh bằng `LamT1CodeMapEngine.find_referencing_symbols` & query log, sau đó mới tạo migration `DROP COLUMN note` (có phê duyệt DBA + `-- lamt1-allow-destructive`).

## 3. Các Mẫu Di Chuyển Hệ Thống Cũ (API / Service)
- **Strangler Pattern:** Chạy song song implementation mới và cũ, điều hướng dần traffic (`0% → 10% → 50% → 100%`) rồi mới gỡ bản cũ.
- **Adapter Pattern:** Giữ interface cũ ủy quyền sang service mới để caller không bị đứt gãy trong thời gian chuyển đổi.
- **Feature Flag Cutover:** Tách rời thời điểm deploy code với thời điểm bật tính năng mới để rollback trong vài giây không cần redeploy.

## 4. Quy tắc Bắt Buộc Cho Migration Đa Pha
- **Additive trước, Destructive sau cùng & tách riêng 1 deploy.**
- **Every migration has a rollback plan:** Luôn ghi `-- ROLLBACK PLAN:` và kiểm chứng phương án đảo ngược.
- **Không gắn ràng buộc khóa nặng trong 1 lần:** `ADD CONSTRAINT ... NOT VALID` tách riêng khỏi `VALIDATE CONSTRAINT` ở migration sau; `CREATE INDEX CONCURRENTLY` tách riêng file có `.conf` `executeInTransaction=false`.
- **OpenAPI Deprecation:** Giữ endpoint/field cũ gắn `deprecated: true` đủ chu kỳ chuyển đổi trước khi xóa (`LamT1ContractEngine` phát hiện breaking change đối nghịch Request vs Response).

## 5. Red Flags & Anti-Rationalization
| Ngụy biện hay gặp | Thực tế bắt buộc |
| --- | --- |
| *"Đổi tên cột chỉ 1 dòng SQL cho nhanh"* | Làm sập pod cũ đang chạy song song → **bắt buộc Expand/Contract**. |
| *"Thêm cột mới + xóa cột cũ chung 1 migration"* | Gộp thao tác an toàn với thao tác phá hủy → **tách 2 release riêng**. |
| *"Backfill 1 câu `UPDATE` toàn bảng"* | Khóa ghi toàn bảng lớn & làm đầy WAL → **bắt buộc chạy theo batch**. |
| *"Khi nào lỗi mới nghĩ cách rollback"* | Dữ liệu production không tự quay lại → **viết `-- ROLLBACK PLAN:` ngay từ đầu**. |
