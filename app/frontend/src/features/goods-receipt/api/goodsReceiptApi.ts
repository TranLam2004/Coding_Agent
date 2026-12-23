import { httpClient } from '@/shared/api/httpClient';
import type { PageResponse } from '@/shared/types/pagination';
import type {
  GoodsReceiptKpi,
  GoodsReceiptSearchParams,
  GoodsReceiptSummary,
} from '../types/goodsReceipt.types';

export const goodsReceiptApi = {
  // @req(REQ-GRN-001)
  search: (params: GoodsReceiptSearchParams): Promise<PageResponse<GoodsReceiptSummary>> =>
    httpClient.get<PageResponse<GoodsReceiptSummary>>('/api/v1/goods-receipts', { params }),

  // @req(REQ-GRN-002)
  getSummary: (): Promise<GoodsReceiptKpi> =>
    httpClient.get<GoodsReceiptKpi>('/api/v1/goods-receipts/summary'),

  // @req(REQ-GRN-003)
  deleteDraft: (id: string): Promise<void> =>
    httpClient.delete<void>(`/api/v1/goods-receipts/${id}`),
};
