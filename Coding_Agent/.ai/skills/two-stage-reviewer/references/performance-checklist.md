# Performance Review Checklist (PostgreSQL 16 + Spring Boot 3.3 + React 18)

> **On-demand reference for `two-stage-reviewer` (and `backend-generator` / `frontend-generator`).** Nạp khi review API danh sách/báo cáo, query SQL/JPA phức tạp, tích hợp cache, hoặc trang FE hiển thị bảng/form lớn.

## 1. PostgreSQL 16 Query & Index Strategy
- [ ] Không có `SELECT *` hoặc truy vấn không giới hạn `LIMIT` / phân trang (`size <= 100`).
- [ ] Mọi cột khóa ngoại (`supplier_id`, `warehouse_id`, `order_id`, `product_id`) và cột filter/sort thường xuyên đều có index phù hợp.
- [ ] **Thứ tự cột Composite Index:** Cột so sánh bằng (`=`) đứng trước, cột range/sort (`>`, `<`, `BETWEEN`, `ORDER BY`) đứng sau.
- [ ] Index cho bảng có soft-delete dùng **partial index** (`WHERE deleted_at IS NULL`) để giảm dung lượng và tăng tốc quét.
- [ ] Tìm kiếm chuỗi chứa wildcard đầu (`%keyword%`) dùng trigram/full-text index thay vì B-tree vô tác dụng.
- [ ] Truy vấn nghi ngờ chậm phải có baseline **`EXPLAIN ANALYZE` trước và sau** khi thêm index (gỡ bỏ index không thay đổi execution plan vì mỗi index đều đánh thuế lên `INSERT`/`UPDATE`).
- [ ] Không có index trùng lặp hoặc index thừa không ai dùng.

## 2. Spring Boot 3.3 / Hibernate / JPA
- [ ] **Không có N+1 query:** Đọc detail/list có collection hoặc `@ManyToOne` dùng `@EntityGraph` hoặc `JOIN FETCH`; tuyệt đối không gọi `repository.findBy*` trong vòng lặp `for`.
- [ ] Ghi nhiều bản ghi (line items, backfill) dùng batch (`saveAll` + JDBC batch size) thay vì gọi từng lệnh `INSERT`/`UPDATE` riêng lẻ.
- [ ] Transaction ngắn gọn: **không** giữ `@Transactional` mở trong lúc gọi HTTP/API ngoài, gửi email, hoặc xử lý file nặng (tránh cạn kiệt connection pool HikariCP).
- [ ] **Connection Pool:** 1 pool mỗi tiến trình; `replica_count × max_pool_size < PostgreSQL max_connections`; đặt `connectionTimeout` để fail-fast thay vì treo vô hạn.
- [ ] Không chạy tính toán nặng đồng bộ trên HTTP request thread; các tác vụ báo cáo lớn chuyển sang xử lý bất đồng bộ có phân trang/giới hạn.

## 3. Caching Discipline (Khi Áp Dụng Cache)
- [ ] Chỉ cache dữ liệu **đã đo thấy tốn kém** và có tỷ lệ đọc/ghi cao.
- [ ] **Cache key chứa đủ mọi chiều thay đổi:** `tenantId`, `userId`/`role`, `locale`, query params — tuyệt đối cấm lộ dữ liệu user A sang user B.
- [ ] Có 1 chiến lược invalidate rõ ràng (TTL, event/tag hoặc versioned key), không trộn lẫn ngẫu nhiên.
- [ ] Chống **Cache Stampede** trên hot key (request coalescing / lock / `stale-while-revalidate`).
- [ ] **Negative caching:** Cache trường hợp `not found` với TTL ngắn hơn để tránh spam origin, nhưng **không bao giờ cache lỗi hệ thống (5xx)**.
- [ ] **Cấm cache** dữ liệu mà stale là bug nghiệp vụ nghiêm trọng (số dư, phân quyền thực thi duyệt, tồn kho chốt đơn).

## 4. React 18 / TypeScript Frontend & Core Web Vitals
| Chỉ số | Mục tiêu Tốt | Cần tối ưu | Kém |
| --- | :---: | :---: | :---: |
| **LCP** (Largest Contentful Paint) | ≤ 2.5s | ≤ 4.0s | > 4.0s |
| **INP** (Interaction to Next Paint) | ≤ 200ms | ≤ 500ms | > 500ms |
| **CLS** (Cumulative Layout Shift) | ≤ 0.1 | ≤ 0.25 | > 0.25 |

- [ ] **Gọi API song song:** Không đặt `await` trực tiếp bên trong `Promise.all([...])` (gây tuần tự hóa âm thầm).
- [ ] Route nặng / trang báo cáo dùng dynamic `import()` (code splitting) giữ initial bundle gọn (< 200KB gzipped).
- [ ] Bảng/danh sách rất dài (> 200 dòng hiển thị cùng lúc) dùng pagination server-side hoặc virtualization.
- [ ] Tránh re-render toàn trang không cần thiết khi gõ phím trong form nhiều dòng (tách component dòng hàng, dùng `React.memo`/`useMemo` có chọn lọc khi profiling chứng minh hiệu quả).
- [ ] Ảnh/icon có kích thước tường minh (chống CLS), lazy load vùng dưới màn hình đầu.
- [ ] Clean up listeners, timers, subscriptions trong `useEffect` return (chống memory leak).

## 5. Bảng Anti-Pattern Hiệu Năng Thường Gặp
| Anti-Pattern | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| N+1 query trong mapper | Số SQL tăng tuyến tính theo dòng | `@EntityGraph` / `JOIN FETCH` / DTO projection |
| List API không phân trang | OOM JVM & timeout DB | Bắt buộc `Pageable` với `size <= 100` |
| Giữ `@Transactional` khi gọi external API | Cạn HikariCP pool, nghẽn toàn service | Tách HTTP call ra ngoài transaction boundary |
| Cache key thiếu tenant/viewer | Rò rỉ dữ liệu chéo user | Đưa `tenant:viewer:locale` vào key |
| `await` trong `Promise.all` | Tăng gấp đôi/ba độ trễ trang | Truyền Promise trực tiếp `[getA(), getB()]` |
