import { errorResponse, fail, ok } from "@/lib/http";
import { inboundPayloadTooLarge, receiveAgentWebhook } from "@/lib/agents";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string; token: string }> }) {
  try {
    if (inboundPayloadTooLarge(request)) return fail(413, "Webhook payload มีขนาดใหญ่เกินไป");
    const { id, token } = await params;
    let payload: unknown;
    try {
      payload = await request.json();
    } catch {
      return fail(400, "Webhook ต้องส่ง JSON payload");
    }
    return ok(await receiveAgentWebhook(id, token, payload));
  } catch (error) {
    return errorResponse(error);
  }
}
