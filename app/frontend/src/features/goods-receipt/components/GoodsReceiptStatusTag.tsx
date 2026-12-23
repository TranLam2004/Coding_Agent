import { useTranslation } from 'react-i18next';
import { StatusTag } from '@/shared/components/StatusTag';
import type { GoodsReceiptStatus } from '../types/goodsReceipt.types';

const STATUS_COLORS: Record<GoodsReceiptStatus, 'default' | 'success' | 'error'> = {
  DRAFT: 'default',
  CONFIRMED: 'success',
  CANCELLED: 'error',
};

interface GoodsReceiptStatusTagProps {
  status: GoodsReceiptStatus;
}

// @req(REQ-GRN-001)
export function GoodsReceiptStatusTag({ status }: GoodsReceiptStatusTagProps) {
  const { t } = useTranslation('grn');
  return <StatusTag status={status} colorMap={STATUS_COLORS} label={t(`status.${status}`)} />;
}
