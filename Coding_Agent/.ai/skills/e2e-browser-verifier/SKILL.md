---
name: e2e-browser-verifier
registry_key: e2e-browser-verifier
command: /verify-e2e
phase: wave-3
model_tier: pro
version: 2.0.0
last_updated: 2026-12-26
owner: QA
project_agnostic: true
git_policy: human-owned
description: >-
  Run real-browser Playwright E2E verification against a local running app in
  Wave 3 to catch layout, responsive, runtime console/page/HTTP, RBAC UI, and
  WCAG 2.2 AA defects missed by jsdom, emitting structured JSON reports and
  screenshot evidence. Do NOT use for BE unit tests, DB migrations, or scanning
  external non-localhost hosts.
---

# Skill: E2E Browser Verifier (Wave 3 — `/verify-e2e`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Chạy kiểm chứng trình duyệt thật (Playwright) ở Wave 3 để phát hiện lỗi layout/responsive, `console.error`, `pageerror`, lỗi HTTP thực tế (`>= 400`), phân quyền UI và WCAG 2.2 AA mà jsdom/Vitest bỏ sót, kèm bằng chứng screenshot + JSON report.
- **Dùng khi:** Wave 3 hậu merge khi ứng dụng cục bộ đã khởi chạy trên `localhost` / `127.0.0.1`, sau khi Unit/Screen Tests đã PASS.
- **Không dùng khi:** Viết Unit Test BE (`backend-generator`), DB migration (`db-migration-generator`), hay truy cập host ngoài `localhost`/`127.0.0.1` (chặn SSRF).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên route, scope quyền, mã lỗi, danh sách `forbidden_paths`, và cấu trúc màn hình cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ lưu script ad-hoc và screenshot vào `.ai/workspace/<TASK-ID>/e2e/`; với regression spec chỉ ghi vào `frontend/e2e/<feature>.spec.ts` nằm trong `allowed_files`; tuyệt đối không ghi file tạm ra `Requirement/` hay thư mục gốc repo; không đọc DDL/migration rules.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| REQ-ID rules, Test guideline, Build & test commands, Permission matrix | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `02-acceptance-criteria.md`, `06-ui-spec.md`, `09-b1-test-scenarios.md` (Med/High) | Task workspace inputs | **Bắt buộc** |
| Local dev server URL (`http://localhost:<port>`) hoặc `--detect-only` | CLI `--base-url` / `e2e_runner.py` | **Bắt buộc** |
| BE coding guideline, Java Common API, DB schema & migration rules | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu không phát hiện server cục bộ hoặc chưa cài Playwright trong môi trường → **DỪNG NGAY**, ghi rõ lỗi từ `e2e_runner.py`, báo **`BLOCKED`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** Chạy `python -B .ai/scripts/context_compiler.py --skill e2e-browser-verifier --task <TASK-ID>`.
2. **Dò local dev server (`[GATE-01]`):** Chạy `python -B .ai/scripts/e2e_runner.py --task <TASK-ID> --detect-only` hoặc xác thực `--base-url` thuộc allowlist `localhost`/`127.0.0.1`/`::1`.
3. **Chọn chế độ chạy (`[RULE-03]`):**
   - **Ad-hoc Verification:** Viết 1 script ngắn gọn vào `.ai/workspace/<TASK-ID>/e2e/verify.mjs` kiểm chứng đủ 4 UX states, luồng chính và chụp screenshot Desktop (`1440x900`) + Mobile (`375x812`).
   - **Persistent Regression Spec (`Medium`/`High`):** Sinh `frontend/e2e/<feature>.spec.ts` gắn nhãn `[REQ-XX-NNN]` cho từng `test(...)`.
