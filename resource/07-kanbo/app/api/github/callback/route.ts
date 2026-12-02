import { NextResponse } from "next/server";
import { getMembership, getCurrentUser } from "@/lib/auth";
import { completeGitHubInstallation } from "@/lib/github";

function redirect(request: Request, returnTo: string, result: "connected" | "failed" | "resume") {
  const destination = new URL(returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : "/", request.url);
  destination.searchParams.set("github", result);
  return NextResponse.redirect(destination);
}

/**
 * GitHub redirects only after its App installation screen. The opaque state is
 * tied to the logged-in Kanbo user and is consumed exactly once server-side.
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const user = await getCurrentUser();
  if (!user) return redirect(request, "/login", "resume");
  const membership = await getMembership(user.id);
  if (!membership || (membership.role !== "owner" && membership.role !== "admin")) return redirect(request, "/", "failed");
  try {
    const completed = await completeGitHubInstallation(membership.workspace_id, user.id, {
      state: url.searchParams.get("state"),
      installationId: url.searchParams.get("installation_id"),
    });
    return redirect(request, completed.returnTo, "connected");
  } catch (error) {
    // Provider errors and state values must never be placed back into a URL.
    console.error("GitHub App installation callback did not complete", error instanceof Error ? error.message : "unknown error");
    return redirect(request, "/", "failed");
  }
}
