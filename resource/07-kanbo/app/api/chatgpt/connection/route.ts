import { requireUser } from "@/lib/auth";
import { disconnectChatGPT, getChatGPTConnectionStatus } from "@/lib/chatgpt";
import { errorResponse, ok, verifyMutation } from "@/lib/http";

export async function GET() {
  try {
    const user = await requireUser();
    return ok(await getChatGPTConnectionStatus(user.id));
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    return ok(await disconnectChatGPT(user.id));
  } catch (error) {
    return errorResponse(error);
  }
}
