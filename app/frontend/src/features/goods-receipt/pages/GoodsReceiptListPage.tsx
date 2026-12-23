import { PlusOutlined } from '@ant-design/icons';
import { Alert, Button, Card, Empty, message, Space } from 'antd';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { GeoApiError } from '@/shared/api/httpClient';
import { ConfirmModal } from '@/shared/components/ConfirmModal';
import { PageContainer } from '@/shared/components/PageContainer';
import { useAuthPermissions } from '@/shared/hooks/useAuthPermissions';
import { GoodsReceiptFilterBar } from '../components/GoodsReceiptFilterBar';
import { GoodsReceiptKpiCards } from '../components/GoodsReceiptKpiCards';
import { GoodsReceiptTable } from '../components/GoodsReceiptTable';
import { useDeleteGoodsReceipt } from '../hooks/useDeleteGoodsReceipt';
import { useGoodsReceiptList } from '../hooks/useGoodsReceiptList';
import { useGoodsReceiptSummary } from '../hooks/useGoodsReceiptSummary';
import type { GoodsReceiptFilterValues } from '../schemas/goodsReceiptSchema';
import type {
  FilterOption,
  GoodsReceiptSearchParams,
  GoodsReceiptStatus,
  GoodsReceiptSummary,
} from '../types/goodsReceipt.types';

function isValidStatus(value: string | null): value is GoodsReceiptStatus {
  return value === 'DRAFT' || value === 'CONFIRMED' || value === 'CANCELLED';
}

// @req(REQ-GRN-001, REQ-GRN-002, REQ-GRN-003)
export function GoodsReceiptListPage() {
  const { t } = useTranslation('grn');
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { hasAuthority } = useAuthPermissions();
  const canWrite = hasAuthority('GRN_WRITE');
  const [deleteTarget, setDeleteTarget] = useState<GoodsReceiptSummary | null>(null);

  const queryParams = useMemo<GoodsReceiptSearchParams>(() => {
    const rawStatus = searchParams.get('status');
    const page = Number(searchParams.get('page') ?? '0');
    const size = Number(searchParams.get('size') ?? '20');
    return {
      keyword: searchParams.get('keyword') ?? undefined,
      status: isValidStatus(rawStatus) ? rawStatus : undefined,
      supplierId: searchParams.get('supplierId') ?? undefined,
      warehouseId: searchParams.get('warehouseId') ?? undefined,
      fromDate: searchParams.get('fromDate') ?? undefined,
      toDate: searchParams.get('toDate') ?? undefined,
      page: Number.isFinite(page) && page >= 0 ? page : 0,
      size: Number.isFinite(size) && size >= 1 && size <= 100 ? size : 20,
    };
  }, [searchParams]);

  const listQuery = useGoodsReceiptList(queryParams);
  const summaryQuery = useGoodsReceiptSummary();
  const deleteMutation = useDeleteGoodsReceipt();

  const supplierOptions = useMemo<FilterOption[]>(() => [], []);
  const warehouseOptions = useMemo<FilterOption[]>(() => [], []);

  const updateUrlParams = (next: GoodsReceiptSearchParams) => {
    const params = new URLSearchParams();
    if (next.keyword) params.set('keyword', next.keyword);
    if (next.status) params.set('status', next.status);
    if (next.supplierId) params.set('supplierId', next.supplierId);
    if (next.warehouseId) params.set('warehouseId', next.warehouseId);
    if (next.fromDate) params.set('fromDate', next.fromDate);
    if (next.toDate) params.set('toDate', next.toDate);
    params.set('page', String(next.page));
    params.set('size', String(next.size));
    setSearchParams(params);
  };

  const handleApplyFilters = (values: GoodsReceiptFilterValues) => {
    updateUrlParams({
      ...values,
      keyword: values.keyword?.trim() || undefined,
      page: 0,
      size: queryParams.size,
    });
  };

  const handleResetFilters = () => {
    updateUrlParams({ page: 0, size: queryParams.size });
  };

  const handleRetry = () => {
    void listQuery.refetch();
    void summaryQuery.refetch();
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteMutation.mutateAsync(deleteTarget.id);
      message.success(t('messages.deleteSuccess'));
      setDeleteTarget(null);
    } catch {
      message.error(t('messages.deleteError'));
    }
  };

  const apiError = (listQuery.error ?? summaryQuery.error) as GeoApiError | null;
  const isEmpty = !listQuery.isLoading && !listQuery.isError && (listQuery.data?.items.length ?? 0) === 0;

  return (
    <PageContainer
      title={t('pages.listTitle')}
      extra={
        canWrite ? (
          <Button
            type="primary"
            icon={<PlusOutlined aria-hidden="true" />}
            onClick={() => navigate('/goods-receipts/new')}
          >
            {t('actions.create')}
          </Button>
        ) : null
      }
    >
      <Space direction="vertical" size="middle" style={{ width: '100%' }}>
        <GoodsReceiptKpiCards
          data={summaryQuery.data}
          loading={summaryQuery.isLoading}
          activeStatus={queryParams.status}
          onSelectStatus={(status) => updateUrlParams({ ...queryParams, status, page: 0 })}
        />

        <Card>
          <GoodsReceiptFilterBar
            initialValues={{
              keyword: queryParams.keyword,
              status: queryParams.status,
              supplierId: queryParams.supplierId,
              warehouseId: queryParams.warehouseId,
              fromDate: queryParams.fromDate,
              toDate: queryParams.toDate,
            }}
            suppliers={supplierOptions}
            warehouses={warehouseOptions}
            onApply={handleApplyFilters}
            onReset={handleResetFilters}
          />
        </Card>

        {apiError ? (
          <Alert
            type="error"
            role="alert"
            showIcon
            message={t('list.errorTitle')}
            description={
              <Space direction="vertical" size="small">
                <span>
                  {t('list.traceId')}: {apiError.traceId}
                </span>
                <Button onClick={handleRetry}>{t('actions.retry')}</Button>
              </Space>
            }
          />
        ) : isEmpty ? (
          <Card>
            <Empty description={t('list.empty')}>
              {canWrite ? (
                <Button type="primary" onClick={() => navigate('/goods-receipts/new')}>
                  {t('actions.create')}
                </Button>
              ) : null}
            </Empty>
          </Card>
        ) : (
          <Card>
            <GoodsReceiptTable
              data={listQuery.data}
              loading={listQuery.isLoading}
              canWrite={canWrite}
              onPageChange={(page, size) => updateUrlParams({ ...queryParams, page, size })}
              onView={(id) => navigate(`/goods-receipts/${id}`)}
              onEdit={(id) => navigate(`/goods-receipts/${id}/edit`)}
              onDelete={(record) => setDeleteTarget(record)}
            />
          </Card>
        )}
      </Space>

      <ConfirmModal
        open={deleteTarget !== null}
        title={t('deleteModal.title')}
        description={t('deleteModal.description', { grnNumber: deleteTarget?.grnNumber ?? '' })}
        confirmLoading={deleteMutation.isPending}
        danger
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </PageContainer>
  );
}
