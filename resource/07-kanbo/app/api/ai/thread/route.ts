import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { many } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { generateThreadText } from "@/lib/ai";
import { rateLimit } from "@/lib/rate-limit";
import { accessThread } from "@/lib/threads";

const schema = z.object({ threadId: z.string().min(1), mode: z.enum(["summary", "draft"]) });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    const { thread } = await accessThread(user.id, input.threadId);
    if (!(await rateLimit(`${user.id}:ai-thread`, 40, 3600))) return fail(429, "ใช้งาน AI เกินขีดจำกัด กรุณาลองใหม่ภายหลัง");
    const messages = await many<{ senderName: string; body: string }>(
      `SELECT u.name AS senderName,m.body FROM messages m JOIN users u ON u.id=m.sender_id WHERE m.thread_id=? ORDER BY m.created_at DESC LIMIT 50`,
      [input.threadId],
    );
    const result = await generateThreadText(input.mode, String(thread.title), messages.reverse());
    return ok(result);
  } catch (error) {
    return errorResponse(error);
  }
}