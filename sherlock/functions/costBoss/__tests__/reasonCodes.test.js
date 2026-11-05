const { REASON_CODES } = require("../reasonCodes");

describe("reasonCodes", () => {
  test("exports are frozen", () => {
    expect(Object.isFrozen(REASON_CODES)).toBe(true);
  });

  test("contains expected capabilty matching codes", () => {
    expect(REASON_CODES.CAPABILITY_MATCH).toBe("CAPABILITY_MATCH");
    expect(REASON_CODES.CAPABILITY_DOWNGRADED).toBe("CAPABILITY_DOWNGRADED");
    expect(REASON_CODES.CAPABILITY_UPGRADED).toBe("CAPABILITY_UPGRADED");
  });

  test("contains expected constraint codes", () => {
    expect(REASON_CODES.WITHIN_LATENCY_TARGET).toBe("WITHIN_LATENCY_TARGET");
    expect(REASON_CODES.WITHIN_COST_LIMIT).toBe("WITHIN_COST_LIMIT");
    expect(REASON_CODES.CONTEXT_REQUIREMENT_MET).toBe("CONTEXT_REQUIREMENT_MET");
    expect(REASON_CODES.CONTEXT_LIMIT_EXCEEDED).toBe("CONTEXT_LIMIT_EXCEEDED");
    expect(REASON_CODES.COST_LIMIT_EXCEEDED).toBe("COST_LIMIT_EXCEEDED");
    expect(REASON_CODES.LATENCY_LIMIT_EXCEEDED).toBe("LATENCY_LIMIT_EXCEEDED");
  });

  test("contains expected route selection codes", () => {
    expect(REASON_CODES.PRIMARY_MODEL_SELECTED).toBe("PRIMARY_MODEL_SELECTED");
    expect(REASON_CODES.FALLBACK_CONFIGURED).toBe("FALLBACK_CONFIGURED");
  });

  test("contains expected terminal state codes", () => {
    expect(REASON_CODES.NO_VALID_ROUTE).toBe("NO_VALID_ROUTE");
    expect(REASON_CODES.ESCALATION_REQUIRED).toBe("ESCALATION_REQUIRED");
    expect(REASON_CODES.POLICY_DENIED).toBe("POLICY_DENIED");
  });

  test("all values are uppercase snake_case strings", () => {
    Object.values(REASON_CODES).forEach((code) => {
      expect(code).toMatch(/^[A-Z][A-Z_]+$/);
    });
  });
});
