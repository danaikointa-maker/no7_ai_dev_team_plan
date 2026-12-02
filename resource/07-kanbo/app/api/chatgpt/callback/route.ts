import { NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth";
import { chatGPTReturnPath, completeChatGPTConnect } from "@/lib/chatgpt";

function redirect(request: Request, returnTo: string, result: "connected" | "failed" | "resume") {
  const destination = new URL(chatGPTReturnPath(returnTo), request.url);
  destination.searchParams.set("chatgpt", result);
  return NextResponse.redirect(destination);
}

/**
 * OAuth redirects are intentionally handled as a browser navigation rather
 * than JSON: state is bound to the existing Kanbo session and consumed once.
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const user = await getCurrentUser();
  if (!user) return redirect(request, "/login", "resume");
  try {
    const result = await completeChatGPTConnect(user.id, {
      state: url.searchParams.get("state"),
      code: url.searchParams.get("code"),
      error: url.searchParams.get("error"),
    });
    return redirect(request, result.returnTo, "connected");
  } catch (error) {
    // Never put provider errors, authorization codes, or token material in the
    // query string. The connection page can safely offer a fresh OAuth attempt.
    console.error("ChatGPT OAuth callback did not complete", error instanceof Error ? error.message : "unknown error");
    return redirect(request, "/", "failed");
  }
}
