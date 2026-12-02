import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { agentConfigSchema, agentProviderSchema, createAgentConnection, isAgentManager, listAgentConnections } from "@/lib/agents";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";

const createSchema = z.object({
  name: z.string().trim().min(2).max(100),
  provider: agentProviderSchema,
  enabled: z.boolean().optional(),
  config: z.unknown(),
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

export async function GET() {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const connections = await listAgentConnections(membership.workspace_id);
    const canManage = isAgentManager(membership.role);
    return ok({
      canManage,
      connections: connections.map((connection) => canManage ? connection : {
        ...connection,
        config: { model: connection.config.model, authSource: connection.config.authSource, mcpProtocolVersion: connection.config.mcpProtocolVersion },
        inboundWebhookEnabled: false,
      }),
    });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (!isAgentManager(membership.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ตั้งค่า agent integrations ได้");
    const input = await body(request, createSchema);
    const config = agentConfigSchema.parse(input.config);
    const result = await createAgentConnection(membership.workspace_id, user.id, { ...input, config });
    return created({ connection: result.connection, inboundWebhookUrl: webhookUrl(request, result.connection.id, result.inboundToken) });
  } catch (error) {
    return errorResponse(error);
  }
}
