# Golden Sample FE — `Customer` (React 18 + TypeScript + AntD 5)

> **Owner:** FE Lead | **Version:** 1.0.0

## 1. API Client (`features/customer/api/customerApi.ts`)
```ts
import { httpClient } from '@/shared/api/httpClient';
import type { PageResponse } from '@/shared/types/pagination';
import type { CreateCustomerPayload, Customer, CustomerSearchParams } from '../types/customer.types';

export const customerApi = {
  search: (params: CustomerSearchParams) =>
    httpClient.get<PageResponse<Customer>>('/api/v1/customers', { params }),
  create: (payload: CreateCustomerPayload) =>
    httpClient.post<Customer>('/api/v1/customers', payload),
};
```

## 2. TanStack Query Hooks (`features/customer/hooks/useCustomers.ts`)
```ts
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { customerApi } from '../api/customerApi';
import type { CreateCustomerPayload, CustomerSearchParams } from '../types/customer.types';

export const customerKeys = {
  all: ['customers'] as const,
  list: (params: CustomerSearchParams) => [...customerKeys.all, 'list', params] as const,
};

// @req(REQ-CUS-002)
export function useCustomerList(params: CustomerSearchParams) {
  return useQuery({
    queryKey: customerKeys.list(params),
    queryFn: () => customerApi.search(params),
  });
}

// @req(REQ-CUS-001)
export function useCreateCustomer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateCustomerPayload) => customerApi.create(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: customerKeys.all }),
  });
}
```

## 3. Zod Schema & Form (`features/customer/components/CustomerForm.tsx`)
```tsx
import { zodResolver } from '@hookform/resolvers/zod';
import { Button, Form, Input } from 'antd';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

const customerSchema = z.object({
  customerCode: z.string().trim().min(1).max(32),
  name: z.string().trim().min(1).max(200),
  taxCode: z.string().trim().max(32).optional(),
});

export type CustomerFormValues = z.infer<typeof customerSchema>;

// @req(REQ-CUS-001)
export function CustomerForm({ onSubmit, isPending }: { onSubmit: (v: CustomerFormValues) => void; isPending: boolean }) {
  const { t } = useTranslation('customer');
  const { control, handleSubmit } = useForm<CustomerFormValues>({ resolver: zodResolver(customerSchema) });

  return (
    <Form layout="vertical" onFinish={handleSubmit(onSubmit)}>
      <Controller
        name="customerCode"
        control={control}
        render={({ field, fieldState }) => (
          <Form.Item label={t('fields.customerCode')} required validateStatus={fieldState.error ? 'error' : ''} help={fieldState.error?.message}>
            <Input {...field} maxLength={32} />
          </Form.Item>
        )}
      />
      <Controller
        name="name"
        control={control}
        render={({ field, fieldState }) => (
          <Form.Item label={t('fields.name')} required validateStatus={fieldState.error ? 'error' : ''} help={fieldState.error?.message}>
            <Input {...field} maxLength={200} />
          </Form.Item>
        )}
      />
      <Button type="primary" htmlType="submit" loading={isPending}>
        {t('actions.save')}
      </Button>
    </Form>
  );
}
```

## 4. List Page (`features/customer/pages/CustomerListPage.tsx`)
```tsx
import { useState } from 'react';
import { Button, Input, Space } from 'antd';
import { useTranslation } from 'react-i18next';
import { DataTable } from '@/shared/components/DataTable';
import { PageContainer } from '@/shared/components/PageContainer';
import { StatusTag } from '@/shared/components/StatusTag';
import { useCustomerList } from '../hooks/useCustomers';
import type { Customer } from '../types/customer.types';

const STATUS_COLORS = { ACTIVE: 'success', INACTIVE: 'default' } as const;

// @req(REQ-CUS-002)
export function CustomerListPage() {
  const { t } = useTranslation('customer');
  const [params, setParams] = useState({ keyword: '', page: 0, size: 20 });
  const { data, isLoading } = useCustomerList(params);

  return (
    <PageContainer title={t('pages.listTitle')}>
      <Space style={{ marginBottom: 16 }}>
        <Input.Search
          placeholder={t('filters.keywordPlaceholder')}
          onSearch={(keyword) => setParams((p) => ({ ...p, keyword, page: 0 }))}
        />
      </Space>
      <DataTable<Customer>
        rowKey="id"
        loading={isLoading}
        data={data}
        onPageChange={(page, size) => setParams((p) => ({ ...p, page, size }))}
        columns={[
          { title: t('fields.customerCode'), dataIndex: 'customerCode' },
          { title: t('fields.name'), dataIndex: 'name' },
          {
            title: t('fields.status'),
            dataIndex: 'status',
            render: (status: string) => <StatusTag status={status} colorMap={STATUS_COLORS} label={t(`status.${status}`)} />,
          },
        ]}
      />
    </PageContainer>
  );
}
```

## 5. i18n Locales (`locales/vi.json` & `locales/en.json`)
```json
// locales/vi.json
{
  "pages": { "listTitle": "Quản lý Khách hàng" },
  "fields": { "customerCode": "Mã khách hàng", "name": "Tên khách hàng", "status": "Trạng thái" },
  "filters": { "keywordPlaceholder": "Tìm theo mã hoặc tên..." },
  "status": { "ACTIVE": "Hoạt động", "INACTIVE": "Ngưng hoạt động" },
  "actions": { "save": "Lưu" }
}
```
