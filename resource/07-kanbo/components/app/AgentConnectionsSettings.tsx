"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Bot, CheckCircle2, Clipboard, FlaskConical, KeyRound, Link2, LoaderCircle, Pencil, Plus, Power, PowerOff, RefreshCw, RotateCw, Trash2, Webhook } from "lucide-react";
import { AgentConfig, AgentConnection, AgentProvider, api } from "@/lib/client-types";
import { Button, Empty, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type ConnectionResponse = { canManage: boolean; connections: AgentConnection[] };
type TestResult = { output: { summary: string; message?: string }; waitingForCallback: boolean; metadata: Record<string, unknown> };

// The ChatGPT/Codex deployment intentionally has no API-key, local-model, or
// OpenAI-compatible fallback in its browser UI. Older generic connector rows
// may still be visible after an upgrade, but production execution fails closed
// unless the approved per-user ChatGPT OAuth source is selected.
const PROVIDERS: { id: AgentProvider; label: string; description: string }[] = [
  { id: "openai", label: "OpenAI / ChatGPT plan", description: "Responses API ผ่านบัญชี ChatGPT ของผู้เริ่มงานแต่ละคน" },
];

function optionalNonnegativeNumber(value: FormDataEntryValue | undefined) {
  const text = String(value ?? "").trim();
  if (!text) return undefined;
  const number = Number(text);
  return Number.isFinite(number) && number >= 0 ? number : undefined;
}

export function AgentConnectionsSettings({ notify }: { notify: (message: string) => void }) {
  const [connections, setConnections] = useState<AgentConnection[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<AgentConnection | null | undefined>(undefined);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [testing, setTesting] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ id: string; result: TestResult } | null>(null);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const result = await api<ConnectionResponse>("/api/agents");
      setConnections(result.connections);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "โหลด integrations ไม่สำเร็จ");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [notify]);

  useEffect(() => { load(); }, [load]);

  async function testConnection(connection: AgentConnection) {
    setTesting(connection.id);
    setTestResult(null);
    try {
      const result = await api<TestResult>(`/api/agents/${connection.id}/test`, { method: "POST", body: "{}" });
      setTestResult({ id: connection.id, result });
      notify(result.waitingForCallback ? "ส่ง test event แล้ว กำลังรอ callback" : "ทดสอบการเชื่อมต่อสำเร็จ");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ทดสอบ integration ไม่สำเร็จ");
    } finally {
      setTesting(null);
    }
  }

  async function patch(connection: AgentConnection, payload: Record<string, unknown>) {
    try {
      const result = await api<{ connection: AgentConnection; inboundWebhookUrl: string | null }>(`/api/agents/${connection.id}`, { method: "PATCH", body: JSON.stringify(payload) });
      setConnections((items) => items.map((item) => item.id === connection.id ? result.connection : item));
      if (result.inboundWebhookUrl) setWebhookUrl(result.inboundWebhookUrl);
      return result;
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อัปเดต integration ไม่สำเร็จ");
      return null;
    }
  }

  async function remove(connection: AgentConnection) {
    if (!window.confirm(`ต้องการลบ integration “${connection.name}” หรือไม่? Agent jobs ที่เกี่ยวข้องจะถูกลบด้วย`)) return;
    try {
      await api(`/api/agents/${connection.id}`, { method: "DELETE", body: "{}" });
      setConnections((items) => items.filter((item) => item.id !== connection.id));
      notify("ลบ integration แล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ลบ integration ไม่สำเร็จ");
    }
  }

  return <section className="space-y-4"><div className="flex flex-wrap items-center gap-2"><div className="mr-auto"><h3 className="flex items-center gap-2 font-display text-lg font-bold"><Bot size={18} />ChatGPT plan agent</h3><p className="mt-1 text-xs leading-5 text-ink-3">ใช้เฉพาะบัญชี ChatGPT OAuth ของผู้เริ่มงานแต่ละคน ผ่าน Responses API — ไม่มี API-key หรือ local-model fallback</p></div><Button className="min-h-8 px-2.5" onClick={() => load(true)} disabled={loading}><RefreshCw size={14} />รีเฟรช</Button><Button variant="primary" className="min-h-8 px-3" onClick={() => { setWebhookUrl(""); setEditing(null); }}><Plus size={15} />เพิ่ม integration</Button></div>
    {loading ? <Spinner /> : connections.length === 0 ? <Empty title="ยังไม่มี ChatGPT plan integration" body="เพิ่ม integration ที่ใช้บัญชี ChatGPT OAuth ของผู้เริ่มงานแต่ละคนได้จากที่นี่" action={<Button variant="primary" onClick={() => setEditing(null)}><Plus size={15} />เพิ่ม integration</Button>} /> : <div className="space-y-3">{connections.map((connection) => <article key={connection.id} className="rounded-[18px] border border-line bg-white p-4"><div className="flex flex-wrap items-center gap-2"><div><div className="flex items-center gap-2"><span className="font-semibold">{connection.name}</span><Tag>{labelFor(connection.provider)}</Tag>{connection.enabled ? <span className="rounded-full bg-mint px-2 py-0.5 text-[10px] font-bold text-mint-ink">พร้อมใช้</span> : <span className="rounded-full bg-ink/[0.06] px-2 py-0.5 text-[10px] font-bold text-ink-3">ปิดอยู่</span>}</div><p className="mt-1 text-xs text-ink-3">{connection.config.model && <>model: {connection.config.model} · </>}{connection.provider === "mcp" ? "MCP Streamable HTTP" : connection.provider === "n8n" || connection.provider === "webhook" ? "Webhook workflow" : "server-side provider"}</p></div><div className="ml-auto flex flex-wrap gap-1.5"><Button className="min-h-8 px-2.5" onClick={() => testConnection(connection)} disabled={testing === connection.id}>{testing === connection.id ? <LoaderCircle className="animate-spin" size={14} /> : <FlaskConical size={14} />}ทดสอบ</Button><Button className="min-h-8 px-2.5" onClick={() => { setWebhookUrl(""); setEditing(connection); }}><Pencil size={14} />แก้ไข</Button><Button className="min-h-8 px-2.5" onClick={() => patch(connection, { enabled: !connection.enabled })}>{connection.enabled ? <PowerOff size={14} /> : <Power size={14} />}{connection.enabled ? "ปิด" : "เปิด"}</Button><Button className="min-h-8 px-2.5" onClick={() => remove(connection)}><Trash2 size={14} />ลบ</Button></div></div>{(connection.provider === "n8n" || connection.provider === "webhook") && <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-canvas px-3 py-2 text-xs text-ink-2"><Webhook size={14} className="text-lilac-ink" /><span>{connection.inboundWebhookEnabled ? "Inbound callback เปิดอยู่" : "ยังไม่มี inbound callback URL"}</span><Button className="ml-auto min-h-7 px-2 text-[11px]" onClick={async () => { const result = await patch(connection, { rotateInboundToken: true }); if (result?.inboundWebhookUrl) notify("สร้าง callback URL ใหม่แล้ว — คัดลอกเก็บไว้ทันที"); }}><RotateCw size={12} />สร้าง URL ใหม่</Button></div>}{testResult?.id === connection.id && <div className="mt-3 rounded-xl border border-mint-deep/20 bg-mint/35 px-3 py-2 text-xs leading-5"><CheckCircle2 className="mr-1 inline" size={13} />{testResult.result.output.summary}{testResult.result.waitingForCallback && " · รอ callback"}</div>}</article>)}</div>}
    {webhookUrl && <WebhookUrlNotice url={webhookUrl} onClose={() => setWebhookUrl("")} notify={notify} />}
    {editing !== undefined && <ConnectionForm connection={editing} onClose={() => setEditing(undefined)} onSaved={async (connection, url) => { setEditing(undefined); setWebhookUrl(url || ""); await load(true); notify(connection ? "บันทึก integration แล้ว" : "สร้าง integration แล้ว"); }} notify={notify} />}
  </section>;
}

function ConnectionForm({ connection, onClose, onSaved, notify }: { connection: AgentConnection | null; onClose: () => void; onSaved: (connection: AgentConnection | null, url: string | null) => void; notify: (message: string) => void }) {
  const original = connection?.config;
  const [provider, setProvider] = useState<AgentProvider>(connection?.provider ?? "openai");
  const [authSource] = useState<"chatgpt_oauth">("chatgpt_oauth");
  const [pending, setPending] = useState(false);
  const providerInfo = useMemo(() => PROVIDERS.find((item) => item.id === provider)!, [provider]);
  const modelBased = ["openai", "anthropic", "gemini", "openai-compatible", "local"].includes(provider);
  const endpointBased = ["openai-compatible", "local", "mcp", "n8n", "webhook"].includes(provider);
  const usesChatGPTPlan = provider === "openai" && authSource === "chatgpt_oauth";
  const keyRequired = ["openai", "anthropic", "gemini"].includes(provider) && !usesChatGPTPlan;
  const webhookProvider = provider === "n8n" || provider === "webhook";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    const config: AgentConfig = {
      model: modelBased ? String(form.model || "").trim() || undefined : undefined,
      endpoint: endpointBased ? String(form.endpoint || "").trim() || undefined : undefined,
      apiKeyEnv: usesChatGPTPlan ? undefined : String(form.apiKeyEnv || "").trim() || undefined,
      authSource: provider === "openai" ? authSource : undefined,
      authMode: endpointBased ? form.authMode as AgentConfig["authMode"] : undefined,
      authHeaderName: String(form.authHeaderName || "").trim() || undefined,
      openaiApiMode: provider === "openai" ? (usesChatGPTPlan ? "responses" : form.openaiApiMode as AgentConfig["openaiApiMode"]) : undefined,
      jsonMode: form.jsonMode === "on",
      mcpProtocolVersion: provider === "mcp" ? String(form.mcpProtocolVersion || "").trim() || undefined : undefined,
      inboundEnabled: webhookProvider ? form.inboundEnabled === "on" : undefined,
      inputTokenCostPerMillion: optionalNonnegativeNumber(form.inputTokenCostPerMillion),
      outputTokenCostPerMillion: optionalNonnegativeNumber(form.outputTokenCostPerMillion),
    };
    setPending(true);
    try {
      const result = connection
        ? await api<{ connection: AgentConnection; inboundWebhookUrl: string | null }>(`/api/agents/${connection.id}`, { method: "PATCH", body: JSON.stringify({ name: form.name, provider, enabled: form.enabled === "on", config }) })
        : await api<{ connection: AgentConnection; inboundWebhookUrl: string | null }>("/api/agents", { method: "POST", body: JSON.stringify({ name: form.name, provider, enabled: form.enabled === "on", config }) });
      onSaved(result.connection, result.inboundWebhookUrl);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "บันทึก integration ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  return <Modal open onClose={onClose} title={connection ? "แก้ไข agent integration" : "เพิ่ม agent integration"} wide><form onSubmit={submit} className="space-y-4"><div className="rounded-[17px] border border-lilac-deep/15 bg-lilac/25 p-3 text-xs leading-5 text-ink-2"><span className="font-bold text-lilac-ink">{providerInfo.label}</span> · {providerInfo.description}</div><div className="grid gap-4 sm:grid-cols-2"><Field label="ชื่อ integration"><input className={inputClass} name="name" required minLength={2} maxLength={100} defaultValue={connection?.name ?? ""} placeholder="เช่น ทีม OpenAI planner" /></Field><Field label="Provider"><select className={inputClass} value={provider} onChange={(event) => setProvider(event.target.value as AgentProvider)}>{PROVIDERS.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></Field></div>{modelBased && <Field label="Model"><input className={inputClass} name="model" required defaultValue={provider === connection?.provider ? original?.model ?? "" : ""} placeholder={provider === "local" ? "เช่น llama3.1 หรือ model ใน local server" : "ระบุชื่อ model ของ provider"} /></Field>}{endpointBased && <Field label={provider === "mcp" ? "MCP Streamable HTTP endpoint" : provider === "n8n" ? "n8n webhook URL" : "Endpoint / Base URL"} hint={provider === "local" ? "Local self-host สามารถใช้ HTTP ได้; endpoint ต้องเป็น OpenAI-compatible base URL หรือ chat/completions URL" : "Endpoint ต้องเป็น HTTPS เว้นแต่เปิด environment allowlist สำหรับเครือข่ายที่เชื่อถือได้"}><input className={inputClass} name="endpoint" type="url" required defaultValue={provider === connection?.provider ? original?.endpoint ?? "" : ""} placeholder={provider === "mcp" ? "https://mcp.example.com/mcp" : provider === "n8n" ? "https://n8n.example.com/webhook/kanbo" : "https://gateway.example.com/v1"} /></Field>}{provider === "openai" && <div className="rounded-xl border border-lilac-deep/15 bg-lilac/25 p-3 text-xs leading-5 text-lilac-ink">สมาชิกแต่ละคนต้องเชื่อม ChatGPT ของตนเองใน <strong>ตั้งค่า → โปรไฟล์</strong> ก่อนเริ่มงานนี้ ระบบใช้ <strong>Responses API</strong>, เก็บ OAuth credential แบบเข้ารหัสฝั่งเซิร์ฟเวอร์ และไม่มี API-key หรือ local-model fallback</div>}<div className="grid gap-4 sm:grid-cols-2">{!usesChatGPTPlan && <Field label={keyRequired ? "ชื่อ environment variable ของ API key" : "ชื่อ environment variable ของ token (ไม่บังคับ)"} hint="เช่น OPENAI_AGENT_KEY — ระบบจะไม่เก็บค่า key ในฐานข้อมูล"><div className="relative"><KeyRound className="absolute left-3 top-3 text-ink-3" size={16} /><input className={`${inputClass} pl-9`} name="apiKeyEnv" required={keyRequired} defaultValue={provider === connection?.provider ? original?.apiKeyEnv ?? "" : ""} placeholder={keyRequired ? "OPENAI_AGENT_KEY" : "LOCAL_AGENT_TOKEN"} /></div></Field>}{endpointBased && <Field label="รูปแบบ authentication"><select className={inputClass} name="authMode" defaultValue={provider === connection?.provider ? original?.authMode ?? "bearer" : "bearer"}><option value="bearer">Bearer token</option><option value="header">Custom header</option><option value="none">ไม่ใช้ authentication</option></select></Field>}</div>{endpointBased && <Field label="Custom header name (เฉพาะกรณีเลือก Custom header)"><input className={inputClass} name="authHeaderName" defaultValue={provider === connection?.provider ? original?.authHeaderName ?? "" : ""} placeholder="เช่น x-api-key" /></Field>}{provider === "mcp" && <Field label="MCP protocol version"><input className={inputClass} name="mcpProtocolVersion" defaultValue={provider === connection?.provider ? original?.mcpProtocolVersion ?? "2025-03-26" : "2025-03-26"} /></Field>}{modelBased && !usesChatGPTPlan && <div className="grid gap-4 sm:grid-cols-2"><Field label="ต้นทุน input USD ต่อ 1M tokens (ไม่บังคับ)" hint="ใช้แสดงต้นทุนประมาณการใน job history"><input className={inputClass} name="inputTokenCostPerMillion" type="number" min="0" step="any" defaultValue={provider === connection?.provider ? original?.inputTokenCostPerMillion ?? "" : ""} /></Field><Field label="ต้นทุน output USD ต่อ 1M tokens (ไม่บังคับ)"><input className={inputClass} name="outputTokenCostPerMillion" type="number" min="0" step="any" defaultValue={provider === connection?.provider ? original?.outputTokenCostPerMillion ?? "" : ""} /></Field></div>}{["openai-compatible", "local"].includes(provider) && <label className="flex items-center gap-2 rounded-xl bg-canvas px-3 py-2.5 text-xs"><input name="jsonMode" type="checkbox" defaultChecked={provider === connection?.provider ? Boolean(original?.jsonMode) : false} />Endpoint นี้รองรับ OpenAI JSON response_format</label>}{webhookProvider && <label className="flex items-center gap-2 rounded-xl bg-canvas px-3 py-2.5 text-xs"><input name="inboundEnabled" type="checkbox" defaultChecked={provider === connection?.provider ? original?.inboundEnabled !== false : true} />เปิด inbound callback URL สำหรับให้ workflow ส่งผลกลับ Kanbo</label>}<label className="flex items-center gap-2 rounded-xl bg-canvas px-3 py-2.5 text-xs"><input name="enabled" type="checkbox" defaultChecked={connection?.enabled ?? true} />เปิดให้สมาชิกเริ่ม agent job ผ่าน integration นี้</label><div className="flex justify-end gap-2 border-t border-line pt-4"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? <LoaderCircle className="animate-spin" size={15} /> : <CheckCircle2 size={15} />}{pending ? "กำลังบันทึก…" : connection ? "บันทึก" : "สร้าง integration"}</Button></div></form></Modal>;
}

function WebhookUrlNotice({ url, onClose, notify }: { url: string; onClose: () => void; notify: (message: string) => void }) {
  return <Modal open onClose={onClose} title="Inbound callback URL"><div className="space-y-4"><div className="rounded-[16px] border border-butter-deep/30 bg-butter/40 p-3 text-xs leading-5 text-butter-ink"><Webhook className="mr-1 inline" size={14} />เก็บ URL นี้ไว้ใน n8n หรือ agent ภายนอกทันที เพราะ token จะแสดงครั้งนี้เท่านั้น หากสูญหายให้กดสร้าง URL ใหม่</div><div className="flex gap-2"><input readOnly value={url} className={inputClass} onFocus={(event) => event.currentTarget.select()} /><Button variant="primary" onClick={async () => { await navigator.clipboard.writeText(url); notify("คัดลอก webhook URL แล้ว"); }}><Clipboard size={15} />คัดลอก</Button></div><a className="inline-flex items-center gap-1 text-xs font-semibold text-lilac-ink hover:underline" href="https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/" target="_blank" rel="noreferrer">ตัวอย่างตั้งค่า n8n <Link2 size={12} /></a></div></Modal>;
}

function labelFor(provider: AgentProvider) {
  return PROVIDERS.find((item) => item.id === provider)?.label ?? provider;
}