4. **Thực thi qua 0-Token Runner (`[RULE-01]`, `[RULE-02]`):** Mặc định `headless: true` (chỉ bật `--headed` khi Dev debug local); thu thập `console.error`, `pageerror`, HTTP `>= 400`, và screenshot evidence.
5. **Kiểm chứng tươi & Redaction:** Chạy `verify_runner.py --mode pre-mr --e2e-report .ai/workspace/<TASK-ID>/e2e/e2e-report.json` + quét `LamT1StaticScanner` (`0` lỗi `waitForTimeout`).
6. **Bàn giao:** Đính kèm đường dẫn `e2e-report.json` + screenshots vào báo cáo và kết thúc với 4-State Worker Status.

```text
[JIT Packet] -> [Detect Local Server] -> [Write Ad-hoc .mjs / Regression .spec.ts]
                                                        │
                     ┌── 0 console/page/HTTP errors ────┴──── fail / missing browser ──┐
                     ▼                                                                  ▼
         [e2e-report.json + Screenshots]                                       [Failure Screenshot]
                  Status: DONE                                                   Status: BLOCKED
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Web-First Locators & Condition-Based Waiting
- Ưu tiên locator theo chuẩn accessibility: `page.getByRole(...)` > `page.getByLabel(...)` > `page.getByText(...)` (chỉ dùng `getByTestId` khi phần tử không có accessible name).
- **CẤM `page.waitForTimeout(...)`** (`lamt1-e2e-no-wait-for-timeout` + `LamT1FloorGuard`). Dùng web-first wait: `await expect(locator).toBeVisible()`, `await page.waitForResponse(...)`, `await page.waitForURL(...)`.
```ts
// [REQ-ORD-001] Web-first assertion without arbitrary sleep
await page.goto(`${baseUrl}/orders`, { waitUntil: 'networkidle' });
await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
await page.getByRole('button', { name: /search/i }).click();
await expect(page.getByRole('table')).toBeVisible();
```

### `[RULE-02]` 4 UX States, Runtime Zero-Error & WCAG 2.2 AA Browser Checks
- [ ] **Runtime Hygiene:** `console_errors.length === 0`, `page_errors.length === 0`, và `failed_requests.length === 0` (trừ case cố ý test lỗi `400`/`403`/`422`/`500` với `--allow-http-errors`).
- [ ] **4 Trạng thái UX:** Xác minh Loading skeleton, Empty state (i18n, không sót key thô), Error alert kèm nút Retry, và Success state.
- [ ] **RBAC UI & Responsive:** Xác minh nút ghi bị ẩn khỏi DOM với user chỉ có quyền đọc; chụp bằng chứng ở Desktop (`1440x900`) và Mobile (`375x812`) đảm bảo không vỡ layout / tràn ngang (`scrollWidth <= innerWidth`).
- [ ] **WCAG 2.2 AA thật:** Kiểm tra đúng 1 `<h1>`, phím `Tab` đi qua nút chính có focus ring, `Escape` đóng modal, icon-only button có `aria-label`.

### `[RULE-03]` Dual-Mode Artifacts (Ad-Hoc Workspace vs Persistent Regression)
- **Ad-hoc Verification (`.ai/workspace/<TASK-ID>/e2e/verify.mjs`):**
```js
export async function runE2E({ page, targetUrl, artifactDir, helpers }) {
  await page.goto(targetUrl, { waitUntil: 'networkidle' });
  const headingCount = await page.locator('h1').count();
  const screenshots = await helpers.captureEvidence(page, artifactDir, 'list-page');
  return { passed: headingCount === 1, checksExecuted: 1, screenshots };
}
```
- **Persistent Regression (`frontend/e2e/<feature>.spec.ts`):** Mỗi `test('[REQ-ORD-001] ...')` gắn đủ `[REQ-XX-NNN]` để `req_trace_checker.py` đối chiếu 100%.

### `[GATE-01]` SSRF Allowlist & Zero-Secret Hygiene
- `e2e_runner.py` chỉ chấp nhận `http://` hoặc `https://` trỏ tới `localhost`, `127.0.0.1`, hoặc `::1` — mọi host khác bị chặn cứng `LAMT1_E2E_SSRF_BLOCKED`.
- Tuyệt đối không hardcode JWT/Bearer token/password trong script; truyền qua biến môi trường (`LAMT1_E2E_EXTRA_HEADERS` hoặc `storageState` trong `.ai/workspace/<TASK-ID>/e2e/`). Mọi report đầu ra đều đi qua `LamT1SecretGuard`.

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| `await page.waitForTimeout(3000)` | `await expect(locator).toBeVisible()` / `waitForResponse()` | `lamt1-e2e-no-wait-for-timeout` |
| Trỏ `--base-url` ra domain công cộng hoặc `169.254.169.254` | Chỉ trỏ `http://localhost:<port>` hoặc `127.0.0.1` | `e2e_runner.py` SSRF allowlist |
| Hardcode `Authorization: Bearer eyJ...` trong file `.mjs`/`.spec.ts` | Truyền qua env `LAMT1_E2E_EXTRA_HEADERS` + redact report | `LamT1SecretGuard` |
| Mặc định mở cửa sổ GUI trên CI (`headless: false`) | Mặc định `headless: true`; dùng `--headed` khi debug local | Chống treo CI/sandbox |
| Lưu script tạm vào `/tmp` hoặc `Requirement/` | Lưu gọn trong `.ai/workspace/<TASK-ID>/e2e/` | Zero Workspace Pollution |

