export type GoodsReceiptStatus = 'DRAFT' | 'CONFIRMED' | 'CANCELLED';

export interface GoodsReceiptSummary {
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

export interface GoodsReceiptKpi {
  totalCount: number;
  draftCount: number;
  confirmedCount: number;
  cancelledCount: number;
  confirmedValueThisMonth: number;
}

export interface GoodsReceiptSearchParams {
  keyword?: string;
  status?: GoodsReceiptStatus;
  supplierId?: string;
  warehouseId?: string;
  fromDate?: string;
  toDate?: string;
  page: number;
  size: number;
}

export interface FilterOption {
  id: string;
  name: string;
  status: 'ACTIVE' | 'INACTIVE';
}
