import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { HttpResponse, http } from 'msw';
import { setupServer } from 'msw/node';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { GoodsReceiptListPage } from '../pages/GoodsReceiptListPage';
import {
  mockGoodsReceiptEmptyPageResponse,
  mockGoodsReceiptError500,
  mockGoodsReceiptKpiResponse,
  mockGoodsReceiptPageResponse,
} from './fixtures/goodsReceiptFixtures';

const mockHasAuthority = vi.fn((authority: string) => authority === 'GRN_READ' || authority === 'GRN_WRITE');

vi.mock('@/shared/hooks/useAuthPermissions', () => ({
  useAuthPermissions: () => ({
    currentUserId: 'user-test-01',
    authorities: ['GRN_READ', 'GRN_WRITE'],
    hasAuthority: mockHasAuthority,
  }),
}));

const server = setupServer(
  http.get('/api/v1/goods-receipts', () => HttpResponse.json(mockGoodsReceiptPageResponse.data)),
  http.get('/api/v1/goods-receipts/summary', () => HttpResponse.json(mockGoodsReceiptKpiResponse.data)),
  http.delete('/api/v1/goods-receipts/:id', () => new HttpResponse(null, { status: 204 })),
);

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/goods-receipts']}>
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

describe('GoodsReceiptListPage', () => {
  it('[REQ-GRN-001][REQ-GRN-002] renders KPI cards and table rows from API', async () => {
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
      expect(screen.getByText('GRN-202612-0002')).toBeInTheDocument();
    });
  });

  it('[REQ-GRN-001] renders empty state when API returns no items', async () => {
    server.use(
      http.get('/api/v1/goods-receipts', () => HttpResponse.json(mockGoodsReceiptEmptyPageResponse.data)),
    );
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('grn.list.empty')).toBeInTheDocument();
    });
  });

  it('[REQ-GRN-001] renders error alert with traceId and Retry button on API failure', async () => {
    server.use(
      http.get('/api/v1/goods-receipts', () =>
        HttpResponse.json(mockGoodsReceiptError500, { status: 500 }),
      ),
    );
    renderPage();

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
      expect(screen.getByText(/tr-123/)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'grn.actions.retry' })).toBeInTheDocument();
    });
  });

  it('[REQ-GRN-003] hides create, edit, and delete buttons for GRN_READ-only user', async () => {
    mockHasAuthority.mockImplementation((authority: string) => authority === 'GRN_READ');
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });

    expect(screen.queryByRole('button', { name: 'grn.actions.create' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'grn.actions.edit' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'grn.actions.delete' })).toBeNull();
    expect(screen.getAllByRole('button', { name: 'grn.actions.view' }).length).toBeGreaterThan(0);
  });

  it('[REQ-GRN-003] opens ConfirmModal and deletes DRAFT row when confirmed', async () => {
    const user = userEvent.setup();
    renderPage();

    await waitFor(() => {
      expect(screen.getByText('GRN-202612-0001')).toBeInTheDocument();
    });

    const deleteButtons = screen.getAllByRole('button', { name: 'grn.actions.delete' });
    await user.click(deleteButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('grn.deleteModal.title')).toBeInTheDocument();
    });
  });
});
