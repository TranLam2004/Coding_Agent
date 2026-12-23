import { useQuery } from '@tanstack/react-query';
import { goodsReceiptApi } from '../api/goodsReceiptApi';
import type { GoodsReceiptSearchParams } from '../types/goodsReceipt.types';

export const goodsReceiptKeys = {
  all: ['goods-receipts'] as const,
  lists: () => [...goodsReceiptKeys.all, 'list'] as const,
  list: (params: GoodsReceiptSearchParams) => [...goodsReceiptKeys.lists(), params] as const,
  summary: () => [...goodsReceiptKeys.all, 'summary'] as const,
};

// @req(REQ-GRN-001)
export function useGoodsReceiptList(params: GoodsReceiptSearchParams) {
  return useQuery({
    queryKey: goodsReceiptKeys.list(params),
    queryFn: () => goodsReceiptApi.search(params),
  });
}
