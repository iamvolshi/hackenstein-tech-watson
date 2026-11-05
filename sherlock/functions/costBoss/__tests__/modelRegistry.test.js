const { lookup, isEnabled, isAvailable, providerAvailable, all, REGISTRY } = require("../modelRegistry");

describe("modelRegistry", () => {
  describe("lookup", () => {
    test("returns metadata for a known model", () => {
      const meta = lookup("deepseek/deepseek-v4-flash:free");
      expect(meta).not.toBeNull();
      expect(meta.provider).toBe("openrouter");
      expect(meta.capabilities).toContain("fast");
      expect(meta.capabilities).toContain("balanced");
      expect(meta.contextWindow).toBe(128000);
    });

    test("returns null for an unknown model", () => {
      expect(lookup("claude-4")).toBeNull();
    });

    test("returns null for null input", () => {
      expect(lookup(null)).toBeNull();
    });

    test("returns null for non-string input", () => {
      expect(lookup(42)).toBeNull();
    });

    test("all registered models have required fields", () => {
      Object.entries(REGISTRY).forEach(([name, meta]) => {
        expect(meta.provider).toBeDefined();
        expect(Array.isArray(meta.capabilities)).toBe(true);
        expect(typeof meta.contextWindow).toBe("number");
        expect(typeof meta.enabled).toBe("boolean");
      });
    });
  });

  describe("isEnabled", () => {
    test("returns true for an enabled model", () => {
      expect(isEnabled("deepseek/deepseek-v4-flash:free")).toBe(true);
    });

    test("returns false for an unknown model", () => {
      expect(isEnabled("nonexistent")).toBe(false);
    });
  });

  describe("provider availability", () => {
    test("treats OpenRouter as unavailable without OPENROUTER_API_KEY", () => {
      const previous = process.env.OPENROUTER_API_KEY;
      delete process.env.OPENROUTER_API_KEY;

      try {
        expect(providerAvailable("openrouter")).toBe(false);
        expect(isAvailable("deepseek/deepseek-v4-flash:free")).toBe(false);
      } finally {
        if (previous === undefined) {
          delete process.env.OPENROUTER_API_KEY;
        } else {
          process.env.OPENROUTER_API_KEY = previous;
        }
      }
    });

    test("treats OpenRouter as available with OPENROUTER_API_KEY", () => {
      const previous = process.env.OPENROUTER_API_KEY;
      process.env.OPENROUTER_API_KEY = "test-openrouter-key";

      try {
        expect(providerAvailable("openrouter")).toBe(true);
        expect(isAvailable("deepseek/deepseek-v4-flash:free")).toBe(true);
      } finally {
        if (previous === undefined) {
          delete process.env.OPENROUTER_API_KEY;
        } else {
          process.env.OPENROUTER_API_KEY = previous;
        }
      }
    });
  });

  describe("all", () => {
    test("returns a copy of the full registry", () => {
      const registry = all();
      expect(Object.keys(registry).length).toBe(Object.keys(REGISTRY).length);
      expect(registry["deepseek/deepseek-v4-flash:free"]).toBeDefined();
      // Mutating the copy should not affect the original
      registry.newModel = {};
      expect(REGISTRY.newModel).toBeUndefined();
    });
  });
});
