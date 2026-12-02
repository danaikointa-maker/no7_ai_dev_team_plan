"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, Link2, LoaderCircle, Unplug } from "lucide-react";
import { api } from "@/lib/client-types";
import { Button, Spinner } from "./ui";

type ChatGPTConnectionStatus = {
  configured: boolean;
  configurationIssue: string | null;
  connected: boolean;
  planUsageEnabled: boolean;
  requiresReconnect: boolean;
  email: string | null;
  displayName: string | null;
  connectedAt: string | null;
  accessTokenExpiresAt: string | null;
};

export function ChatGPTConnectionSettings({ notify }: { notify: (message: string) => void }) {
  const [status, setStatus] = useState<ChatGPTConnectionStatus | null>(null);
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      setStatus(await api<ChatGPTConnectionStatus>("/api/chatgpt/connection"));
    } catch (error) {
      notify(error instanceof Error ? error.message : "ไม่สามารถอ่านสถานะ ChatGPT ได้");
    }
  }, [notify]);

  useEffect(() => { void load(); }, [load]);

  async function connect() {
    setPending(true);
    try {
      const result = await api<{ authorizationUrl: string }>("/api/chatgpt/connect", {
        method: "POST",
        body: JSON.stringify({ returnTo: "/" }),
      });
      window.location.assign(result.authorizationUrl);
    } catch (error) {
      notify(error instanceof Error ? error.message : "เริ่มเชื่อมต่อ ChatGPT ไม่สำเร็จ");
      setPending(false);
    }
  }

  async function disconnect() {
    if (!window.confirm("ตัดการเชื่อมต่อ ChatGPT สำหรับบัญชีนี้หรือไม่? Kanbo จะลบ credential ที่เข้ารหัสในระบบทันที")) return;
    setPending(true);
    try {
      await api("/api/chatgpt/connection", { method: "DELETE" });
      await load();
      notify("ตัดการเชื่อมต่อ ChatGPT แล้ว");
    } catch (error) {
      notify(error instanceof Error ? error.message : "ตัดการเชื่อมต่อ ChatGPT ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  if (!status) return <section className="border-t border-line pt-5"><Spinner label="กำลังอ่านสถานะ ChatGPT…" /></section>;

  return <section className="space-y-3 border-t border-line pt-5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 className="flex items-center gap-2 font-display font-bold"><Link2 size={17} />ChatGPT และ Codex</h3>
        <p className="mt-1 max-w-xl text-xs leading-5 text-ink-3">เชื่อมบัญชี ChatGPT ของคุณเพื่อให้ OpenAI agent ที่เลือกใช้ ChatGPT plan ได้ โดย credential จะเข้ารหัสและเก็บเฉพาะฝั่งเซิร์ฟเวอร์</p>
      </div>
      {status.connected ? <span className="inline-flex items-center gap-1.5 rounded-full bg-mint px-2.5 py-1 text-xs font-semibold text-mint-ink"><CheckCircle2 size={13} />เชื่อมแล้ว</span> : <span className="rounded-full bg-canvas px-2.5 py-1 text-xs font-semibold text-ink-3">ยังไม่เชื่อม</span>}
    </div>

    {!status.configured ? <div className="rounded-[15px] border border-butter-deep/30 bg-butter/35 p-3 text-xs leading-5 text-butter-ink"><AlertTriangle className="mr-1 inline" size={14} />ผู้ดูแล deployment ต้องตั้งค่า ChatGPT OAuth ก่อน: {status.configurationIssue || "configuration ยังไม่พร้อม"}</div> : status.connected ? <div className="rounded-[15px] bg-canvas/70 p-3 text-xs leading-5 text-ink-2"><div><strong>{status.displayName || status.email || "บัญชี ChatGPT"}</strong>{status.email && status.displayName ? ` · ${status.email}` : ""}</div>{status.planUsageEnabled ? <div className="mt-1 text-mint-ink">อนุญาต ChatGPT plan usage แล้ว — เลือก OpenAI integration แบบ “บัญชี ChatGPT ของผู้ใช้” เพื่อใช้งาน</div> : <div className="mt-1 text-rose-ink">การเชื่อมต่อยังไม่มีสิทธิ์ ChatGPT plan usage; โปรดเชื่อมใหม่และอนุญาตสิทธิ์ที่ร้องขอ</div>}{status.requiresReconnect && <div className="mt-1 text-rose-ink">credential ต้องเชื่อมต่อใหม่ก่อนใช้งาน</div>}</div> : <div className="rounded-[15px] bg-canvas/70 p-3 text-xs leading-5 text-ink-2">Kanbo จะเปิดหน้า OpenAI เพื่อให้คุณลงชื่อเข้าใช้และอนุญาตสิทธิ์เอง — ไม่มีการรับรหัสผ่าน ChatGPT ใน Kanbo</div>}

    <p className="text-xs leading-5 text-ink-3">การเชื่อมต่อรอบแรกใช้กับ agent งาน Kanbo ผ่าน Responses API; การรัน Codex กับ repository, command sandbox และ autonomous code changes จะเปิดเป็น Phase 2 หลังตั้ง runner/policy แยกต่างหาก</p>
    <div className="flex flex-wrap items-center gap-2"><Button variant="primary" onClick={connect} disabled={pending || !status.configured} data-oai-siwc-button>{pending ? <LoaderCircle className="animate-spin" size={15} /> : <Link2 size={15} />}{status.requiresReconnect ? "เชื่อมต่อใหม่" : status.connected ? "เชื่อมบัญชีอื่นใหม่" : "Continue with ChatGPT"}</Button>{status.connected && <Button variant="danger" onClick={disconnect} disabled={pending}><Unplug size={15} />ตัดการเชื่อมต่อ</Button>}<a href="https://chatgpt.com/settings/usage" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-lilac-ink hover:underline">จัดการ usage ใน ChatGPT <ExternalLink size={12} /></a></div>
  </section>;
}
