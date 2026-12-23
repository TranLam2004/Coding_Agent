import { expect, test } from '@playwright/test';

test.describe('SCR-GRN-001 GoodsReceiptListPage E2E', () => {
  test('[REQ-GRN-001][REQ-GRN-002] loads active receipts and UTC KPI cards from live API', async ({ page }) => {
    await page.goto('/goods-receipts');

    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.getByText('GRN-202612-0001')).toBeVisible();
    await expect(page.getByText('GRN-202612-0005')).toBeVisible();
    await expect(page.getByText('GRN-202612-0006')).toHaveCount(0);
    await expect(page.getByText(/20[.,]700[.,]001/)).toBeVisible();
  });

  test('[REQ-GRN-002] clicking DRAFT KPI card updates URL and filters table', async ({ page }) => {
    await page.goto('/goods-receipts');
    await expect(page.getByText('GRN-202612-0001')).toBeVisible();

    await page.getByRole('button', { name: /Nháp|Draft/i }).click();

    await expect(page).toHaveURL(/status=DRAFT/);
    await expect(page.getByText('GRN-202612-0001')).toBeVisible();
    await expect(page.getByText('GRN-202612-0002')).toHaveCount(0);
  });

  test('[REQ-GRN-001] searches by keyword and resets filters cleanly', async ({ page }) => {
    await page.goto('/goods-receipts');
    await expect(page.getByText('GRN-202612-0001')).toBeVisible();

    const searchInput = page.getByPlaceholder(/mã phiếu|chứng từ|keyword/i);
    await searchInput.fill('Acme Supply');
    await page.getByRole('button', { name: /Tìm kiếm|Search/i }).click();

    await expect(page).toHaveURL(/keyword=Acme\+Supply|keyword=Acme%20Supply/);
    await expect(page.getByText('GRN-202612-0001')).toBeVisible();
    await expect(page.getByText('GRN-202612-0003')).toHaveCount(0);

    await page.getByRole('button', { name: /Đặt lại|Reset/i }).click();
    await expect(page.getByText('GRN-202612-0003')).toBeVisible();
  });

  test('[REQ-GRN-001] preserves status filter across full page reload', async ({ page }) => {
    await page.goto('/goods-receipts?status=CONFIRMED&page=0&size=20');

    await expect(page.getByText('GRN-202612-0002')).toBeVisible();
    await expect(page.getByText('GRN-202612-0001')).toHaveCount(0);

    await page.reload();
    await expect(page).toHaveURL(/status=CONFIRMED/);
    await expect(page.getByText('GRN-202612-0002')).toBeVisible();
    await expect(page.getByText('GRN-202612-0001')).toHaveCount(0);
  });
});
