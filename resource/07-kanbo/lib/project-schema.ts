import { z } from "zod";

export const PROJECT_TONES = ["peach", "mint", "sky", "lilac", "butter", "rose"] as const;
export const projectToneSchema = z.enum(PROJECT_TONES);

/**
 * Shared project-creation fields. Keep this server-side schema as the single
 * source of truth for direct Owner/Admin creation and reviewed agent proposals.
 */
export const projectCreateShape = {
  name: z.string().trim().min(1).max(100),
  keyPrefix: z.string().trim().toUpperCase().regex(/^[A-Z][A-Z0-9]{1,7}$/).default("KAN"),
  tone: projectToneSchema.default("peach"),
  sprint: z.string().trim().max(80).default("Sprint 1"),
  startDate: z.string().date().nullable().optional(),
  endDate: z.string().date().nullable().optional(),
};

export function hasValidProjectDateRange(input: { startDate?: string | null; endDate?: string | null }) {
  return !input.startDate || !input.endDate || input.startDate <= input.endDate;
}

export const projectCreateSchema = z.object(projectCreateShape).refine(hasValidProjectDateRange, {
  path: ["endDate"],
  message: "วันสิ้นสุดต้องไม่ก่อนวันเริ่มต้น",
});

export type ProjectCreateInput = z.infer<typeof projectCreateSchema>;
