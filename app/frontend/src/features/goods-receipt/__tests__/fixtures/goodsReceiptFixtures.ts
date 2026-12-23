// Mirrors Wave 1 generated/api-types.ts (SCR-GRN-001) — zero PII, zero secrets.
export type GoodsReceiptStatus = 'DRAFT' | 'CONFIRMED' | 'CANCELLED';

export interface GoodsReceiptSummaryResponse {
  id: string;
  grnNumber: string;
  referenceDocNo?: string | null;
  supplierId: string;
  supplierName: string;
  warehouseId: string;
  warehouseName: string;
  receiptDate: string;
  totalAmount: number;
  itemCount: number;
  status: GoodsReceiptStatus;
  version: number;
  createdBy: string;
  createdAt: string;
}

export interface GoodsReceiptKpiResponse {
  totalCount: number;
  draftCount: number;
  confirmedCount: number;
  cancelledCount: number;
  confirmedValueThisMonth: number;
}

export interface PageGoodsReceiptSummary {
  items: GoodsReceiptSummaryResponse[];
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
}

export interface ApiResponseGoodsReceiptPage {
  success: boolean;
  data: PageGoodsReceiptSummary;
}

export interface ApiResponseGoodsReceiptSummary {
  success: boolean;
  data: GoodsReceiptKpiResponse;
}

export interface ApiErrorResponse {
  code: string;
  message: string;
  traceId?: string | null;
}

export const mockDraftGoodsReceiptItem = {
  id: '44444444-4444-4444-4444-444444444401',
  grnNumber: 'GRN-202612-0001',
  referenceDocNo: 'PO-202612-001',
  supplierId: '11111111-1111-1111-1111-111111111101',
  supplierName: 'Acme Supply',
  warehouseId: '22222222-2222-2222-2222-222222222201',
  warehouseName: 'Kho HCM',
  receiptDate: '2026-12-22',
  totalAmount: 12500000,
  itemCount: 1,
  status: 'DRAFT',
  version: 0,
  createdBy: 'warehouse-test-01',
  createdAt: '2026-12-22T01:30:00Z',
} satisfies GoodsReceiptSummaryResponse;

export const mockConfirmedGoodsReceiptItem = {
  id: '44444444-4444-4444-4444-444444444402',
  grnNumber: 'GRN-202612-0002',
  referenceDocNo: 'PO-202612-002',
  supplierId: '11111111-1111-1111-1111-111111111102',
  supplierName: 'Global Tech',
  warehouseId: '22222222-2222-2222-2222-222222222202',
  warehouseName: 'Kho HN',
  receiptDate: '2026-12-21',
  totalAmount: 8200000.45,
  itemCount: 1,
  status: 'CONFIRMED',
  version: 1,
  createdBy: 'warehouse-test-01',
  createdAt: '2026-12-21T07:00:00Z',
} satisfies GoodsReceiptSummaryResponse;

export const mockCancelledGoodsReceiptItem = {
  id: '44444444-4444-4444-4444-444444444405',
  grnNumber: 'GRN-202612-0005',
  referenceDocNo: 'PO-202612-005',
  supplierId: '11111111-1111-1111-1111-111111111101',
  supplierName: 'Acme Supply',
  warehouseId: '22222222-2222-2222-2222-222222222201',
  warehouseName: 'Kho HCM',
  receiptDate: '2026-12-10',
  totalAmount: 3000000,
  itemCount: 1,
  status: 'CANCELLED',
  version: 1,
  createdBy: 'warehouse-test-01',
  createdAt: '2026-12-10T06:00:00Z',
} satisfies GoodsReceiptSummaryResponse;

export const mockGoodsReceiptPageResponse = {
  success: true,
  data: {
    items: [
      mockDraftGoodsReceiptItem,
      mockConfirmedGoodsReceiptItem,
      mockCancelledGoodsReceiptItem,
    ],
    page: 0,
    size: 20,
    totalElements: 3,
    totalPages: 1,
  },
} satisfies ApiResponseGoodsReceiptPage;

export const mockGoodsReceiptEmptyPageResponse = {
  success: true,
  data: {
    items: [],
    page: 0,
    size: 20,
    totalElements: 0,
    totalPages: 0,
  },
} satisfies ApiResponseGoodsReceiptPage;

export const mockGoodsReceiptKpiResponse = {
  success: true,
  data: {
    totalCount: 5,
    draftCount: 1,
    confirmedCount: 3,
    cancelledCount: 1,
    confirmedValueThisMonth: 20700001.0,
  },
} satisfies ApiResponseGoodsReceiptSummary;

export const mockGoodsReceiptError400 = {
  code: 'GEO-400',
  message: 'Invalid date range or pagination parameters',
  traceId: 'trace-grn-400',
} satisfies ApiErrorResponse;

export const mockGoodsReceiptError403 = {
  code: 'GEO-403',
  message: 'Missing required authority GRN_READ/GRN_WRITE',
  traceId: 'trace-grn-403',
} satisfies ApiErrorResponse;

export const mockGoodsReceiptError404 = {
  code: 'GEO-404',
  message: 'Goods receipt not found or already deleted',
  traceId: 'trace-grn-404',
} satisfies ApiErrorResponse;

export const mockGoodsReceiptError422 = {
  code: 'GEO-422-STATE',
  message: 'Cannot delete goods receipt unless status is DRAFT',
  traceId: 'trace-grn-422',
} satisfies ApiErrorResponse;

export const mockGoodsReceiptError500 = {
  code: 'GEO-500',
  message: 'Internal server error',
  traceId: 'tr-123',
} satisfies ApiErrorResponse;
