const { normalizeRequest, VALID_CAPABILITIES, VALID_AGENTS, VALID_PRIORITIES } = require("../normalizeRequest");

describe("normalizeRequest", () => {
  describe("string form", () => {
    VALID_CAPABILITIES.forEach((cap) => {
      test(`accepts "${cap}" string`, () => {
        const result = normalizeRequest(cap);
        expect(result.capability).toBe(cap);
        expect(result.purpose).toBe("unspecified");
        expect(result.agent).toBe("unknown");
        expect(result.allowFallback).toBe(true);
        expect(result.priority).toBe("normal");
      });
    });

    test("throws for unknown capability string", () => {
      expect(() => normalizeRequest("super-fast")).toThrow(/unknown capability/);
    });
  });

  describe("structured object form", () => {
    test("accepts minimal valid object", () => {
      const result = normalizeRequest({ capability: "balanced" });
      expect(result.capability).toBe("balanced");
      expect(result.purpose).toBe("unspecified");
      expect(result.agent).toBe("unknown");
      expect(result.allowFallback).toBe(true);
      expect(result.priority).toBe("normal");
    });

    test("accepts full structured request", () => {
      const result = normalizeRequest({
        capability: "reasoning",
        purpose: "user_chat",
        agent: "sherlock",
        investigationId: "inv_001",
        taskId: "task_abc",
        maxLatencyMs: 2500,
        maxCostUsd: 0.01,
        allowFallback: true,
        requiredContextTokens: 50000,
        priority: "high"
      });
      expect(result.capability).toBe("reasoning");
      expect(result.purpose).toBe("user_chat");
      expect(result.agent).toBe("sherlock");
      expect(result.investigationId).toBe("inv_001");
      expect(result.taskId).toBe("task_abc");
      expect(result.maxLatencyMs).toBe(2500);
      expect(result.maxCostUsd).toBe(0.01);
      expect(result.allowFallback).toBe(true);
      expect(result.requiredContextTokens).toBe(50000);
      expect(result.priority).toBe("high");
    });

    test("defaults allowFallback to true when not set", () => {
      const result = normalizeRequest({ capability: "fast", allowFallback: false });
      expect(result.allowFallback).toBe(false);
    });

    test("defaults missing optional fields to null", () => {
      const result = normalizeRequest({ capability: "balanced" });
      expect(result.investigationId).toBeNull();
      expect(result.taskId).toBeNull();
      expect(result.maxLatencyMs).toBeNull();
      expect(result.maxCostUsd).toBeNull();
      expect(result.requiredContextTokens).toBeNull();
    });

    test("throws for invalid agent", () => {
      expect(() => normalizeRequest({ capability: "fast", agent: "moriarty" })).toThrow(/unknown agent/);
    });

    test("throws for invalid priority", () => {
      expect(() => normalizeRequest({ capability: "fast", priority: "urgent" })).toThrow(/invalid priority/);
    });

    test("throws for invalid capability", () => {
      expect(() => normalizeRequest({ capability: "quantum" })).toThrow(/unknown capability/);
    });

    test("throws for null request", () => {
      expect(() => normalizeRequest(null)).toThrow(/must be a capability string or a structured object/);
    });

    test("throws for array request", () => {
      expect(() => normalizeRequest(["balanced"])).toThrow(/must be a capability string or a structured object/);
    });
  });

  describe("exports", () => {
    test("VALID_CAPABILITIES contains expected values", () => {
      expect(VALID_CAPABILITIES).toEqual(["fast", "balanced", "reasoning"]);
    });

    test("VALID_AGENTS contains expected values", () => {
      expect(VALID_AGENTS).toEqual(["sherlock", "smith", "evidence_association_specialist", "watson"]);
    });

    test("VALID_PRIORITIES contains expected values", () => {
      expect(VALID_PRIORITIES).toEqual(["low", "normal", "high", "critical"]);
    });
  });
});
