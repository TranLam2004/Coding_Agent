# A2.2 — Coding Guideline Frontend (React + TypeScript)

> **Owner:** FE Lead | **Version:** 1.0.0

## 1. Component & TypeScript
* 100% functional components với TypeScript `strict: true`. **Cấm** dùng `any` (dùng `unknown` + type guard nếu cần).
* Tách rõ **Container Page** (`pages/*Page.tsx` quản lý query/mutation/routing) và **Presentational Component** (`components/*.tsx` nhận props).
* Mỗi component không quá 200 dòng; nếu dài hơn phải tách sub-component.

## 2. Gọi API & State Management (TanStack Query)
* **Bắt buộc** gọi API thông qua `httpClient` tại `src/shared/api/httpClient.ts` (cấm gọi trực tiếp `fetch` hoặc `axios.create` mới).
* Đóng gói mọi API call vào `features/<feature>/api/<feature>Api.ts`.
* Đóng gói mọi query/mutation vào custom hooks (`usePurchaseOrderList`, `useCreatePurchaseOrder`) sử dụng Query Key factory chuẩn:
  ```ts
  export const purchaseOrderKeys = {
    all: ['purchase-orders'] as const,
    list: (params: PurchaseOrderSearchParams) => [...purchaseOrderKeys.all, 'list', params] as const,
    detail: (id: string) => [...purchaseOrderKeys.all, 'detail', id] as const,
  };
  ```
* Khi mutation thành công (`create`/`update`/`approve`/`cancel`), bắt buộc `queryClient.invalidateQueries({ queryKey: purchaseOrderKeys.all })`.

## 3. Form & Validation
* Dùng `react-hook-form` kết hợp `zod` (`zodResolver`) định nghĩa tại `schemas/<feature>Schema.ts`.
* Hiển thị lỗi validation ngay dưới từng field của Ant Design `<Form.Item validateStatus={error ? 'error' : ''} help={error?.message}>`.
* Nút Submit phải có `loading={isPending}` và disable khi đang gọi API để chống double-submit.

## 4. i18n & Styling
* **Cấm hardcode** chuỗi văn bản hiển thị (label, button, error message, toast). Mọi text phải đi qua `useTranslation('<feature>')` và khai báo đủ trong `locales/vi.json` và `locales/en.json`.
* Sử dụng Ant Design 5 components & design tokens (`theme.useToken()`). Hạn chế inline style phức tạp; dùng `Space`, `Row`, `Col`, `Card` chuẩn của AntD.

## 5. Truy vết Requirement ID
* Mọi Page/Component/Hook hiện thực yêu cầu nghiệp vụ phải có comment `// @req(REQ-XX-NNN)`.
