import { Card, Col, Row, Skeleton, Statistic } from 'antd';
import { useTranslation } from 'react-i18next';
import type { GoodsReceiptKpi, GoodsReceiptStatus } from '../types/goodsReceipt.types';

interface GoodsReceiptKpiCardsProps {
  data?: GoodsReceiptKpi;
  loading: boolean;
  activeStatus?: GoodsReceiptStatus;
  onSelectStatus: (status?: GoodsReceiptStatus) => void;
}

function formatCurrency(value: number, language: string): string {
  const locale = language.startsWith('vi') ? 'vi-VN' : 'en-US';
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
}

// @req(REQ-GRN-002)
export function GoodsReceiptKpiCards({
  data,
  loading,
  activeStatus,
  onSelectStatus,
}: GoodsReceiptKpiCardsProps) {
  const { t, i18n } = useTranslation('grn');

  const cards: Array<{
    key: string;
    label: string;
    value: number | string;
    status?: GoodsReceiptStatus;
    clickable: boolean;
  }> = [
    { key: 'total', label: t('kpi.total'), value: data?.totalCount ?? 0, clickable: true },
    {
      key: 'draft',
      label: t('kpi.draft'),
      value: data?.draftCount ?? 0,
      status: 'DRAFT',
      clickable: true,
    },
    {
      key: 'confirmed',
      label: t('kpi.confirmed'),
      value: data?.confirmedCount ?? 0,
      status: 'CONFIRMED',
      clickable: true,
    },
    {
      key: 'cancelled',
      label: t('kpi.cancelled'),
      value: data?.cancelledCount ?? 0,
      status: 'CANCELLED',
      clickable: true,
    },
    {
      key: 'monthValue',
      label: t('kpi.monthValue'),
      value: formatCurrency(data?.confirmedValueThisMonth ?? 0, i18n.language),
      clickable: false,
    },
  ];

  return (
    <Row gutter={[12, 12]}>
      {cards.map((card) => (
        <Col key={card.key} xs={24} sm={12} md={8} lg={4} flex={card.key === 'monthValue' ? '1 1 200px' : undefined}>
          <Card size="small">
            {loading ? (
              <Skeleton active paragraph={{ rows: 1 }} />
            ) : card.clickable ? (
              <button
                type="button"
                onClick={() => onSelectStatus(card.status)}
                aria-pressed={card.status !== undefined && activeStatus === card.status}
                style={{
                  background: 'transparent',
                  border: 'none',
                  padding: 0,
                  width: '100%',
                  textAlign: 'left',
                  cursor: 'pointer',
                }}
              >
                <Statistic title={card.label} value={card.value} />
              </button>
            ) : (
              <Statistic title={card.label} value={card.value} />
            )}
          </Card>
        </Col>
      ))}
    </Row>
  );
}
