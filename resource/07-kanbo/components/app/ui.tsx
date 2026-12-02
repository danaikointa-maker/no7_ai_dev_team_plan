"use client";

import { ReactNode, useEffect } from "react";
import { X } from "lucide-react";
import { TONE_HEX, Tone, initials } from "@/lib/client-types";

export function Avatar({ name, tone = "lilac", size = 30, online = false }: { name: string; tone?: Tone; size?: number; online?: boolean }) {
  return (
    <span className="relative inline-grid shrink-0 place-items-center rounded-full border-2 border-white font-display font-bold text-ink shadow-sm" style={{ width: size, height: size, background: TONE_HEX[tone], fontSize: Math.max(9, size * 0.32) }} title={name}>
      {initials(name)}
      {online && <span className="absolute -bottom-0.5 -right-0.5 rounded-full border-2 border-white bg-mint-deep" style={{ width: Math.max(8, size * 0.27), height: Math.max(8, size * 0.27) }} />}
    </span>
  );
}

export function AvatarStack({ users, max = 4, size = 28 }: { users: { id: string; name: string; tone: Tone }[]; max?: number; size?: number }) {
  const shown = users.slice(0, max);
  const extra = users.length - shown.length;
  return (
    <span className="flex items-center">
      {shown.map((user, index) => <span key={user.id} style={{ marginLeft: index ? -size * 0.28 : 0, zIndex: shown.length - index }}><Avatar name={user.name} tone={user.tone} size={size} /></span>)}
      {extra > 0 && <span className="relative grid place-items-center rounded-full border-2 border-white bg-ink font-display font-bold text-white" style={{ width: size, height: size, marginLeft: -size * 0.28, fontSize: size * 0.3 }}>+{extra}</span>}
    </span>
  );
}

export function Modal({ open, onClose, title, children, wide = false }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink/35 p-3 backdrop-blur-sm sm:p-6" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section role="dialog" aria-modal="true" aria-label={title} className={`soft-scroll max-h-[92dvh] w-full overflow-y-auto rounded-[26px] border border-white bg-sheet shadow-2xl ${wide ? "max-w-4xl" : "max-w-xl"}`}>
        <header className="sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-sheet/95 px-5 py-4 backdrop-blur">
          <h2 className="font-display text-xl font-bold tracking-tight">{title}</h2>
          <button type="button" onClick={onClose} aria-label="ปิด" className="ml-auto grid h-9 w-9 place-items-center rounded-xl text-ink-3 hover:bg-canvas hover:text-ink"><X size={18} /></button>
        </header>
        <div className="p-5 sm:p-6">{children}</div>
      </section>
    </div>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="block"><span className="mb-1.5 block text-[13px] font-semibold text-ink-2">{label}</span>{children}{hint && <span className="mt-1 block text-xs text-ink-3">{hint}</span>}</label>;
}

export const inputClass = "w-full rounded-[14px] border border-line-strong bg-white px-3.5 py-2.5 text-sm outline-none transition focus:border-lilac-deep focus:ring-3 focus:ring-lilac/50";

export function Button({ children, variant = "secondary", className = "", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger" }) {
  const styles = {
    primary: "bg-ink text-white hover:bg-ink/90",
    secondary: "border border-line-strong bg-white text-ink-2 hover:text-ink",
    ghost: "text-ink-2 hover:bg-white/80 hover:text-ink",
    danger: "bg-rose text-rose-ink hover:bg-rose/80",
  };
  return <button type="button" className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-[14px] px-4 py-2 text-[13px] font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${className}`} {...props}>{children}</button>;
}

export function Empty({ title, body, action }: { title: string; body?: string; action?: ReactNode }) {
  return <div className="grid min-h-48 place-items-center rounded-[22px] border-2 border-dashed border-ink/10 bg-white/40 p-8 text-center"><div><p className="font-display text-lg font-bold">{title}</p>{body && <p className="mt-1 text-sm text-ink-3">{body}</p>}{action && <div className="mt-4">{action}</div>}</div></div>;
}

export function Spinner({ label = "กำลังโหลด…" }: { label?: string }) {
  return <div className="flex items-center justify-center gap-2 p-8 text-sm text-ink-3"><span className="h-4 w-4 animate-spin rounded-full border-2 border-ink/20 border-t-ink" />{label}</div>;
}

export function Tag({ children }: { children: ReactNode }) {
  return <span className="inline-flex items-center rounded-full bg-ink/[0.055] px-2 py-0.5 text-[11px] font-semibold text-ink-2">{children}</span>;
}

export function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 4500);
    return () => clearTimeout(timer);
  }, [onClose]);
  return <div role="status" className="fixed bottom-5 left-1/2 z-[70] -translate-x-1/2 rounded-2xl bg-ink px-5 py-3 text-sm font-medium text-white shadow-2xl">{message}</div>;
}