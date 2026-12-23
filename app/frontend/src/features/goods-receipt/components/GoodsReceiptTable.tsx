import { DeleteOutlined, EditOutlined, EyeOutlined } from '@ant-design/icons';
import { Button, Space, Tooltip } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useTranslation } from 'react-i18next';
import { DataTable } from '@/shared/components/DataTable';
import type { PageResponse } from '@/shared/types/pagination';
import type { GoodsReceiptSummary } from '../types/goodsReceipt.types';
import { GoodsReceiptStatusTag } from './GoodsReceiptStatusTag';

interface GoodsReceiptTableProps {
  data?: PageResponse<GoodsReceiptSummary>;
  loading: boolean;
  canWrite: boolean;
  onPageChange: (page: number, size: number) => void;
  onView: (id: string) => void;
  onEdit: (id: string) => void;
  onDelete: (record: GoodsReceiptSummary) => void;
}

function formatAmount(value: number, language: string): string {
  const locale = language.startsWith('vi') ? 'vi-VN' : 'en-US';
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
}

// @req(REQ-GRN-001, REQ-GRN-003)
export function GoodsReceiptTable({
  data,
  loading,
  canWrite,
  onPageChange,
  onView,
  onEdit,
  onDelete,
}: GoodsReceiptTableProps) {
  const { t, i18n } = useTranslation('grn');

  const columns: ColumnsType<GoodsReceiptSummary> = [
    {
      title: t('fields.grnNumber'),
      dataIndex: 'grnNumber',
      render: (grnNumber: string, record) => (
        <Button type="link" onClick={() => onView(record.id)}>
          {grnNumber}
        </Button>
      ),
    },
    {
      title: t('fields.referenceDocNo'),
      dataIndex: 'referenceDocNo',
      render: (val?: string | null) => val ?? '-',
    },
    { title: t('fields.supplier'), dataIndex: 'supplierName' },
    { title: t('fields.warehouse'), dataIndex: 'warehouseName' },
    { title: t('fields.receiptDate'), dataIndex: 'receiptDate' },
    {
      title: t('fields.totalAmount'),
      dataIndex: 'totalAmount',
      align: 'right',
      render: (amount: number) => formatAmount(amount, i18n.language),
    },
    {
      title: t('fields.status'),
      dataIndex: 'status',
      render: (status: GoodsReceiptSummary['status']) => <GoodsReceiptStatusTag status={status} />,
    },
    {
      title: t('fields.actions'),
      key: 'actions',
      render: (_, record) => (
        <Space size="small">
          <Tooltip title={t('actions.view')}>
            <Button
              type="text"
              icon={<EyeOutlined aria-hidden="true" />}
              aria-label={t('actions.view')}
              onClick={() => onView(record.id)}
            />
          </Tooltip>
          {canWrite && record.status === 'DRAFT' ? (
            <>
              <Tooltip title={t('actions.edit')}>
                <Button
                  type="text"
                  icon={<EditOutlined aria-hidden="true" />}
                  aria-label={t('actions.edit')}
                  onClick={() => onEdit(record.id)}
                />
              </Tooltip>
              <Tooltip title={t('actions.delete')}>
                <Button
                  type="text"
                  danger
                  icon={<DeleteOutlined aria-hidden="true" />}
                  aria-label={t('actions.delete')}
                  onClick={() => onDelete(record)}
                />
              </Tooltip>
            </>
          ) : null}
        </Space>
      ),
    },
  ];

  return (
    <DataTable<GoodsReceiptSummary>
      rowKey="id"
      columns={columns}
      data={data}
      loading={loading}
      onPageChange={onPageChange}
    />
  );
}
