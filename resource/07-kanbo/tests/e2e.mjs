import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.BASE_URL || "http://localhost:3002";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
page.on("console", (message) => { if (message.type() === "error") errors.push(`console: ${message.text()}`); });
page.on("response", (response) => { if (response.status() >= 500) errors.push(`HTTP ${response.status()}: ${response.url()}`); });

const taskTitle = `E2E persisted task ${Date.now()}`;
const message = `E2E persisted message ${Date.now()}`;
const taskFileName = `e2e-task-${Date.now()}.txt`;

await page.goto(`${base}/login`);
await page.getByLabel("อีเมล").fill("priya@kanbo.local");
await page.getByLabel("รหัสผ่าน").fill("demo123456");
await page.getByRole("button", { name: "เข้าสู่ระบบ" }).click();
await page.waitForURL(`${base}/`);
await page.getByRole("heading", { name: "Mobile app 2.0" }).waitFor();
await page.getByText("KAN-151").first().waitFor();
console.log("✓ browser login and database-backed board");

await page.getByLabel("ตั้งค่า").first().click();
const settings = page.getByRole("dialog", { name: "ตั้งค่า" });
await settings.getByText("ChatGPT และ Codex", { exact: true }).waitFor();
await settings.getByText(/OPENAI_CHATGPT_CLIENT_ID/).waitFor();
await settings.getByLabel("ปิด").click();
console.log("✓ ChatGPT OAuth connection settings render safely when not configured");

await page.getByRole("button", { name: "Codex" }).click();
const codexDialog = page.getByRole("dialog", { name: "Codex code jobs" });
await codexDialog.getByText("ยังเริ่ม code job ไม่ได้").waitFor();
await codexDialog.getByLabel("ปิด").click();
console.log("✓ Codex/GitHub UI fails closed safely when runner configuration is absent");

await page.getByRole("button", { name: "Local source" }).click();
const localSourceDialog = page.getByRole("dialog", { name: "Local Sources" });
await localSourceDialog.getByText("Local Source ยังไม่พร้อมบน runtime นี้").waitFor();
await localSourceDialog.getByText(/fails closed|Windows host|development runtime/i).waitFor();
await localSourceDialog.getByLabel("ปิด").click();
console.log("✓ Local Source UI renders production fail-closed status without filesystem access");

await page.getByRole("button", { name: "งานใหม่" }).click();
const dialog = page.getByRole("dialog");
await dialog.getByLabel("ชื่องาน").fill(taskTitle);
await dialog.getByLabel("รายละเอียด").fill("Created through the real browser UI");
await dialog.getByLabel("Story points").fill("5");
await dialog.getByRole("button", { name: "สร้างงาน", exact: true }).click();
await page.getByText(taskTitle).first().waitFor();
console.log("✓ create task through UI");

await page.reload();
await page.getByText(taskTitle).first().waitFor();
console.log("✓ task survives full browser reload");

await page.getByText(taskTitle).first().click();
const editDialog = page.getByRole("dialog");
await editDialog.locator("input[type=file]").setInputFiles({ name: taskFileName, mimeType: "text/plain", buffer: Buffer.from("Task attachment created by the browser E2E suite") });
await editDialog.getByText(taskFileName).waitFor();
await editDialog.getByLabel("สถานะ").selectOption("review");
await editDialog.getByRole("button", { name: "บันทึก", exact: true }).click();
await editDialog.waitFor({ state: "hidden" });
await page.reload();
const reviewColumn = page.locator("section").filter({ has: page.getByRole("heading", { name: "Review", exact: true }) });
await reviewColumn.getByText(taskTitle).waitFor();
await reviewColumn.getByText(taskTitle).click();
await page.getByRole("dialog").getByText(taskFileName).waitFor();
await page.getByRole("dialog").getByRole("button", { name: "ปิด" }).click();
console.log("✓ edit status and authenticated task attachment persist");

