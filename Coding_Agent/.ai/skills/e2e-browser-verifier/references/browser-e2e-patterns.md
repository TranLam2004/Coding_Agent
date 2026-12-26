# Browser E2E Verification Patterns & Playbook (`LamT1*`)

> **On-demand reference for `e2e-browser-verifier`.** Nạp qua `--ref browser-e2e-patterns.md` khi cần mẫu kiểm thử trình duyệt nâng cao: network interception, auth `storageState`, tương tác modal/datepicker phức tạp, kiểm chứng WCAG 2.2 AA và xử lý sự cố Windows/CI.

---

## 1. Kiến Trúc Script-Driven 1-Shot (Tiết Kiệm 70–85% Token)

Thay vì tương tác trình duyệt từng bước đơn lẻ qua nhiều vòng gọi tool, gom toàn bộ chuỗi kiểm chứng của một màn hình vào **1 module ESM duy nhất** đặt tại `.ai/workspace/<TASK-ID>/e2e/verify.mjs` và thực thi qua `e2e_runner.py`:

```js
export async function runE2E({ page, targetUrl, artifactDir, helpers }) {
  const screenshots = [];
  let checksExecuted = 0;

  // 1. Điều hướng và đợi API danh sách trả 200
  const listRespPromise = page.waitForResponse(
    (res) => res.url().includes('/api/v1/orders') && res.status() === 200,
  );
  await page.goto(`${targetUrl}/orders`, { waitUntil: 'domcontentloaded' });
  await listRespPromise;
  checksExecuted += 1;

  // 2. Xác minh 1 <h1> duy nhất & không tràn ngang ở Mobile
  const h1Count = await page.locator('h1').count();
  if (h1Count !== 1) {
    throw new Error(`Expected exactly 1 <h1>, found ${h1Count}`);
  }
  checksExecuted += 1;

  screenshots.push(...(await helpers.captureEvidence(page, artifactDir, 'orders-list')));
  return { passed: true, checksExecuted, screenshots };
}
```

---

## 2. Xử Lý Xác Thực (Auth) An Toàn Không Lộ Secret

- **Nguyên tắc:** Không bao giờ ghi JWT, mật khẩu thật, hoặc cookie vào file `.mjs`/`.spec.ts`.
- **Cách 1 — Header động qua biến môi trường:**
  ```powershell
  $env:LAMT1_E2E_EXTRA_HEADERS = '{"X-Request-ID":"e2e-smoke-01"}'
  python -B .ai/scripts/e2e_runner.py --task TASK-001 --base-url http://localhost:5173
  ```
- **Cách 2 — Mock biên API ở chế độ UI-only (`page.route`):**
  Khi chỉ chạy FE dev server (chưa bật BE), chặn `/api/v1/**` bằng `page.route()` trả đúng fixture từ Wave 1 (`api-types.ts`) để kiểm chứng đủ 4 trạng thái Loading / Empty / Error / Success:
  ```js
  await page.route('**/api/v1/orders**', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ success: true, data: { items: [], page: 0, size: 20, totalElements: 0, totalPages: 0 } }),
    });
  });
  ```

---

## 3. Mẫu Tương Tác Component Phức Tạp (Modal, Confirm, DatePicker)

- **Modal xác nhận xóa (`role="dialog"`):**
  ```js
  await page.getByRole('button', { name: /delete/i }).first().click();
  const dialog = page.getByRole('dialog');
  await dialog.waitFor({ state: 'visible' });
  const deleteDone = page.waitForResponse((r) => r.request().method() === 'DELETE' && r.status() === 204);
  await dialog.getByRole('button', { name: /ok|confirm/i }).click();
  await deleteDone;
  ```
- **Chống flaky tuyệt đối:** Không bao giờ dùng `page.waitForTimeout(...)`. Mọi thao tác bất đồng bộ phải chờ `waitForResponse`, `waitForURL`, hoặc `locator.waitFor({ state: 'visible' | 'hidden' })`.

---

## 4. Kiểm Chứng WCAG 2.2 AA & Responsive Overflow Trên Trình Duyệt Thật

```js
// Kiểm tra tràn ngang (horizontal overflow) ở Mobile 375px
await page.setViewportSize({ width: 375, height: 812 });
const hasOverflow = await page.evaluate(
  () => document.documentElement.scrollWidth > window.innerWidth,
);
if (hasOverflow) {
  throw new Error('Mobile viewport 375px has horizontal overflow');
}

// Kiểm tra mọi icon-only button đều có accessible name (aria-label / text)
const unlabeledButtons = await page.evaluate(() =>
  Array.from(document.querySelectorAll('button'))
    .filter((b) => !b.textContent?.trim() && !b.getAttribute('aria-label') && !b.getAttribute('aria-labelledby'))
    .length,
);
if (unlabeledButtons > 0) {
  throw new Error(`Found ${unlabeledButtons} icon-only buttons missing aria-label`);
}
```

---

## 5. Xử Lý Sự Cố Thường Gặp Trên Windows & CI

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `LAMT1_E2E_PLAYWRIGHT_NOT_FOUND` | Chưa cài `playwright` trong `frontend/` hoặc `NODE_PATH` | Chạy `npm install -D playwright` và `npx playwright install chromium` trong `frontend/`. |
| `LAMT1_E2E_SSRF_BLOCKED` | Truyền URL không thuộc `localhost`/`127.0.0.1`/`::1` | Chỉ chạy E2E trên local dev server; không trỏ ra host công cộng/staging. |
| Browser bị treo trong CI | Chạy nhầm `--headed` trên runner không có X11/Display | Bỏ cờ `--headed` để dùng mặc định `LAMT1_E2E_HEADLESS=1`. |
| Windows Sandbox không nối được server chạy ở lệnh khác | Tiến trình server chạy trong phiên sandbox riêng biệt | Khởi động dev server, chạy `e2e_runner.py`, rồi dừng server trong **cùng 1 lệnh** (hoặc chạy server bên ngoài khi Dev tự kiểm tra). |
