import { redirect } from "next/navigation";
import { AuthForm } from "@/components/auth/AuthForm";
import { usersExist } from "@/lib/auth";

export const dynamic = "force-dynamic";

export default async function SetupPage() {
  if (await usersExist()) redirect("/login");
  return <main className="relative grid min-h-dvh place-items-center overflow-hidden bg-canvas px-4 py-10"><div className="mesh-copilot absolute inset-0 opacity-70" /><div className="relative"><AuthForm mode="setup" /></div></main>;
}