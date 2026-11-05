const { decide, CAPABILITY_ROUTES } = require("../decisionEngine");

const ORIGINAL_KEY = process.env.OPENROUTER_API_KEY;

beforeAll(() => {
  process.env.OPENROUTER_API_KEY = "test-openrouter-key";
});

afterAll(() => {
  if (ORIGINAL_KEY === undefined) {
    delete process.env.OPENROUTER_API_KEY;
  } else {
    process.env.OPENROUTER_API_KEY = ORIGINAL_KEY;
  }
});

function normalized(overrides = {}) {
  return {
    capability: "balanced",
    purpose: "test",
    agent: "unknown",
    investigationId: null,
    taskId: null,
    maxLatencyMs: null,
    maxCostUsd: null,
    allowFallback: true,
    requiredContextTokens: null,
    priority: "normal",
    ...overrides
  };
}

describe("decisionEngine", () => {
  describe("happy path — primary route selection", () => {
    test("returns primary plan for balanced with no constraints", () => {
      const plan = decide(normalized());
      expect(plan.strategy).toBe("single_model");
      expect(plan.provider).toBe("openrouter");
      expect(plan.model).toBe(process.env.COST_BOSS_BALANCED_MODEL || "deepseek/deepseek-v4-flash:free");
      expect(plan.capabilityRequested).toBe("balanced");
      expect(plan.capabilitySelected).toBe("balanced");
      expect(plan.decisionId).toMatch(/^costboss_/);
      expect(Array.isArray(plan.reasonCodes)).toBe(true);
      expect(plan.reasonCodes).toContain("CAPABILITY_MATCH");
      expect(plan.reasonCodes).toContain("PRIMARY_MODEL_SELECTED");
      expect(plan.reasonCodes).toContain("WITHIN_POLICY");
    });

    test("returns primary plan for fast capability", () => {
      const plan = decide(normalized({ capability: "fast" }));
      expect(plan.strategy).toBe("economy");
      expect(plan.model).toBe(process.env.COST_BOSS_FAST_MODEL || "deepseek/deepseek-v4-flash:free");
    });

    test("returns primary plan for reasoning capability", () => {
      const plan = decide(normalized({ capability: "reasoning" }));
      expect(plan.strategy).toBe("reasoning");
      expect(plan.model).toBe(process.env.COST_BOSS_REASONING_MODEL || "nvidia/nemotron-3-super-120b-a12b:free");
    });
  });

  describe("latency constraint", () => {
    test("selects primary when within latency target", () => {
      const plan = decide(normalized({ capability: "fast", maxLatencyMs: 2000 }));
      expect(plan.strategy).toBe("economy");
      expect(plan.reasonCodes).toContain("WITHIN_LATENCY_TARGET");
    });

    test("falls back when primary exceeds maxLatencyMs", () => {
      const plan = decide(normalized({ capability: "reasoning", maxLatencyMs: 1000 }));
      // reasoning primary is ~3000ms, fallback (balanced) is ~1500ms, still >1000
      // So it may escalate depending on fallback availability
      expect(["fallback", "escalate"]).toContain(plan.strategy);
      if (plan.strategy === "fallback") {
        expect(plan.reasonCodes).toContain("FALLBACK_CONFIGURED");
        expect(plan.reasonCodes).toContain("LATENCY_LIMIT_EXCEEDED");
      }
    });

    test("escalates when no fallback meets latency target", () => {
      const plan = decide(normalized({ capability: "reasoning", maxLatencyMs: 100 }));
      expect(plan.strategy).toBe("escalate");
      expect(plan.reasonCodes).toContain("LATENCY_LIMIT_EXCEEDED");
      expect(plan.reasonCodes).toContain("ESCALATION_REQUIRED");
    });
  });

  describe("cost constraint", () => {
    test("selects primary when within cost limit", () => {
      const plan = decide(normalized({ capability: "fast", maxCostUsd: 0.01 }));
      expect(plan.reasonCodes).toContain("WITHIN_COST_LIMIT");
    });

    test("keeps primary when low-cost model stays within maxCostUsd", () => {
      const plan = decide(normalized({ capability: "reasoning", maxCostUsd: 0.001 }));
      // OpenRouter free models are low-cost tier, so a tiny budget still fits
      expect(plan.strategy).toBe("reasoning");
      expect(plan.reasonCodes).toContain("WITHIN_COST_LIMIT");
    });
  });

  describe("context constraint", () => {
    test("selects primary when context fits", () => {
      const plan = decide(normalized({ capability: "balanced", requiredContextTokens: 50000 }));
      expect(plan.reasonCodes).toContain("CONTEXT_REQUIREMENT_MET");
    });

    test("falls back when context exceeds primary window", () => {
      const plan = decide(normalized({ capability: "fast", requiredContextTokens: 200000 }));
      // flash-lite has 128k context -> fallback needed
      expect(["fallback", "escalate"]).toContain(plan.strategy);
      if (plan.strategy === "fallback") {
        expect(plan.reasonCodes).toContain("CONTEXT_LIMIT_EXCEEDED");
      }
    });
  });

  describe("fallback disabled", () => {
    test("escalates on constraint violation when allowFallback is false", () => {
      const plan = decide(normalized({ capability: "fast", requiredContextTokens: 200000, allowFallback: false }));
      expect(plan.strategy).toBe("escalate");
      expect(plan.reasonCodes).toContain("CONTEXT_LIMIT_EXCEEDED");
    });
  });

  describe("deny decisions", () => {
    test("denies for unknown capability", () => {
      const plan = decide(normalized({ capability: "nonexistent" }));
      expect(plan.strategy).toBe("deny");
      expect(plan.reasonCodes).toContain("NO_VALID_ROUTE");
    });
  });

  describe("buildFallbackModels", () => {
    test("fallbackRoutes contains enabled models", () => {
      const plan = decide(normalized({ capability: "balanced" }));
      expect(Array.isArray(plan.fallbackRoutes)).toBe(true);
      plan.fallbackRoutes.forEach((route) => {
        expect(route.provider).toBe("openrouter");
        expect(typeof route.model).toBe("string");
      });
    });

    test("omits fallback routes when OPENROUTER_API_KEY is missing", () => {
      const previous = process.env.OPENROUTER_API_KEY;
      delete process.env.OPENROUTER_API_KEY;

      try {
        const plan = decide(normalized({ capability: "balanced" }));
        expect(plan.fallbackRoutes).toEqual([]);
      } finally {
        if (previous === undefined) {
          delete process.env.OPENROUTER_API_KEY;
        } else {
          process.env.OPENROUTER_API_KEY = previous;
        }
      }
    });

    test("includes OpenRouter fallback routes when OPENROUTER_API_KEY exists", () => {
      const previous = process.env.OPENROUTER_API_KEY;
      process.env.OPENROUTER_API_KEY = "test-openrouter-key";

      try {
        const plan = decide(normalized({ capability: "balanced" }));
        expect(plan.provider).toBe("openrouter");
        expect(plan.fallbackRoutes.some((route) => route.provider === "openrouter")).toBe(true);
      } finally {
        if (previous === undefined) {
          delete process.env.OPENROUTER_API_KEY;
        } else {
          process.env.OPENROUTER_API_KEY = previous;
        }
      }
    });
  });

  describe("CAPABILITY_ROUTES structure", () => {
    test("all capabilities have required fields", () => {
      Object.entries(CAPABILITY_ROUTES).forEach(([name, route]) => {
        expect(typeof route.strategy).toBe("string");
        expect(typeof route.temperature).toBe("number");
        expect(typeof route.maxOutputTokens).toBe("number");
        expect(typeof route.model).toBe("string");
        expect(typeof route.costTier).toBe("string");
        expect(typeof route.avgLatencyMs).toBe("number");
      });
    });
  });
});
