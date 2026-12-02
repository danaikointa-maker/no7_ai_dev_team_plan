"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, LoaderCircle, LockKeyhole, Mail, UserRound, UsersRound } from "lucide-react";

type Mode = "login" | "setup" | "invite";

export function AuthForm({ mode, token, email }: { mode: Mode; token?: string; email?: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const isLogin = mode === "login";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    const endpoint = mode === "login" ? "/api/auth/login" : mode === "setup" ? "/api/setup" : "/api/invites/accept";
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(mode === "invite" ? { ...payload, token } : payload),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "ไม่สามารถดำเนินการได้");
      router.replace("/");
      router.refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "เกิดข้อผิดพลาด");
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="clay w-full max-w-[440px] rounded-[30px] border border-white bg-white p-7 sm:p-9">
      <div className="mb-7">
        <div className="mb-5 flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-[15px] bg-ink font-display text-xl font-bold text-white">K</span>
          <span className="font-display text-2xl font-bold tracking-tight">Kanbo</span>
        </div>
        <h1 className="font-display text-[28px] font-bold tracking-[-0.03em]">
          {mode === "login" ? "ยินดีต้อนรับกลับ" : mode === "setup" ? "สร้างเวิร์กสเปซของคุณ" : "เข้าร่วมทีม"}
        </h1>
        <p className="mt-2 text-sm leading-6 text-ink-3">
          {mode === "login" ? "เข้าสู่ระบบเพื่อจัดการโปรเจกต์และงานของทีม" : mode === "setup" ? "บัญชีแรกจะเป็นเจ้าของเวิร์กสเปซ" : `สร้างบัญชีสำหรับ ${email}`}
        </p>
      </div>

      <div className="space-y-4">
        {!isLogin && <Field icon={<UserRound size={17} />} name="name" label="ชื่อของคุณ" autoComplete="name" placeholder="เช่น Priya Nair" />}
        {mode === "setup" && <Field icon={<UsersRound size={17} />} name="workspaceName" label="ชื่อเวิร์กสเปซ" placeholder="เช่น Pebble Labs" />}
        {mode !== "invite" && <Field icon={<Mail size={17} />} name="email" label="อีเมล" type="email" autoComplete="email" placeholder="you@company.com" />}
        <Field icon={<LockKeyhole size={17} />} name="password" label="รหัสผ่าน" type="password" autoComplete={isLogin ? "current-password" : "new-password"} placeholder={isLogin ? "รหัสผ่านของคุณ" : "อย่างน้อย 10 ตัวอักษร มีตัวเลขและตัวอักษร"} />
      </div>

      {error && <div role="alert" className="mt-4 rounded-2xl bg-rose px-4 py-3 text-sm font-medium text-rose-ink">{error}</div>}

      <button disabled={pending} className="mt-6 flex h-12 w-full items-center justify-center gap-2 rounded-[16px] bg-ink font-semibold text-white transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-60">
        {pending ? <LoaderCircle className="animate-spin" size={18} /> : null}
        {isLogin ? "เข้าสู่ระบบ" : mode === "setup" ? "สร้างเวิร์กสเปซ" : "เข้าร่วมเวิร์กสเปซ"}
        {!pending && <ArrowRight size={17} />}
      </button>

      {process.env.NODE_ENV !== "production" && isLogin && (
        <p className="mt-5 rounded-2xl bg-canvas px-4 py-3 text-center text-xs leading-5 text-ink-3">
          Demo seed (เมื่อเปิด SEED_DEMO): priya@kanbo.local / demo123456
        </p>
      )}
    </form>
  );
}

function Field({ icon, label, name, type = "text", ...props }: { icon: React.ReactNode; label: string; name: string; type?: string; autoComplete?: string; placeholder?: string }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-semibold text-ink-2">{label}</span>
      <span className="flex h-12 items-center gap-2.5 rounded-[16px] border border-line-strong bg-canvas/50 px-3.5 focus-within:border-lilac-deep focus-within:bg-white">
        <span className="text-ink-3">{icon}</span>
        <input required name={name} type={type} className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-ink-3" {...props} />
      </span>
    </label>
  );
}