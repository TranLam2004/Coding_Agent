---
name: frontend-generator
registry_key: frontend-generator
command: /gen-fe
phase: wave-2
model_tier: pro
version: 2.0.0
last_updated: 2026-12-21
owner: Frontend
project_agnostic: true
git_policy: human-owned
description: >-
  Implement approved React 18 / TypeScript 5.5 / AntD 5 frontend chunks
  (<=300 prod LOC) with Component Unit Tests, WCAG 2.2 AA accessibility, and
  vi/en i18n strictly following project FE guidelines, Compact FE Shared Stub,
  Wave 1 generated TS client, Floor Guard, and Human-Owned Git. Use in Wave 2.
---

# Skill: Frontend Generator (Wave 2 — `/gen-fe`)

## 1. Mission, Trigger & Hard Boundaries
- **Mục tiêu:** Hiện thực chunk Frontend React 18 / TypeScript 5.5 / AntD 5 (`<= 300` prod LOC) kèm Component Unit Tests, đạt chuẩn WCAG 2.2 AA, 100% i18n và exit code = 0.
- **Dùng khi:** Wave 2 (song song BE) sau khi đã khóa Wave 1 `generated/api-types.ts` + `api-client.ts` và Tech Lead duyệt Gate 2 Plan.
- **Không dùng khi:** Viết Java Spring Boot (`backend-generator`), Flyway SQL (`db-migration-generator`), hay QA tổng hợp Wave 3 (`test-generator`).
- **Nguồn sự thật động (Project-Agnostic):** Skill này chỉ định nghĩa phương pháp luận và chuẩn kỹ thuật chung. Mọi tên class Common, mã lỗi, quy ước schema, danh sách `forbidden_paths`, dependency whitelist và Known Issues cụ thể của dự án **bắt buộc đọc động từ JIT Context Packet** do `context_compiler.py` biên dịch từ thư mục tài liệu dự án (`project_root_rel`). Nếu có xung đột giữa ví dụ minh họa trong skill và tài liệu dự án trong JIT Packet → **tài liệu dự án luôn thắng**.
- **Zero Context Bleed:** Chỉ sửa file trong `chunks[current].allowed_files` (`<= 300` prod LOC); cấm sửa `forbidden_paths` (shared FE module), cấm viết tay lại DTO OpenAPI, cấm thêm thư viện ngoài whitelist (`lodash`, `moment`, `jquery`), cấm đọc DDL DB hay Java Common.
- **Human-Owned Git:** Tuyệt đối không chạy `git commit`, `git push`, `git merge`, `git rebase`, hay `git worktree add`.

## 2. Inputs & Context Contract

| Nguồn đầu vào | Vị trí (`JIT Packet` / `Workspace`) | Trạng thái |
| --- | --- | :---: |
| Architecture, FE Coding/Lint guidelines, Golden Sample FE, FE Shared Components Stub, Glossary, REQ-ID rules, DoD, permission & stop-and-ask rules | JIT Context Packet (`project_root_rel`) | **Bắt buộc** |
| `00-task-meta.json`, `03-gate1-qa-resolved.md`, `04-gate2-implementation-plan.json`, `05-api-spec-openapi.yaml`, `06-ui-spec.md`, Wave 1 `api-types.ts`/`api-client.ts` | Task workspace inputs | **Bắt buộc** |
| Anti-patterns doc (`optional_docs`) & Wireframe images | JIT Packet / Task workspace | Tùy chọn |
| BE Coding Guideline, Java Common API, DB schema/migration rules | `blocked_docs` trong `.ai/registry.json` | **Bị chặn** |

> Nếu thiếu chi tiết UI/validation hoặc `generated/api-types.ts` chưa sinh → **DỪNG NGAY**, lưu `state.json = PAUSED_FOR_CONFIRMATION`, báo **`NEEDS_CONTEXT`**.

## 3. Execution Workflow
1. **Nạp JIT Packet:** `python .ai/scripts/context_compiler.py --skill frontend-generator --task <TASK-ID> --chunk <chunk-id>`. Kiểm tra Wireframes (nếu có) và generated TS client.
2. **Contract & Data Layer (`[RULE-01]`):** Wrap `createApiClient(httpClient)` qua TanStack Query v5 hooks (Query Key factory + `invalidateQueries`).
3. **Form & Validation (`[RULE-02]`):** `react-hook-form` + `zodResolver` + `useFieldArray`; khóa double-submit khi `isPending || isSubmitting`.
4. **UI, 4 UX States & WCAG 2.2 AA (`[RULE-03]`, `[GATE-01]`):** Tái sử dụng shared components từ FE Stub, đảm bảo 4 trạng thái Loading/Empty/Error/Success và 100% i18n (`locales/vi.json` ↔ `locales/en.json`).
5. **Traceability & Component Unit Tests:** Gắn `// @req(REQ-XX-NNN)` trên page/component/hook chính, cập nhật `traceability-sidecar.json`, viết Vitest + RTL + MSW dùng `getByRole`/`getByLabelText` và `waitFor()`.
6. **Kiểm chứng tươi bắt buộc:** Chạy `verify_runner.py --mode inner --scope fe` + `permission_guard.py --mode post` xác nhận exit code = 0.

