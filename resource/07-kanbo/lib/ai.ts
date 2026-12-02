import { z } from "zod";

const responseSchema = z.object({
  summary: z.string().min(1).max(4000),
  steps: z.array(z.string().min(1).max(300)).max(8),
  moves: z.array(z.object({ taskId: z.string(), to: z.enum(["backlog", "progress", "review", "done"]) })).max(20),
  estimates: z.array(z.object({ taskId: z.string(), points: z.number().int().min(0).max(100) })).max(30),
});

export type PlanResult = z.infer<typeof responseSchema> & { provider: "ai" | "heuristic" };

// The requested production path is per-user Sign in with ChatGPT. Keep the
// historical API-key planner behind an explicit test-only fixture so it can
// never become a silent OpenAI-compatible/local-model fallback in deployment.
export function aiConfigured() {
  return process.env.NODE_ENV === "test" && process.env.TEST_LEGACY_AI_PROVIDER === "true" && Boolean(process.env.AI_API_KEY);
}

export async function generatePlan(prompt: string, tasks: { id: string; key: string; title: string; column: string; points: number | null; tags: string[] }[]): Promise<PlanResult> {
  if (!aiConfigured()) return heuristicPlan(tasks);
  const content = await chatJson(
    `You are a sprint planning engine. Return only valid JSON matching this shape:
{"summary":"string","steps":["string"],"moves":[{"taskId":"existing id","to":"backlog|progress|review|done"}],"estimates":[{"taskId":"existing id","points":0}]}
Only use IDs from the input. Never invent IDs. Keep the plan realistic and do not move completed work unless explicitly requested.`,
    `User request: ${prompt}\nTasks: ${JSON.stringify(tasks)}`,
  );
  const parsed = responseSchema.parse(content);
  const allowed = new Set(tasks.map((task) => task.id));
  return {
    ...parsed,
    moves: parsed.moves.filter((move) => allowed.has(move.taskId)),
    estimates: parsed.estimates.filter((estimate) => allowed.has(estimate.taskId)),
    provider: "ai",
  };
}

export async function generateThreadText(mode: "summary" | "draft", threadTitle: string, messages: { senderName: string; body: string }[]): Promise<{ text: string; provider: "ai" | "extractive" }> {
  const transcript = messages.map((message) => `${message.senderName}: ${message.body}`).join("\n").slice(-30_000);
  if (!aiConfigured()) {
    const latest = messages.at(-1);
    return {
      provider: "extractive",
      text: mode === "summary"
        ? `บทสนทนา “${threadTitle}” มี ${messages.length} ข้อความ${latest ? ` ข้อความล่าสุดจาก ${latest.senderName}: ${latest.body}` : ""}`
        : latest ? `รับทราบครับ/ค่ะ เรื่อง “${threadTitle}” เดี๋ยวติดตามต่อจากข้อความล่าสุดของ ${latest.senderName} นะครับ/ค่ะ` : `สวัสดีครับ/ค่ะ เกี่ยวกับ “${threadTitle}”`,
    };
  }
  const content = await chatJson(
    mode === "summary"
      ? "Summarize the conversation in the same language as the messages. Return JSON: {\"text\":\"concise summary with decisions and action items\"}"
      : "Draft a helpful, concise reply in the same language as the messages. Return JSON: {\"text\":\"reply only\"}",
    `Thread: ${threadTitle}\n${transcript}`,
  );
  return { text: z.object({ text: z.string().min(1).max(8000) }).parse(content).text, provider: "ai" };
}

function heuristicPlan(tasks: { id: string; key: string; title: string; column: string; points: number | null; tags: string[] }[]): PlanResult {
  const open = tasks.filter((task) => task.column !== "done");
  const estimates = open.filter((task) => task.points == null).map((task) => ({ taskId: task.id, points: task.tags.includes("Bug") ? 3 : 5 }));
  const capacity = Math.max(0, 60 - open.reduce((sum, task) => sum + (task.points ?? 0), 0));
  let used = 0;
  const moves = [] as PlanResult["moves"];
  for (const task of open.filter((item) => item.column === "backlog").sort((a, b) => Number(b.tags.includes("Bug")) - Number(a.tags.includes("Bug")))) {
    const points = task.points ?? estimates.find((estimate) => estimate.taskId === task.id)?.points ?? 5;
    if (used + points > capacity && moves.length) break;
    if (moves.length < 3) {
      moves.push({ taskId: task.id, to: "progress" });
      used += points;
    }
  }
  return {
    provider: "heuristic",
    summary: `วางแผนจากข้อมูลจริงในโปรเจกต์: เลือก ${moves.length} งานเข้าสู่ In progress และประเมิน ${estimates.length} งานที่ยังไม่มีคะแนน`,
    steps: [`อ่านงานที่ยังไม่เสร็จ ${open.length} งาน`, `คำนวณ capacity คงเหลือ ${capacity} คะแนน`, `เลือก ${moves.length} งาน`, `ประเมิน ${estimates.length} งาน`],
    moves,
    estimates,
  };
}

async function chatJson(system: string, user: string): Promise<unknown> {
  const baseUrl = (process.env.AI_BASE_URL || "https://api.openai.com/v1").replace(/\/$/, "");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 45_000);
  try {
    const response = await fetch(`${baseUrl}/chat/completions`, {
      method: "POST",
      signal: controller.signal,
      headers: { "content-type": "application/json", authorization: `Bearer ${process.env.AI_API_KEY}` },
      body: JSON.stringify({
        model: process.env.AI_MODEL || "gpt-4o-mini",
        temperature: 0.2,
        response_format: { type: "json_object" },
        messages: [{ role: "system", content: system }, { role: "user", content: user }],
      }),
    });
    if (!response.ok) throw new Error(`AI provider responded ${response.status}`);
    const result = await response.json();
    const text = result.choices?.[0]?.message?.content;
    if (typeof text !== "string") throw new Error("AI response is empty");
    return JSON.parse(text);
  } finally {
    clearTimeout(timeout);
  }
}