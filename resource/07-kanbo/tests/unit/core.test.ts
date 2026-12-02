import { describe, expect, it } from "vitest";
import { hashPassword, validatePassword, verifyPassword } from "../../lib/password";
import { dueTone, safeTags } from "../../lib/tasks";
import { aiConfigured } from "../../lib/ai";

describe("security and data helpers", () => {
  it("hashes passwords with a verifiable, salted scrypt value", () => {
    const hash = hashPassword("correcthorse123");
    expect(hash).toMatch(/^scrypt\$/);
    expect(verifyPassword("correcthorse123", hash)).toBe(true);
    expect(verifyPassword("wrongpassword123", hash)).toBe(false);
  });

  it("enforces the password policy", () => {
    expect(validatePassword("short123")).toContain("10");
    expect(validatePassword("alllettersxx")).toContain("ตัวเลข");
    expect(validatePassword("123456789012")).toContain("ตัวอักษร");
    expect(validatePassword("validpass123")).toBeNull();
  });

  it("defensively parses persisted task tags", () => {
    expect(safeTags('["Design", "Bug", 4]')).toEqual(["Design", "Bug"]);
    expect(safeTags("not-json")).toEqual([]);
    expect(safeTags('{"tag":"Bug"}')).toEqual([]);
  });

  it("reports due-state safely", () => {
    expect(dueTone(null, "backlog")).toBeUndefined();
    expect(dueTone("2000-01-01", "backlog")).toBe("late");
    expect(dueTone("2000-01-01", "done")).toBeUndefined();
  });

  it("does not allow the historical API-key planner outside its explicit test fixture", () => {
    const previousKey = process.env.AI_API_KEY;
    const previousFixture = process.env.TEST_LEGACY_AI_PROVIDER;
    const previousNodeEnv = process.env.NODE_ENV;
    try {
      process.env.AI_API_KEY = "test-key";
      process.env.TEST_LEGACY_AI_PROVIDER = "false";
      expect(aiConfigured()).toBe(false);
      process.env.TEST_LEGACY_AI_PROVIDER = "true";
      expect(aiConfigured()).toBe(true);
      (process.env as Record<string, string | undefined>).NODE_ENV = "production";
      expect(aiConfigured()).toBe(false);
    } finally {
      const mutableEnv = process.env as Record<string, string | undefined>;
      if (previousKey === undefined) delete mutableEnv.AI_API_KEY;
      else mutableEnv.AI_API_KEY = previousKey;
      if (previousFixture === undefined) delete mutableEnv.TEST_LEGACY_AI_PROVIDER;
      else mutableEnv.TEST_LEGACY_AI_PROVIDER = previousFixture;
      if (previousNodeEnv === undefined) delete mutableEnv.NODE_ENV;
      else mutableEnv.NODE_ENV = previousNodeEnv;
    }
  });
});