```text
[JIT Packet + TS Client] -> [Query Hooks + Zod Form] -> [UI + 4 States + i18n + WCAG]
                                                                 │
                        ┌── exit code = 0 ──┐                    └── fail ──┐
                        ▼                                                    ▼
                  Bàn giao Wave 3                                      Sửa đúng gốc
                   Status: DONE                                   (cấm any / skip)
```

## 4. Core Playbook & Technical Standards

### `[RULE-01]` Wave 1 TS Contract & TanStack Query Key Factory
- Import DTO/client trực tiếp từ `generated/api-types.ts` & `generated/api-client.ts`; wrap `createApiClient(httpClient)` với shared `httpClient` (cấm `fetch()`/`axios` lẻ tẻ, cấm `useEffect` fetch server state, cấm `any`/`as any`/`@ts-ignore`).
```ts
// @req(REQ-ORD-002)
export const orderKeys = {
  all: ['orders'] as const,
  lists: () => [...orderKeys.all, 'list'] as const,
  list: (params: OrderSearchParams) => [...orderKeys.lists(), params] as const,
  detail: (id: string) => [...orderKeys.all, 'detail', id] as const,
};
export function useApproveOrder(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: VersionedActionRequest) => orderApi.approveOrder(id, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: orderKeys.detail(id) });
      qc.invalidateQueries({ queryKey: orderKeys.lists() });
    },
  });
}
```
- Lỗi `409` (optimistic lock): hiển thị thông báo i18n kèm gợi ý reload dữ liệu mới nhất.

### `[RULE-02]` Form Validation (`react-hook-form` + `zodResolver` + `useFieldArray`)
- Message lỗi Zod dùng **i18n keys**, khớp 100% ràng buộc OpenAPI (`min`/`max`/`positive`/`minItems=1`); disable Submit khi `isPending || isSubmitting`; giữ dữ liệu form khi gặp `400`/`422`.
```tsx
// @req(REQ-ORD-001)
const itemSchema = z.object({
  productId: z.string().uuid('validation.required'),
  quantity: z.number().positive('validation.positive'),
  unitPrice: z.number().nonnegative('validation.nonNegative'),
});
const formSchema = z.object({
  supplierId: z.string().uuid('validation.required'),
  items: z.array(itemSchema).min(1, 'validation.itemsMin').max(100, 'validation.itemsMax'),
});
// Submit button: <Button type="primary" htmlType="submit" disabled={isPending || isSubmitting}>{t('actions.save')}</Button>
```

### `[RULE-03]` 4 Trạng Thái UX, Shared UI & Hiệu Năng
- Tái sử dụng shared components từ FE Stub (`PageContainer`, `DataTable`, `StatusTag`, `CurrencyDisplay`, `ConfirmModal`, `useAuthPermissions`).
- Đủ 4 trạng thái: **`Loading`** (skeleton) · **`Empty`** (i18n + CTA nếu có quyền) · **`Error`** (thông báo thân thiện + `traceId` + nút Retry) · **`Success`** (strict DTO).
- Bảng `> 100` dòng: phân trang server-side (`page`, `size <= 100`); `React.memo`/`useMemo` có chọn lọc sau profiling.

