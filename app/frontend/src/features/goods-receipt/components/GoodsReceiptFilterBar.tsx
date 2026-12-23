import { Button, Col, DatePicker, Form, Input, Row, Select, Space } from 'antd';
import dayjs from 'dayjs';
import { useMemo } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { zodResolver } from '@hookform/resolvers/zod';
import {
  goodsReceiptFilterSchema,
  type GoodsReceiptFilterValues,
} from '../schemas/goodsReceiptSchema';
import type { FilterOption } from '../types/goodsReceipt.types';

interface GoodsReceiptFilterBarProps {
  initialValues: GoodsReceiptFilterValues;
  suppliers: FilterOption[];
  warehouses: FilterOption[];
  onApply: (values: GoodsReceiptFilterValues) => void;
  onReset: () => void;
}

// @req(REQ-GRN-001)
export function GoodsReceiptFilterBar({
  initialValues,
  suppliers,
  warehouses,
  onApply,
  onReset,
}: GoodsReceiptFilterBarProps) {
  const { t } = useTranslation('grn');
  const { control, handleSubmit, reset, setValue, watch } = useForm<GoodsReceiptFilterValues>({
    resolver: zodResolver(goodsReceiptFilterSchema),
    values: initialValues,
  });

  const activeSuppliers = useMemo(
    () => suppliers.filter((item) => item.status === 'ACTIVE').map((item) => ({ value: item.id, label: item.name })),
    [suppliers],
  );
  const activeWarehouses = useMemo(
    () => warehouses.filter((item) => item.status === 'ACTIVE').map((item) => ({ value: item.id, label: item.name })),
    [warehouses],
  );

  const fromDate = watch('fromDate');
  const toDate = watch('toDate');

  const handleReset = () => {
    reset({});
    onReset();
  };

  return (
    <Form layout="vertical" onFinish={handleSubmit(onApply)}>
      <Row gutter={[12, 12]} align="bottom">
        <Col xs={24} md={6}>
          <Controller
            name="keyword"
            control={control}
            render={({ field, fieldState }) => (
              <Form.Item
                validateStatus={fieldState.error ? 'error' : ''}
                help={fieldState.error?.message ? t(fieldState.error.message) : undefined}
              >
                <Input
                  {...field}
                  value={field.value ?? ''}
                  maxLength={100}
                  allowClear
                  aria-label={t('filters.keywordPlaceholder')}
                  placeholder={t('filters.keywordPlaceholder')}
                />
              </Form.Item>
            )}
          />
        </Col>
        <Col xs={12} md={4}>
          <Controller
            name="status"
            control={control}
            render={({ field }) => (
              <Form.Item>
                <Select
                  {...field}
                  allowClear
                  aria-label={t('filters.status')}
                  placeholder={t('filters.status')}
                  options={[
                    { value: 'DRAFT', label: t('status.DRAFT') },
                    { value: 'CONFIRMED', label: t('status.CONFIRMED') },
                    { value: 'CANCELLED', label: t('status.CANCELLED') },
                  ]}
                />
              </Form.Item>
            )}
          />
        </Col>
        <Col xs={12} md={4}>
          <Controller
            name="supplierId"
            control={control}
            render={({ field }) => (
              <Form.Item>
                <Select
                  {...field}
                  showSearch
                  allowClear
                  optionFilterProp="label"
                  aria-label={t('filters.supplier')}
                  placeholder={t('filters.supplier')}
                  options={activeSuppliers}
                />
              </Form.Item>
            )}
          />
        </Col>
        <Col xs={12} md={4}>
          <Controller
            name="warehouseId"
            control={control}
            render={({ field }) => (
              <Form.Item>
                <Select
                  {...field}
                  showSearch
                  allowClear
                  optionFilterProp="label"
                  aria-label={t('filters.warehouse')}
                  placeholder={t('filters.warehouse')}
                  options={activeWarehouses}
                />
              </Form.Item>
            )}
          />
        </Col>
        <Col xs={24} md={6}>
          <Form.Item>
            <DatePicker.RangePicker
              style={{ width: '100%' }}
              format="YYYY-MM-DD"
              value={[fromDate ? dayjs(fromDate) : null, toDate ? dayjs(toDate) : null]}
              aria-label={t('filters.receiptDateRange')}
              onChange={(dates) => {
                setValue('fromDate', dates?.[0] ? dates[0].format('YYYY-MM-DD') : undefined);
                setValue('toDate', dates?.[1] ? dates[1].format('YYYY-MM-DD') : undefined);
              }}
            />
          </Form.Item>
        </Col>
      </Row>
      <Row justify="end">
        <Space>
          <Button type="primary" htmlType="submit">
            {t('filters.search')}
          </Button>
          <Button htmlType="button" onClick={handleReset}>
            {t('filters.reset')}
          </Button>
        </Space>
      </Row>
    </Form>
  );
}
