# A3.5 — Shared Frontend Components & HTTP Client (`frontend/src/shared/`)

> **Owner:** FE Lead | **Version:** 3.4.2

> **QUY TẮC:** Các module nghiệp vụ (`src/features/*`) bắt buộc tái sử dụng các component và tiện ích dùng chung dưới đây; không tự viết lại wrapper HTTP hoặc bảng phân trang mới và không tự ý sửa thư mục `src/shared/` khi làm feature task.

## 1. HTTP Client (`src/shared/api/httpClient.ts`)
Axios instance chuẩn đã cấu hình sẵn `baseURL`, tự động gắn `Authorization: Bearer <token>`, tự unwrap `ApiResponse<T>.data`, và map lỗi `ApiErrorResponse` sang `GeoApiError`.
```ts
export interface GeoApiError {
  status: number;
  code: string;          // VD: "GEO-400", "GEO-403", "GEO-409-LOCK", "GEO-422-STATE"
  message: string;
  traceId: string;
  details?: Array<{ field: string; message: string }>;
}

export const httpClient: {
  get<T>(url: string, config?: AxiosRequestConfig): Promise<T>;
  post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T>;
  put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T>;
  delete<T>(url: string, config?: AxiosRequestConfig): Promise<T>;
};
```

## 2. Shared Types (`src/shared/types/pagination.ts`)
```ts
export interface PageResponse<T> {
  items: T[];
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
}
```

## 3. Auth & Permission Hook (`src/shared/hooks/useAuthPermissions.ts`)
```ts
export interface AuthContextState {
  currentUserId: string;
  authorities: string[];
  hasAuthority: (authority: string) => boolean;
}
export function useAuthPermissions(): AuthContextState;
```

## 4. Shared UI Components (`src/shared/components/`)

| Component | Import Path | Props chính | Mục đích |
| --- | --- | --- | --- |
| `PageContainer` | `@/shared/components/PageContainer` | `title: string`, `extra?: ReactNode`, `breadcrumb?: BreadcrumbItem[]`, `children: ReactNode` | Khung trang chuẩn có header, breadcrumb và khu vực nút hành động góc phải |
| `DataTable<T>` | `@/shared/components/DataTable` | `rowKey: keyof T`, `columns: ColumnsType<T>`, `data?: PageResponse<T>`, `loading: boolean`, `onPageChange: (page: number, size: number) => void` | Bảng AntD chuẩn hóa phân trang server-side `0-based` ↔ `1-based` |
| `StatusTag` | `@/shared/components/StatusTag` | `status: string`, `colorMap: Record<string, TagProps['color']>`, `label: string` | Hiển thị tag trạng thái đồng bộ màu sắc |
| `ConfirmModal` | `@/shared/components/ConfirmModal` | `open: boolean`, `title: string`, `description?: string`, `confirmLoading: boolean`, `danger?: boolean`, `onConfirm: () => void`, `onCancel: () => void`, `children?: ReactNode` | Modal xác nhận hành động (hỗ trợ gắn thêm Form nhập lý do hủy bên trong `children`) |
