import { redirect } from "next/navigation";
import { AuthForm } from "@/components/auth/AuthForm";
import { getCurrentUser, usersExist } from "@/lib/auth";

export const dynamic = "force-dynamic";

export default async function LoginPage() {
  if (!(await usersExist())) redirect("/setup");
  if (await getCurrentUser()) redirect("/");
  return <AuthShell><AuthForm mode="login" /></AuthShell>;
}

function AuthShell({ children }: { children: React.ReactNode }) {
  return <main className="relative grid min-h-dvh place-items-center overflow-hidden bg-canvas px-4 py-10"><div className="mesh-copilot absolute inset-0 opacity-70" /><div className="relative">{children}</div></main>;
}