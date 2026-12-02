import { destroySession } from "@/lib/auth";
import { errorResponse, ok, verifyMutation } from "@/lib/http";

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    await destroySession();
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}