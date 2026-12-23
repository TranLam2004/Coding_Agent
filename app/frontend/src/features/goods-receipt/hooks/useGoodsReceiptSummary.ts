import { useQuery } from '@tanstack/react-query';
import { goodsReceiptApi } from '../api/goodsReceiptApi';
import { goodsReceiptKeys } from './useGoodsReceiptList';

// @req(REQ-GRN-002)
export function useGoodsReceiptSummary() {
  return useQuery({
    queryKey: goodsReceiptKeys.summary(),
    queryFn: () => goodsReceiptApi.getSummary(),
  });
}
