const { validatePlan, MAX_ASSIGNMENTS } = require("../validatePlan");

function validPlan(overrides = {}) {
  return {
    planId: "plan_123",
    investigationId: "inv_123",
    intent: "locate_conversation",
    createdBy: "sherlock",
    status: "proposed",
    priority: "normal",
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

describe("validatePlan", () => {
  test("validates a correct plan", () => {
    const result = validatePlan(validPlan());
    expect(result.valid).toBe(true);
    expect(result.errors).toHaveLength(0);
    expect(result.reasonCodes).toContain("PLAN_VALID");
  });

  test("rejects plan with no assignments", () => {
    const result = validatePlan(validPlan({ assignments: [] }));
    expect(result.valid).toBe(false);
    expect(result.reasonCodes).toContain("NO_ASSIGNMENTS");
  });

  test("rejects unsupported agent", () => {
    const result = validatePlan(validPlan({
      assignments: [{ assignmentId: "a1", agent: "moriarty", type: "integrity_scan", dependsOn: [] }]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors[0]).toContain("moriarty");
  });

  test("rejects agent/type mismatch", () => {
    const result = validatePlan(validPlan({
      assignments: [{ assignmentId: "a1", agent: "smith", type: "semantic_match", dependsOn: [] }]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors[0]).toContain("smith");
    expect(result.errors[0]).toContain("semantic_match");
  });

  test("rejects unknown dependency", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "a1", agent: "47", type: "conversation_structure_search", dependsOn: [], required: true },
        { assignmentId: "a2", agent: "smith", type: "integrity_scan", dependsOn: ["nonexistent"], required: true }
      ]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors[0]).toContain("nonexistent");
  });

  test("rejects circular dependency", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "a1", agent: "47", type: "conversation_structure_search", dependsOn: ["a2"] },
        { assignmentId: "a2", agent: "watson", type: "conversation_reconstruction", dependsOn: ["a1"] }
      ]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors[0].toLowerCase()).toContain("circular");
  });

  test("rejects self-dependency", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "a1", agent: "47", type: "conversation_structure_search", dependsOn: ["a1"] }
      ]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors[0].toLowerCase()).toContain("circular");
  });

  test("rejects duplicate assignment IDs", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "dup", agent: "47", type: "conversation_structure_search", dependsOn: [] },
        { assignmentId: "dup", agent: "smith", type: "integrity_scan", dependsOn: [] }
      ]
    }));
    expect(result.valid).toBe(false);
    expect(result.errors.some((e) => e.includes("Duplicate"))).toBe(true);
  });

  test("rejects excessive assignments", () => {
    const assignments = [];
    for (let i = 0; i < MAX_ASSIGNMENTS + 1; i++) {
      assignments.push({
        assignmentId: `a${i}`,
        agent: "47",
        type: "conversation_structure_search",
        dependsOn: []
      });
    }
    const result = validatePlan(validPlan({ assignments }));
    expect(result.valid).toBe(false);
    expect(result.reasonCodes).toContain("EXCEEDS_MAX_ASSIGNMENTS");
  });

  test("allows max assignment count", () => {
    const assignments = [];
    for (let i = 0; i < MAX_ASSIGNMENTS; i++) {
      assignments.push({
        assignmentId: `a${i}`,
        agent: "47",
        type: "conversation_structure_search",
        dependsOn: []
      });
    }
    const result = validatePlan(validPlan({ assignments }));
    expect(result.valid).toBe(true);
  });

  test("accepts parallel assignments (no dependencies)", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "a1", agent: "smith", type: "integrity_scan", dependsOn: [] },
        { assignmentId: "a2", agent: "47", type: "timeline_anchor_search", dependsOn: [] }
      ]
    }));
    expect(result.valid).toBe(true);
  });

  test("accepts sequential assignments (valid deps)", () => {
    const result = validatePlan(validPlan({
      assignments: [
        { assignmentId: "a1", agent: "47", type: "conversation_structure_search", dependsOn: [] },
        { assignmentId: "a2", agent: "watson", type: "conversation_reconstruction", dependsOn: ["a1"] },
        { assignmentId: "a3", agent: "smith", type: "integrity_scan", dependsOn: ["a1"] }
      ]
    }));
    expect(result.valid).toBe(true);
  });
});
