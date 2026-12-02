import { redirect } from "next/navigation";
import App from "@/components/App";
import { getMembership, getCurrentUser, usersExist } from "@/lib/auth";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  if (!(await usersExist())) redirect("/setup");
  const user = await getCurrentUser();
  if (!user) redirect("/login");
  const membership = await getMembership(user.id);
  if (!membership) redirect("/login");
  return <App />;
}