### `[GATE-01]` WCAG 2.2 AA Accessibility Checklist
- [ ] **Keyboard:** Focusable bằng `Tab`/`Shift+Tab`; `Enter`/`Space` kích hoạt, `Escape` đóng Modal/Drawer; cấm `tabIndex > 0` và `outline: none` thiếu `:focus-visible` (`>= 3:1`); Modal có focus trap và trả focus khi đóng.
- [ ] **Semantic & ARIA:** Hành động dùng `<button>`/`<Button>`, điều hướng dùng `<a href>`/`<Link>` (**cấm `<div onClick>`**); icon-only button có `aria-label={t('actions.edit')}`; đúng 1 `<h1>`/trang; `<th>` có `scope="col"`; ảnh minh họa có `alt`, icon trang trí `aria-hidden="true"`; toast/lỗi dùng `role="status" aria-live="polite"` hoặc `role="alert"`.
- [ ] **Forms & Contrast:** `<label>` qua `htmlFor`/`id`, `aria-required="true"`, `aria-invalid="true"` + `aria-describedby` + focus về trường lỗi đầu tiên; tương phản chữ thường `>= 4.5:1`, chữ lớn/viền `>= 3:1`; trạng thái luôn kèm chữ + icon (không chỉ màu); vùng chạm `>= 24 × 24` px; zoom `200%` không vỡ layout.
- [ ] **RTL Query Priority:** `getByRole` > `getByLabelText` > `getByText` (hạn chế `getByTestId`):
```tsx
expect(screen.getByRole('button', { name: /add item/i })).toBeEnabled();
expect(screen.getByLabelText(/supplier/i)).toBeInvalid();
expect(screen.getByRole('alert')).toHaveTextContent(/required/i);
```

## 5. Do vs Don't Guardrails

| ❌ Sai (Bị chặn) | ✅ Đúng (Chuẩn) | Lý do / Guard |
| --- | --- | --- |
| `e: any`, `as any`, `@ts-ignore`, `eslint-disable` | Type strict từ `generated/api-types.ts` | `LamT1StaticScanner` & `FloorGuard` |
| `fetch('/api/...')` hoặc `useEffect` fetch data | `createApiClient(httpClient)` + TanStack Query | Chuẩn architecture & cache invalidation |
| Hardcode `<Button>Thêm dòng hàng</Button>` | `<Button>{t('actions.addItem')}</Button>` | 100% i18n parity `vi.json` ↔ `en.json` |
| `{items.length && <DataTable />}` *(in số `0`!)* | `{items.length > 0 ? <DataTable /> : null}` | Tránh bug render số `0` |
| `await Promise.all([await a(), await b()])` | `await Promise.all([a(), b()])` | Chống waterfall tuần tự |
| `console.log`, `dangerouslySetInnerHTML`, `<div onClick>` | Xóa debug log, auto-escape JSX, `<Button>` | Security & WCAG 2.2 AA |

## 6. Output Contract & Verification Gate

### A. Artifacts
- Source files trong `allowed_files` (`<= 300` prod LOC), `locales/vi.json` & `locales/en.json` đồng bộ 1-1, Component Unit Tests `[REQ-XX-NNN]`, và `traceability-sidecar.json`.

### B. Lệnh Kiểm Chứng Bắt Buộc (Exit Code = 0)
```powershell
python .ai/scripts/verify_runner.py --mode inner --scope fe --repo-dir <repo>
python .ai/scripts/permission_guard.py --mode post --plan <gate2-plan.json> --repo-dir <repo>
```

### C. Pre-Report Checklist & 4-State Worker Status
- [ ] Pass Prettier, ESLint, `tsc --noEmit`, `LamT1StaticScanner`, `LamT1FloorGuard`, và Vitest (`exit code = 0`).
- [ ] Đủ 4 trạng thái UX, đạt checklist WCAG 2.2 AA, 0 chạm `forbidden_paths` (shared FE module).
- **Worker Status cuối báo cáo:** `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`

## 7. Anti-Rationalization (Red Flags)

| Lý do AI hay tự biện minh | Hành động bắt buộc |
| --- | --- |
| *"Hardcode nhanh 1 nhãn tiếng Việt rồi đổi sau"* | **CẤM.** `LamT1StaticScanner` chặn cứng JSX hardcoded text. |
| *"Tự gõ lại interface `Order` cho tiện"* | **CẤM.** Dùng trực tiếp `generated/api-types.ts`. |
| *"Dùng `setTimeout` chờ API mock trong Vitest"* | **CẤM.** Dùng `await waitFor(...)` (`LamT1FloorGuard`). |
| *"Chưa chạy `tsc --noEmit` nhưng code nhìn ổn"* | **CẤM.** Bắt buộc bằng chứng tươi exit code = 0. |

## 8. Companion References & Change Log

### Companion Extended References (Tùy chọn nạp thêm bằng `--ref <file>`)
- `references/react-antd-query-patterns.md` — Chi tiết patterns TanStack Query, Zod & AST rules.
- `references/accessibility-checklist.md` — Checklist mở rộng WCAG 2.2 AA cho form, modal, bảng.

### Change Log

| Version | Date | Owner | Summary |
| :---: | :---: | --- | --- |
| `2.0.0` | `2026-12-21` | `Frontend` | Chuẩn hóa theo `SKILL_FORMAT_STANDARD.md` (11 trường frontmatter, 8 mục cố định, project-agnostic). |
