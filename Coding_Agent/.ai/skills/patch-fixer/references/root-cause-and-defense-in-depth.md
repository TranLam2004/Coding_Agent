# Root-Cause Tracing, 4-Layer Defense-in-Depth & Bounded Fix Loop (`LamT1*`)

> **On-demand reference for `patch-fixer`.** Nạp khi lỗi Build/Test/IT nằm sâu trong stacktrace Spring Boot/React, khi xử lý MR review feedback, hoặc khi sửa lặp sang vòng ≥ 2.

## 1. Quy Trình Truy Vết Ngược 5 Bước (Backward Root-Cause Tracing)
> **Nguyên tắc vàng:** **Không bao giờ vá ngay tại dòng báo lỗi** nếu đó chỉ là triệu chứng; truy ngược từng tầng gọi đến đúng nguồn phát sinh dữ liệu sai.

1. **Observe Symptom & Retrieve Full Evidence:** Đọc `root_cause` (`Caused by:` sâu nhất) từ Structured XML/JSON report. Nếu log bị nén kèm `[full log archived: <path>]`, gọi `LamT1LogCompactor.recall_log(path, pattern="Caused by:|com.example.app")` để xem ngữ cảnh đầy đủ.
2. **Find Immediate Cause:** Câu lệnh nào trực tiếp ném exception? (VD: `PSQLException: null value in column "approved_by"` tại `OrderRepository.save()`).
3. **Ask "What Called This?":** Truy ngược chuỗi gọi: `Repository.save()` ← `ServiceImpl.approve()` ← `Controller.approve()` ← request/test fixture.
4. **Trace the Bad Value:** Tại sao `approved_by` là `null`? Do `SecurityContext.currentUserId()` trả `null` trong test? Do thiếu `@WithMockUser`? Hay do `approve()` không gán `entity.setApprovedBy(...)`?
5. **Pinpoint Original Trigger:** Sửa đúng nguồn gốc (1 điểm nhỏ nhất) + xem xét thêm lớp bảo vệ Defense-in-Depth bên dưới.

## 2. Phòng Thủ 4 Tầng (4-Layer Defense-in-Depth)
Với bug dữ liệu sai nghiêm trọng, đừng chỉ vá 1 chỗ dễ bị đường gọi khác (batch, async, test) đi vòng qua:
1. **Layer 1 — Entry Point Validation:** Controller `@Valid` + Zod schema chặn input rỗng/sai kiểu ngay ở biên API.
2. **Layer 2 — Business Invariant Validation:** Service kiểm tra lại domain rule (VD: `supplierType IN ('SUPPLIER','BOTH') && status == ACTIVE`, `creator != approver`, state transition hợp lệ) bất kể đến từ REST hay batch job.
3. **Layer 3 — DB / Environment Guard:** PostgreSQL `NOT NULL` / `CHECK` / `FK` / partial unique index / `@Version` đảm bảo tính toàn vẹn tuyệt đối ở tầng lưu trữ.
4. **Layer 4 — Forensics / Observability:** Log `@Slf4j` kèm key-value ngữ cảnh (`poId`, `status`, `actor`, `traceId`) trước thao tác rủi ro cao — tuyệt đối không log secret/PII.

## 3. Kỹ Thuật Vá Phẫu Thuật (Surgical Patching & Bảo Vệ Human-Edit Lock)
1. **Kiểm tra khóa trước khi sửa:** Đối chiếu `human-edits.lock.json` (tự động build từ `git merge-base` qua `human_edit_lock.py`). Cấm chạm symbol đang bị khóa trừ khi MR comment chỉ định đích danh symbol đó.
2. **Ưu tiên sửa ở mức AST Symbol (`LamT1CodeMapEngine`):**
   - Dùng `find_symbol(file, "Class/method[idx]")` để định vị chính xác kể cả khi Java có method overload.
   - Dùng `replace_symbol_body(...)` / `insert_before_symbol(...)` / `insert_after_symbol(...)` để giữ nguyên phần còn lại của file.
   - Khi patch block gặp lệch thụt lề 2-space vs 4-space trên Java/JSX lồng sâu → dùng `LamT1RelativeIndenter.apply_patch_indent_tolerant(...)`.
3. **Anti-Sycophancy Khi Nhận Review Comment:** Không mù quáng làm theo comment nếu comment mâu thuẫn `03-gate1-qa-resolved.md`, vi phạm `forbidden_paths` (shared BE common module) read-only, hoặc tạo lỗi mới. Xác minh kỹ thuật trên code thật; nếu xung đột → dừng và báo `NEEDS_CONTEXT` cho Tech Lead kèm bằng chứng `file:line`.

## 4. Vòng Lặp Sửa Lỗi Có Giới Hạn (Bounded Fix Loop — Chống Đốt Token)
- **Vòng 1–3:** Phân tích root cause mới dựa trên kết quả chạy tươi, vá tối thiểu, chạy lại `verify_runner.py --mode inner` + `permission_guard.py --mode post`.
- **Vòng 4–5 (nếu `max_verify_retries >= 4`):** **Reset context sạch** (không giữ giả thuyết cũ đã thất bại), nạp lại artifact + lỗi gốc mới nhất để tránh lặp lại cùng hướng sai.
- **Vượt ngưỡng:** Đặt `state.json = ESCALATED`, **dừng ngay**, xuất báo cáo `escalation-report.md`:

```markdown
# Escalation Report (`<TASK-ID>`)

- **Trigger:** Vượt quá `<N>` vòng tự sửa ở pha `<verify-inner | pre-mr | review>`
- **Deepest Root Cause:** `<Caused by: ...>`
- **Attempts Made:**
  1. Vòng 1: <thay đổi> → <lỗi còn lại>
  2. Vòng 2: <thay đổi> → <lỗi còn lại>
  3. Vòng 3: <thay đổi> → <lỗi còn lại>
- **Protected Symbols Untouched:** `<danh sách trong human-edits.lock.json>`
- **Recommended Human Action:** <đề xuất cụ thể cho Dev>
```
