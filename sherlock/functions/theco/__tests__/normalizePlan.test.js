const { normalizePlan, VALID_PRIORITIES } = require("../normalizePlan");

function validRaw(overrides = {}) {
  return {
    investigationId: "inv_123",
    intent: "locate_conversation",
    assignments: [
      {
        assignmentId: "asgn_1",
        agent: "47",
        type: "conversation_structure_search",
        dependsOn: [],
        required: true
      }
    ],
    ...overrides
  };
}

describe("normalizePlan", () => {
  test("normalizes a valid plan with defaults", () => {
    const plan = normalizePlan(validRaw());
    expect(plan.planId).toMatch(/^plan_/);
    expect(plan.investigationId).toBe("inv_123");
    expect(plan.intent).toBe("locate_conversation");
    expect(plan.createdBy).toBe("sherlock");
    expect(plan.status).toBe("proposed");
    expect(plan.priority).toBe("normal");
    expect(plan.assignments).toHaveLength(1);
    expect(plan.assignmentCount).toBe(1);
    expect(plan.requiredAssignmentCount).toBe(1);
  });

  test("assigns planId when absent", () => {
    const plan = normalizePlan(validRaw());
    expect(plan.planId).toBeTruthy();
    expect(plan.planId).toMatch(/^plan_/);
  });

  test("preserves provided planId", () => {
    const plan = normalizePlan(validRaw({ planId: "plan_custom_123" }));
    expect(plan.planId).toBe("plan_custom_123");
  });

  test("assigns assignmentId when absent", () => {
    const raw = validRaw();
    raw.assignments[0] = { agent: "smith", type: "integrity_scan" };
    const plan = normalizePlan(raw);
    expect(plan.assignments[0].assignmentId).toBeTruthy();
  });

  test("normalizes priority to valid value", () => {
    const plan = normalizePlan(validRaw({ priority: "high" }));
    expect(plan.priority).toBe("high");
  });

  test("defaults invalid priority to normal", () => {
    const plan = normalizePlan(validRaw({ priority: "urgent" }));
    expect(plan.priority).toBe("normal");
  });

  test("sets requestId when absent", () => {
    const plan = normalizePlan(validRaw());
    expect(plan.requestId).toMatch(/^req_/);
  });

  test("preserves provided requestId", () => {
    const plan = normalizePlan(validRaw({ requestId: "req_custom" }));
    expect(plan.requestId).toBe("req_custom");
  });

  test("defaults evidenceIds to empty array", () => {
    const raw = validRaw();
    raw.assignments[0] = { agent: "smith", type: "integrity_scan" };
    const plan = normalizePlan(raw);
    expect(plan.assignments[0].evidenceIds).toEqual([]);
  });

  test("preserves evidenceIds", () => {
    const raw = validRaw();
    raw.assignments[0].evidenceIds = ["ev_1", "ev_2"];
    const plan = normalizePlan(raw);
    expect(plan.assignments[0].evidenceIds).toEqual(["ev_1", "ev_2"]);
  });

  test("sets required default to true", () => {
    const raw = validRaw();
    raw.assignments[0] = { agent: "smith", type: "integrity_scan" };
    const plan = normalizePlan(raw);
    expect(plan.assignments[0].required).toBe(true);
  });

  test("honors required: false", () => {
    const raw = validRaw();
    raw.assignments[0].required = false;
    const plan = normalizePlan(raw);
    expect(plan.requiredAssignmentCount).toBe(0);
    expect(plan.assignments[0].required).toBe(false);
  });

  test("counts required assignments correctly", () => {
    const raw = validRaw();
    raw.assignments = [
      { agent: "smith", type: "integrity_scan", required: true },
      { agent: "47", type: "conversation_structure_search", required: false }
    ];
    const plan = normalizePlan(raw);
    expect(plan.assignmentCount).toBe(2);
    expect(plan.requiredAssignmentCount).toBe(1);
  });

  test("throws for null plan", () => {
    expect(() => normalizePlan(null)).toThrow("PLAN_MALFORMED");
  });

  test("throws for array plan", () => {
    expect(() => normalizePlan([])).toThrow("PLAN_MALFORMED");
  });

  test("throws for missing investigationId", () => {
    expect(() => normalizePlan({ intent: "test", assignments: [] })).toThrow("investigationId");
  });

  test("throws for missing intent", () => {
    expect(() => normalizePlan({ investigationId: "inv_1", assignments: [] })).toThrow("intent");
  });

  test("throws for non-array assignments", () => {
    expect(() => normalizePlan({ investigationId: "inv_1", intent: "test", assignments: "not_array" })).toThrow("assignments must be an array");
  });

  test("throws for empty assignments", () => {
    expect(() => normalizePlan({ investigationId: "inv_1", intent: "test", assignments: [] })).toThrow("at least one assignment");
  });

  test("throws for assignment with missing agent", () => {
    expect(() => normalizePlan({ investigationId: "inv_1", intent: "test", assignments: [{ type: "integrity_scan" }] })).toThrow("agent");
  });

  test("throws for assignment with missing type", () => {
    expect(() => normalizePlan({ investigationId: "inv_1", intent: "test", assignments: [{ agent: "smith" }] })).toThrow("type");
  });

  test("creates timestamps", () => {
    const plan = normalizePlan(validRaw());
    expect(plan.createdAt).toBeTruthy();
    expect(plan.updatedAt).toBeTruthy();
  });
});
