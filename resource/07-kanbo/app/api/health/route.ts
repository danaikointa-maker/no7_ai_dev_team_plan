import { one } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const pendingCleanup = await one<{ count: number }>("SELECT COUNT(*) AS count FROM file_cleanup_jobs");
    return Response.json({
      status: "ok",
      database: "ok",
      pendingFileCleanup: Number(pendingCleanup?.count ?? 0),
      time: new Date().toISOString(),
    }, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ status: "error", database: "unavailable" }, { status: 503, headers: { "Cache-Control": "no-store" } });
  }
}
