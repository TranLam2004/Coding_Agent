# Adversarial Two-Stage Review Playbook & Output Template (`LamT1*`)

> **On-demand reference for `two-stage-reviewer`.** Nạp khi review chunk `Medium`/`High`, code đụng bảo mật/phân quyền/transaction/migration/public API, hoặc khi nghi ngờ confirmation bias.

## 1. Fresh-Context Adversarial Protocol (Chống Confirmation Bias)
- **Tách `CLAIM` khỏi `ARTIFACT`:** Chỉ nạp **ARTIFACT** (git diff/file thật) + **CONTRACT** (`02-acceptance-criteria.md`, `03-gate1-qa-resolved.md`, `04-gate2-implementation-plan.json`, OpenAPI). **Không** nạp lời tự biện minh hay lịch sử chat của coder.
- **Định khung phản biện (Adversarial Framing):**
  ```text
  Adversarial review. Assume the author is overconfident. Find what fails under the contract:
  - Unstated assumptions & missing edge cases (null, empty, boundary, 403/409/422)
  - Hidden coupling, shared mutable state, transaction/proxy leaks
  - Contract violations or dropped legacy scenarios
  - Security / concurrency / performance defects
  Do NOT validate. Do NOT summarize praise. Cite exact file:line evidence or mark Cannot verify from diff.
  ```
- **Không tin báo cáo miệng:** *"Evidence you cannot see is not evidence."* Bắt buộc đối chiếu trực tiếp code diff và exit code tươi của `verify_runner.py`.

## 2. Phân Loại Finding Theo Thứ Tự Ưu Tiên (Precedence)
Mỗi phát hiện phải gắn đúng **1 nhãn ưu tiên** (nhãn đầu tiên khớp sẽ thắng):
1. **`contract_misread`** — Code lệch Spec/Q&A/AC hoặc contract gốc chưa rõ → sửa contract/Q&A trước rồi review lại.
2. **`actionable`** — Lỗi thật cần sửa trong artifact (sai logic, thiếu edge case, hở bảo mật, vi phạm `A1–A6/C`, thiếu test `[REQ-ID]`).
3. **`trade_off`** — Nhược điểm có thật nhưng chi phí sửa lớn hơn giá trị mang lại → ghi rõ để Tech Lead chấp nhận có ý thức.
4. **`noise`** — Góp ý do thiếu bối cảnh ngoài diff hoặc sở thích cá nhân → không được dùng để block MR.

## 3. Quy Tắc `Cannot verify from diff` (Cấm Bỏ Sót Ranh Giới Liên File)
Khi một hành vi phụ thuộc code nằm ngoài chunk diff (VD: `@ControllerAdvice` ánh xạ `ErrorCode.OPTIMISTIC_LOCK_CONFLICT` sang `409`, Flyway migration cũ, cấu hình `SecurityFilterChain`), **tuyệt đối không tự giả định là đạt**. Ghi rõ:
- `⚠️ Cannot verify from diff: <file/symbol cần kiểm tra> — <rủi ro nếu giả định sai> — <cách xác minh cụ thể>`

## 4. Doubt-Theater Breaker & Bounded Review Loop
- Tối đa **3 vòng** review (`REQUEST_CHANGES → patch-fixer → verify → re-review`).
- **Tín hiệu Doubt-Theater:** Nếu **2 vòng liên tiếp** reviewer nêu nhận xét dài dòng nhưng có **0 mục `actionable`** → dừng vòng lặp ngay, chuyển `state.json = ESCALATED` (`ESCALATED_DOUBT_THEATER`) để Tech Lead phán quyết.
- Không review cục diff > `400` dòng một lần — tách theo từng chunk commit (~300 prod LOC).

## 5. Five-Axis Quality Rubric + Structural Remedies
Chỉ chấm Stage 2 sau khi **Stage 1 (Spec, Delta `REMOVED` check & 100% Traceability)** đạt:
1. **Correctness:** Edge cases, rounding `HALF_UP`, UTC, state transitions, `@Version` `409`, self-approval `403`.
2. **Readability & Simplicity:** Tên rõ nghĩa, không dead code, method ≤ `50` dòng / complexity ≤ `15`, cảnh báo nếu file tổng > `1,000` dòng.
3. **Architecture:** Đúng layer (`A1.2`), không rò logic feature vào `forbidden_paths` (shared BE/FE common modules), không vòng phụ thuộc.
4. **Security:** Xem `references/security-checklist.md`.
5. **Performance:** Xem `references/performance-checklist.md`.
- **Structural Remedies bắt buộc:** Khi báo lỗi phức tạp/coupling, phải đề xuất cách tái cấu trúc cụ thể (tách helper/policy, chuyển `@AuditLog` ra bean riêng, dùng `@EntityGraph` thay loop query).

## 6. Mẫu Báo Cáo Chuẩn `review-report.md`

```markdown
# Independent Two-Stage Review Report (`<TASK-ID>` / `<chunk-id>`)

- **Verdict:** `APPROVE | REQUEST_CHANGES`
- **Review Cycle:** `<1|2|3>`
- **Actionable Count:** `<N>`
- **Stage 1 (Spec, Delta & Traceability):** `PASS | FAIL`
- **Stage 2 (Five-Axis Quality):** `PASS | FAIL | SKIPPED (Stage 1 failed)`

## Findings
| Severity | Precedence | Axis | Location | Issue | Concrete Remedy |
| :---: | :---: | --- | --- | --- | --- |
| `[BLOCKER]` | `actionable` | Security | `PoController.java:42` | Thiếu `@PreAuthorize` | Thêm `@PreAuthorize("hasAuthority('ORDER_APPROVE')")` |

## Cannot Verify From Diff
- ⚠️ Cannot verify from diff: <item>

## Deferred Minors (Không block MR, ghi nhận cho follow-up)
- [ ] `<file:line>` — `<mô tả ngắn>`

## Worker Status: `DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT`
```
