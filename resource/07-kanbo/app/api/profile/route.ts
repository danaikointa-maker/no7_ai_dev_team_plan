import { z } from "zod";
import { publicUser, requireUser } from "@/lib/auth";
import { now, run } from "@/lib/db";
import { body, errorResponse, ok, verifyMutation } from "@/lib/http";

const schema = z.object({
  name: z.string().trim().min(2).max(80).optional(),
  title: z.string().trim().max(100).optional(),
  tone: z.enum(["peach", "mint", "sky", "lilac", "butter", "rose"]).optional(),
  capacityHours: z.number().int().min(1).max(80).optional(),
});

export async function PATCH(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    const fields: string[] = [];
    const values: unknown[] = [];
    for (const [key, column] of Object.entries({ name: "name", title: "title", tone: "tone", capacityHours: "capacity_hours" })) {
      if (key in input) {
        fields.push(`${column}=?`);
        values.push(input[key as keyof typeof input]);
      }
    }
    if (fields.length) {
      fields.push("updated_at=?");
      values.push(now(), user.id);
      await run(`UPDATE users SET ${fields.join(",")} WHERE id=?`, values);
    }
    const updated = { ...user, ...input, avatar_url: user.avatar_url, capacity_hours: input.capacityHours ?? user.capacity_hours };
    return ok({ user: publicUser(updated) });
  } catch (error) {
    return errorResponse(error);
  }
}