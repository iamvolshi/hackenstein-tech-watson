const modelRouter = require("../modelRouter");

describe("modelRouter (public interface)", () => {
  const originalOpenRouterKey = process.env.OPENROUTER_API_KEY;

  beforeEach(() => {
    process.env.OPENROUTER_API_KEY = "test-openrouter-key";
  });

  afterAll(() => {
    if (originalOpenRouterKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = originalOpenRouterKey;
  });

  describe("resolve", () => {
    test("returns execution plan for string capability", () => {
      const plan = modelRouter.resolve("fast");
      expect(plan).toBeDefined();
      expect(plan.strategy).toBe("economy");
      expect(plan.provider).toBe("openrouter");
      expect(plan.model).toMatch(/(deepseek|nemotron)/);
      expect(plan.decisionId).toMatch(/^costboss_/);
    });

    test("returns execution plan for structured request", () => {
      const plan = modelRouter.resolve({
        capability: "balanced",
        purpose: "user_chat",
        agent: "sherlock",
        maxLatencyMs: 2000,
        allowFallback: true
      });
      expect(plan.strategy).toBe("single_model");
      expect(plan.capabilityRequested).toBe("balanced");
      expect(plan.observability).toEqual(expect.objectContaining({
        specialist: "sherlock",
        purpose: "user_chat"
      }));
    });

    test("includes reason codes in plan", () => {
      const plan = modelRouter.resolve("reasoning");
      expect(Array.isArray(plan.reasonCodes)).toBe(true);
      expect(plan.reasonCodes.length).toBeGreaterThan(0);
    });

    test("includes fallback routes in plan", () => {
      const plan = modelRouter.resolve("balanced");
      expect(Array.isArray(plan.fallbackRoutes)).toBe(true);
    });

    test("includes constraintsApplied in plan", () => {
      const plan = modelRouter.resolve("fast");
      expect(plan.constraintsApplied).toBeDefined();
    });

    test("throws for unknown capability", () => {
      expect(() => modelRouter.resolve("quantum")).toThrow();
    });
  });

  describe("modelId", () => {
    test("returns just the model string", () => {
      const id = modelRouter.modelId("balanced");
      expect(typeof id).toBe("string");
    });
  });

  describe("inventory", () => {
    test("returns array of capability descriptions", () => {
      const inv = modelRouter.inventory();
      expect(Array.isArray(inv)).toBe(true);
      expect(inv.length).toBeGreaterThanOrEqual(3);
      inv.forEach((entry) => {
        expect(entry.capability).toBeDefined();
        expect(entry.strategy).toBeDefined();
        expect(entry.model).toBeDefined();
        expect(entry.costTier).toBeDefined();
      });
    });
  });

  describe("exports", () => {
    test("VALID_CAPABILITIES is exported", () => {
      expect(Array.isArray(modelRouter.VALID_CAPABILITIES)).toBe(true);
      expect(modelRouter.VALID_CAPABILITIES).toContain("balanced");
    });
  });
});
