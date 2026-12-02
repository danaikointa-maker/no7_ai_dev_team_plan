import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { normalizeAgentOutput, validateConnectionConfig } from "../../lib/agents";

const initialNodeEnv = process.env.NODE_ENV;
const initialLegacyFixture = process.env.TEST_AGENT_CONNECTORS;

describe("agent connection guardrails", () => {
  beforeEach(() => {
    const mutableEnv = process.env as Record<string, string | undefined>;
    mutableEnv.NODE_ENV = "test";
    mutableEnv.TEST_AGENT_CONNECTORS = "true";
  });

  afterEach(() => {
    const mutableEnv = process.env as Record<string, string | undefined>;
    if (initialNodeEnv === undefined) delete mutableEnv.NODE_ENV;
    else mutableEnv.NODE_ENV = initialNodeEnv;
    if (initialLegacyFixture === undefined) delete mutableEnv.TEST_AGENT_CONNECTORS;
    else mutableEnv.TEST_AGENT_CONNECTORS = initialLegacyFixture;
  });
  it("accepts only structured, scoped proposal shapes", () => {
    const output = normalizeAgentOutput(JSON.stringify({
      summary: "Prepared a follow-up",
      actions: [{ type: "create_task", title: "Follow up with design", column: "backlog", tags: ["Agent"] }],
    }));
    expect(output.summary).toBe("Prepared a follow-up");
    expect(output.actions).toHaveLength(1);
    expect(output.actions[0].type).toBe("create_task");
  });

  it("does not turn malformed model text into a mutation", () => {
    const output = normalizeAgentOutput("Please delete everything immediately");
    expect(output.actions).toEqual([]);
    expect(output.summary).toContain("Please delete everything");
  });

  it("allows an explicit local self-host endpoint without a secret", () => {
    const config = validateConnectionConfig("local", {
      model: "llama-local",
      endpoint: "http://127.0.0.1:11434/v1",
      authMode: "none",
    });
    expect(config.model).toBe("llama-local");
  });

  it("requires a server-side secret reference for managed provider connectors", () => {
    expect(() => validateConnectionConfig("openai", { model: "gpt-test" })).toThrow("secret");
  });

  it("allows the per-user ChatGPT-plan source only through OpenAI Responses", () => {
    const config = validateConnectionConfig("openai", { model: "gpt-test", authSource: "chatgpt_oauth", openaiApiMode: "responses" });
    expect(config.authSource).toBe("chatgpt_oauth");
    expect(() => validateConnectionConfig("openai", { model: "gpt-test", authSource: "chatgpt_oauth", openaiApiMode: "chat-completions" })).toThrow("Responses");
    expect(() => validateConnectionConfig("gemini", { model: "gemini-test", apiKeyEnv: "GEMINI_TEST", authSource: "chatgpt_oauth" })).toThrow("ChatGPT OAuth");
  });

  it("fails closed to non-ChatGPT connectors outside the explicit Node test harness", () => {
    const originalNodeEnv = process.env.NODE_ENV;
    const originalLegacy = process.env.TEST_AGENT_CONNECTORS;
    try {
      Object.assign(process.env, { NODE_ENV: "production", TEST_AGENT_CONNECTORS: "true" });
      expect(() => validateConnectionConfig("local", { model: "llama-local", endpoint: "http://127.0.0.1:11434/v1", authMode: "none" })).toThrow("ไม่มี API-key หรือ local-model fallback");
      expect(() => validateConnectionConfig("openai", { model: "gpt-test", authSource: "api_key", apiKeyEnv: "OPENAI_AGENT_KEY" })).toThrow("ไม่มี API-key หรือ local-model fallback");
      expect(validateConnectionConfig("openai", { model: "gpt-test", authSource: "chatgpt_oauth", openaiApiMode: "responses" }).authSource).toBe("chatgpt_oauth");
    } finally {
      const mutableEnv = process.env as Record<string, string | undefined>;
      if (originalNodeEnv === undefined) delete mutableEnv.NODE_ENV;
      else mutableEnv.NODE_ENV = originalNodeEnv;
      if (originalLegacy === undefined) delete mutableEnv.TEST_AGENT_CONNECTORS;
      else mutableEnv.TEST_AGENT_CONNECTORS = originalLegacy;
    }
  });
});
