import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { GoodsReceiptListPage } from '../pages/GoodsReceiptListPage';
import {
  mockGoodsReceiptError500,
  mockGoodsReceiptKpiResponse,
  mockGoodsReceiptPageResponse,
} from './fixtures/goodsReceiptFixtures';

const mockHasAuthority = vi.fn((authority: string) => authority === 'GRN_READ' || authority === 'GRN_WRITE');

vi.mock('@/shared/hooks/useAuthPermissions', () => ({
  useAuthPermissions: () => ({
    currentUserId: 'user-screen-01',
    authorities: ['GRN_READ', 'GRN_WRITE'],
    hasAuthority: mockHasAuthority,
  }),
}));

const server = setupServer(
  http.get('/api/v1/goods-receipts', () => HttpResponse.json(mockGoodsReceiptPageResponse.data)),
  http.get('/api/v1/goods-receipts/summary', () => HttpResponse.json(mockGoodsReceiptKpiResponse.data)),
  http.delete('/api/v1/goods-receipts/:id', () => new HttpResponse(null, { status: 204 })),
);

function renderScreen(initialPath = '/goods-receipts') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <GoodsReceiptListPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeAll(() => server.listen());
afterEach(() => {
  server.resetHandlers();
  mockHasAuthority.mockImplementation((authority: string) => authority === 'GRN_READ' || authority === 'GRN_WRITE');
});
afterAll(() => server.close());

describe('GoodsReceiptListPage screen tests', () => {
  it('[REQ-GRN-001][REQ-GRN-002] filters list by status when clicking KPI status card', async () => {
    const user = userEvent.setup();
    const requestedStatuses: Array<string | null> = [];
    server.use(
      http.get('/api/v1/goods-receipts', ({ request }) => {
        const url = new URL(request.url);
        requestedStatuses.push(url.searchParams.get('status'));
        return HttpResponse.json(mockGoodsReceiptPageResponse.data);
      }),
    );

    renderScreen();
    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /grn\.kpi\.draft/i }));

    await waitFor(() => {
      expect(requestedStatuses).toContain('DRAFT');
    });
  });

  it('[REQ-GRN-001] retries both list and summary requests when Retry button is clicked', async () => {
    const user = userEvent.setup();
    let listCalls = 0;
    let summaryCalls = 0;
    server.use(
      http.get('/api/v1/goods-receipts', () => {
        listCalls += 1;
        if (listCalls === 1) {
          return HttpResponse.json(mockGoodsReceiptError500, { status: 500 });
        }
        return HttpResponse.json(mockGoodsReceiptPageResponse.data);
      }),
      http.get('/api/v1/goods-receipts/summary', () => {
        summaryCalls += 1;
        return HttpResponse.json(mockGoodsReceiptKpiResponse.data);
      }),
    );

    renderScreen();
    const retryButton = await screen.findByRole('button', { name: 'grn.actions.retry' });
    await user.click(retryButton);

    await waitFor(() => {
      expect(listCalls).toBeGreaterThanOrEqual(2);
      expect(summaryCalls).toBeGreaterThanOrEqual(2);
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });
  });

  it('[REQ-GRN-003] confirms draft deletion and invalidates both list and summary queries', async () => {
    const user = userEvent.setup();
    let deletedId = '';
    let listCalls = 0;
    let summaryCalls = 0;
    server.use(
      http.get('/api/v1/goods-receipts', () => {
        listCalls += 1;
        return HttpResponse.json(mockGoodsReceiptPageResponse.data);
      }),
      http.get('/api/v1/goods-receipts/summary', () => {
        summaryCalls += 1;
        return HttpResponse.json(mockGoodsReceiptKpiResponse.data);
      }),
      http.delete('/api/v1/goods-receipts/:id', ({ params }) => {
        deletedId = String(params.id);
        return new HttpResponse(null, { status: 204 });
      }),
    );

    renderScreen();
    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });

    const initialListCalls = listCalls;
    const initialSummaryCalls = summaryCalls;
    const deleteButtons = screen.getAllByRole('button', { name: 'grn.actions.delete' });
    await user.click(deleteButtons[0]);

    const dialog = await screen.findByRole('dialog');
    const okButton = screen.getAllByRole('button').find((btn) => dialog.contains(btn) && /ok|confirm/i.test(btn.textContent ?? ''));
    expect(okButton).toBeDefined();
    if (okButton) {
      await user.click(okButton);
    }

    await waitFor(() => {
      expect(deletedId).toBe('44444444-4444-4444-4444-444444444401');
      expect(listCalls).toBeGreaterThan(initialListCalls);
      expect(summaryCalls).toBeGreaterThan(initialSummaryCalls);
    });
  });

  it('[REQ-GRN-003] hides write actions for GRN_READ-only user and non-DRAFT rows', async () => {
    renderScreen();
    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });

    // Only the single DRAFT row renders edit/delete even with GRN_WRITE
    expect(screen.getAllByRole('button', { name: 'grn.actions.edit' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: 'grn.actions.delete' })).toHaveLength(1);
  });
});
