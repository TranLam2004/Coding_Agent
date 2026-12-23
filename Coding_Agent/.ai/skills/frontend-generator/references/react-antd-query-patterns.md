# React 18 + TypeScript 5.5 + AntD 5 + TanStack Query Patterns

> **On-demand reference for `frontend-generator`.** Nạp khi triển khai API wrapper, Query hooks, Zod forms, pages/components, i18n, hoặc sửa lỗi `LamT1StaticScanner`.

## 1. Dùng Wave 1 Generated Contract (Không Viết Tay DTO)
- Import types & client trực tiếp từ `generated/api-types.ts` và `generated/api-client.ts` đã sinh 0-token ở Wave 1.
- Wrap `createApiClient(httpClient)` với `src/shared/api/httpClient.ts` — **cấm gọi `fetch()` trực tiếp** hoặc `axios` lẻ tẻ trong `features/`.
- TypeScript `strict: true`: **cấm `any`, `as any`, `@ts-ignore`, `@ts-expect-error`, `eslint-disable`**.

## 2. TanStack Query Key Factory & Cache Invalidation
```ts
// @req(REQ-ORD-002)
export const poKeys = {
  all: ['orders'] as const,
  lists: () => [...poKeys.all, 'list'] as const,
  list: (params: OrderSearchParams) => [...poKeys.lists(), params] as const,
  detail: (id: string) => [...poKeys.all, 'detail', id] as const,
};

export function useApproveOrder(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: VersionedActionRequest) => poApi.approveOrder(id, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: poKeys.detail(id) });
      qc.invalidateQueries({ queryKey: poKeys.lists() });
    },
  });
}
```
- **Không** dùng `useEffect` + `useState` để fetch API server state.
- Khi xử lý lỗi `409` (optimistic lock), hiển thị thông báo i18n và gợi ý reload dữ liệu mới nhất.

## 3. Form & Validation (`react-hook-form` + `zodResolver`)
- Khai báo schema Zod khớp 100% ràng buộc OpenAPI (`min`, `max`, `positive`, `minItems=1`), thông báo lỗi dùng **i18n keys** (không hardcode tiếng Việt trong schema).
- Dùng `useFieldArray` cho danh sách dòng hàng động (`items[]`), tính tổng xem trước bằng helper thuần (không tin tổng từ FE khi gửi server).
- Disable nút Submit khi `isPending` để tránh double-submit; giữ nguyên dữ liệu form khi API trả `400`/`422`.

## 4. AntD 5 Shared Components, i18n & Các Bẫy AST Kinh Điển
- Tái sử dụng `PageContainer`, `DataTable`, `StatusTag`, `ConfirmModal`, `useAuthPermissions` (tuyệt đối **không sửa** `frontend/src/shared/**`).
- **100% i18n:** Mọi label, nút bấm, tiêu đề cột, message, empty state phải dùng `t('namespace.key')` và đồng bộ cả `locales/vi.json` lẫn `locales/en.json`.

| ❌ Lỗi (Bị `LamT1StaticScanner` chặn) | ✅ Cách viết đúng |
| --- | --- |
| `{items.length && <DataTable data={items} />}` *(render số `0`!)* | `{items.length > 0 ? <DataTable data={items} /> : null}` |
| `await Promise.all([await getA(), await getB()])` | `await Promise.all([getA(), getB()])` |
| `<a href="/a"><Link to="/b">Chi tiết</Link></a>` | Tách phẳng thành 2 phần tử riêng biệt |
| `console.log(data);` hoặc `console.error(err)` ngoài `catch` | Xóa debug log; chỉ dùng `console.error` trong `catch` / `ErrorBoundary` |
| `dangerouslySetInnerHTML={{ __html: note }}` | Render JSX text đã được React auto-escape |

## 5. Hiệu Năng & Trạng Thái UX Bắt Buộc
- Mọi trang phải có đủ 4 trạng thái: **Loading** (skeleton/spinner), **Empty** (`Empty` có nghĩa), **Error** (nút Retry + mã lỗi thân thiện), **Success**.
- Bảng lớn (> 100 dòng): luôn phân trang server-side (`page`, `size <= 100`); chỉ dùng `React.memo`/`useMemo` khi có profiling hoặc component con nặng.
- Gắn `// @req(REQ-XX-NNN)` trên page/component/hook chính.
