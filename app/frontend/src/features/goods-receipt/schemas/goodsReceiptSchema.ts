import { z } from 'zod';

// @req(REQ-GRN-001)
export const goodsReceiptFilterSchema = z
  .object({
    keyword: z.string().trim().max(100, 'grn.validation.keywordMax').optional(),
    status: z.enum(['DRAFT', 'CONFIRMED', 'CANCELLED']).optional(),
    supplierId: z.string().uuid('grn.validation.invalidUuid').optional(),
    warehouseId: z.string().uuid('grn.validation.invalidUuid').optional(),
    fromDate: z.string().optional(),
    toDate: z.string().optional(),
  })
  .refine(
    (data) => {
      if (!data.fromDate || !data.toDate) {
        return true;
      }
      return data.fromDate <= data.toDate;
    },
    {
      message: 'grn.validation.invalidDateRange',
      path: ['toDate'],
    },
  );

export type GoodsReceiptFilterValues = z.infer<typeof goodsReceiptFilterSchema>;
