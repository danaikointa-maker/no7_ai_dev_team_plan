import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { agentProviderSchema, deleteAgentConnection, isAgentManager, updateAgentConnection, validateConnectionConfig } from "@/lib/agents";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";

const updateSchema = z.object({
  name: z.string().trim().min(2).max(100).optional(),
  provider: agentProviderSchema.optional(),
  enabled: z.boolean().optional(),
  config: z.unknown().optional(),
  rotateInboundToken: z.boolean().optional(),
});

function webhookUrl(request: Request, connectionId: string, token: string | null) {
  if (!token) return null;
  const configured = process.env.APP_BASE_URL?.replace(/\/$/, "");
  if (configured) return `${configured}/api/agent-webhooks/${connectionId}/${token}`;
  const url = new URL(request.url);
  const host = request.headers.get("x-forwarded-host") || request.headers.get("host") || url.host;
  const protocol = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim() || url.protocol.replace(/:$/, "");
  return `${protocol}://${host}/api/agent-webhooks/${connectionId}/${token}`;
}

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (!isAgentManager(membership.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ตั้งค่า agent integrations ได้");
    const { id } = await params;
    const input = await body(request, updateSchema);
    let config: ReturnType<typeof validateConnectionConfig> | undefined;
    if (input.config !== undefined) {
      // Provider is checked again by the data layer, which reads the existing
      // provider when one is not sent here.
      config = input.config as ReturnType<typeof validateConnectionConfig>;
    }
    const result = await updateAgentConnection(membership.workspace_id, id, { ...input, config });
    return ok({ connection: result.connection, inboundWebhookUrl: webhookUrl(request, id, result.inboundToken) });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (!isAgentManager(membership.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ลบ agent integrations ได้");
    const { id } = await params;
    await deleteAgentConnection(membership.workspace_id, id);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}