await page.getByRole("button", { name: "Timeline" }).click();
await page.getByRole("heading", { name: "Timeline", exact: true }).waitFor();
await page.getByRole("button", { name: "Team", exact: true }).click();
await page.getByRole("heading", { name: "Team workload" }).waitFor();
await page.getByText("Priya Nair").first().waitFor();
console.log("✓ timeline and team views render real data");

await page.getByRole("button", { name: "Inbox", exact: true }).click();
await page.getByRole("textbox", { name: "ข้อความ" }).waitFor();
await page.getByRole("textbox", { name: "ข้อความ" }).fill(message);
await page.getByRole("button", { name: "ส่ง", exact: true }).click();
await page.getByText(message, { exact: true }).waitFor();
await page.reload();
await page.getByRole("button", { name: "Inbox", exact: true }).click();
await page.getByText(message, { exact: true }).waitFor();
console.log("✓ inbox message persists after reload");

await page.keyboard.press("Control+k");
const search = page.getByRole("dialog", { name: "ค้นหา" });
await search.getByPlaceholder("ค้นหางาน โปรเจกต์ หรือข้อความ…").fill(taskTitle);
await search.getByText(taskTitle).waitFor();
await page.keyboard.press("Escape");
console.log("✓ global search finds persisted task");

await page.getByRole("button", { name: "Board", exact: true }).click();
await page.getByRole("button", { name: /วางแผน/ }).click();
await page.getByText(/สร้างโดย (AI|built-in planner)/).waitFor({ timeout: 30_000 });
console.log("✓ planner executes through the API");

const threadTitle = `E2E notification thread ${Date.now()}`;
const reply = `E2E teammate reply ${Date.now()}`;
await page.getByRole("button", { name: "Inbox", exact: true }).click();
await page.getByRole("button", { name: "เขียน", exact: true }).first().click();
const composeDialog = page.getByRole("dialog", { name: "เริ่มบทสนทนาใหม่" });
await composeDialog.getByLabel("หัวข้อ").fill(threadTitle);
await composeDialog.getByRole("button", { name: "MO Mia Okafor", exact: true }).click();
await composeDialog.getByLabel("ข้อความแรก").fill("A browser-created thread used to verify notification routing.");
await composeDialog.getByRole("button", { name: "เริ่มบทสนทนา", exact: true }).click();
await page.getByRole("heading", { name: threadTitle, exact: true }).waitFor();

const teammateContext = await browser.newContext();
const teammatePage = await teammateContext.newPage();
await teammatePage.goto(`${base}/login`);
await teammatePage.getByLabel("อีเมล").fill("mia@kanbo.local");
await teammatePage.getByLabel("รหัสผ่าน").fill("demo123456");
await teammatePage.getByRole("button", { name: "เข้าสู่ระบบ" }).click();
await teammatePage.waitForURL(`${base}/`);
await teammatePage.getByRole("button", { name: "Inbox", exact: true }).click();
await teammatePage.getByText(threadTitle).first().click();
await teammatePage.getByRole("textbox", { name: "ข้อความ" }).fill(reply);
await teammatePage.getByRole("button", { name: "ส่ง", exact: true }).click();
await teammatePage.getByText(reply, { exact: true }).waitFor();
await teammateContext.close();

await page.reload();
await page.getByRole("button", { name: "การแจ้งเตือน" }).click();
await page.getByRole("button", { name: /Mia Okafor ตอบกลับ/ }).click();
await page.getByRole("heading", { name: threadTitle, exact: true }).waitFor();
await page.getByText(reply, { exact: true }).waitFor();
console.log("✓ notification marks read and opens the correct persisted thread");

assert.deepEqual(errors, [], `Browser errors detected:\n${errors.join("\n")}`);
console.log("✓ no browser console errors, page errors, or HTTP 5xx responses");

await browser.close();
console.log("\nAll browser E2E checks passed.");
