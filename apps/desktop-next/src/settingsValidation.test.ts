import { describe, expect, it } from "vitest";
import { DEFAULT_USER_AGENT, validateUserAgent } from "./settingsValidation";

describe("validateUserAgent", () => {
  it("aceita o valor padrão", () => {
    expect(validateUserAgent(DEFAULT_USER_AGENT)).toBeNull();
  });

  it("rejeita valores curtos, longos e com quebra de linha", () => {
    expect(validateUserAgent("abc")).toContain("entre 8 e 200");
    expect(validateUserAgent("a".repeat(201))).toContain("entre 8 e 200");
    expect(validateUserAgent("ValidAgent\r\nInjected: header")).toContain("quebras de linha");
  });
});
