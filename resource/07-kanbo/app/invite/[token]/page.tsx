import { notFound } from "next/navigation";
import { AuthForm } from "@/components/auth/AuthForm";
import { tokenHash } from "@/lib/auth";
import { now, one } from "@/lib/db";

export const dynamic = "force-dynamic";

export default async function InvitePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const invite = await one<{ email: string; accepted_at: string | null; expires_at: string }>(
    "SELECT email,accepted_at,expires_at FROM invites WHERE token_hash=?",
    [tokenHash(token)],
  );
  if (!invite || invite.accepted_at || invite.expires_at <= now()) notFound();
  return <main className="relative grid min-h-dvh place-items-center overflow-hidden bg-canvas px-4 py-10"><div className="mesh-copilot absolute inset-0 opacity-70" /><div className="relative"><AuthForm mode="invite" token={token} email={invite.email} /></div></main>;
}