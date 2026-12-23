import { useMutation, useQueryClient } from '@tanstack/react-query';
import { goodsReceiptApi } from '../api/goodsReceiptApi';
import { goodsReceiptKeys } from './useGoodsReceiptList';

// @req(REQ-GRN-003)
export function useDeleteGoodsReceipt() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => goodsReceiptApi.deleteDraft(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: goodsReceiptKeys.all }),
  });
}