## 6. Output Contract & Verification Gate

### A. Artifacts
- `.ai/workspace/<TASK-ID>/e2e/e2e-report.json` (`tool: "lamt1-e2e-runner"`, `passed: true`, `checks_executed > 0`, `secrets_redacted`).
- `.ai/workspace/<TASK-ID>/e2e/*-desktop.png` & `*-mobile.png` (bằng chứng trực quan đính kèm MR).
- (Tùy chọn `Medium`/`High`) `frontend/e2e/<feature>.spec.ts` gắn `[REQ-XX-NNN]`.

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python -B .ai/scripts/e2e_runner.py --task <TASK-ID> --base-url http://localhost:5173
python -B .ai/scripts/verify_runner.py --mode pre-mr --e2e-report .ai/workspace/<TASK-ID>/e2e/e2e-report.json
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] `e2e-report.json` có `passed == true`, `checks_executed > 0`, `console_errors == []`, `page_errors == []`.
- [ ] `LamT1StaticScanner` trả `0` lỗi `lamt1-e2e-no-wait-for-timeout`; `0` secret rò rỉ trong log/report.
- [ ] Đủ screenshot Desktop + Mobile cho luồng chính (hoặc screenshot lỗi nếu FAIL).
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Vitest/jsdom đã xanh rồi, chắc trình duyệt thật cũng ổn"* | **CẤM.** Jsdom không kiểm được CSS, AntD Portal, CORS, hay lỗi runtime thật. |
| *"Thêm `waitForTimeout(2000)` cho đỡ flaky"* | **CẤM.** `lamt1-e2e-no-wait-for-timeout` chặn cứng; dùng web-first locator/response wait. |
| *"Để `headless: false` mặc định cho dễ nhìn"* | **CẤM.** Làm treo môi trường CI/sandbox; mặc định `headless: true`, chỉ bật `--headed` khi cần. |
| *"Không có server chạy nhưng báo PASS tạm"* | **CẤM.** `e2e_runner.py` cấm False Green; báo rõ `BLOCKED` khi thiếu server/trình duyệt. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/browser-e2e-patterns.md` — Mẫu Playwright nâng cao (network interception, auth state, modal/datepicker, WCAG 2.2 AA & troubleshooting).

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-26` | `QA` | Khởi tạo skill thứ 12 `e2e-browser-verifier` chuẩn `SKILL_FORMAT_STANDARD.md` (project-agnostic, SSRF-safe, secret-redacted, headless-first). |
