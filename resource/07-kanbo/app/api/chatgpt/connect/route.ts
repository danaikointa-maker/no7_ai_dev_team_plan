import { z } from "zod";
import { AuthError, requireUser } from "@/lib/auth";
import { startChatGPTConnect } from "@/lib/chatgpt";
import { body, errorResponse, ok, verifyMutation } from "@/lib/http";
import { rateLimit } from "@/lib/rate-limit";

const connectSchema = z.object({
  returnTo: z.string().max(2_000).optional(),
});

/** Creates a short-lived, session-bound PKCE transaction and returns OpenAI's URL. */
export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    if (!(await rateLimit(`${user.id}:chatgpt-connect`, 10, 3600))) throw new AuthError(429, "เชื่อมต่อ ChatGPT บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    const input = await body(request, connectSchema);
    return ok(await startChatGPTConnect(user.id, input.returnTo));
  } catch (error) {
    return errorResponse(error);
  }
}
