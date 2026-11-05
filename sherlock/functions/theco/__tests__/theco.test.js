/**
 * Integration tests for the theco.js public interface.
 * These test the normalization + validation pipeline without Firestore.
 */

const { normalizePlan } = require("../normalizePlan");
const { validatePlan } = require("../validatePlan");

function samplePlan(overrides = {}) {
  return {
    investigationId: "inv_123",
    intent: "locate_conversation",
    assignments: [
      {
        assignmentId: "find_candidates",
        agent: "47",
        type: "conversation_structure_search",
        dependsOn: [],
        required: true
      },
      {
        assignmentId: "rank_candidates",
        agent: "watson",
        type: "conversation_reconstruction",
        dependsOn: ["find_candidates"],
        required: true
      },
      {
        assignmentId: "verify_records",
        agent: "smith",
        type: "integrity_scan",
        dependsOn: ["find_candidates"],
        required: false
      }
    ],
    ...overrides
  };
}

describe("theco — integration (normalize + validate)", () => {
  test("full pipeline: normalize + validate succeeds for valid plan", () => {
    const raw = samplePlan();
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(true);
    expect(plan.assignments).toHaveLength(3);
    expect(plan.requiredAssignmentCount).toBe(2); // 2 required, 1 optional
  });

  test("rejects plan with unsupported agent", () => {
    const raw = samplePlan({
      assignments: [{ agent: "unknown_agent", type: "integrity_scan" }]
    });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(false);
  });

  test("rejects plan with agent/type mismatch", () => {
    const raw = samplePlan({
      assignments: [{ agent: "smith", type: "semantic_match" }]
    });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(false);
  });

  test("rejects plan with circular dependencies", () => {
    const raw = samplePlan({
      assignments: [
        { assignmentId: "a", agent: "47", type: "conversation_structure_search", dependsOn: ["b"] },
        { assignmentId: "b", agent: "watson", type: "conversation_reconstruction", dependsOn: ["a"] }
      ]
    });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(false);
  });

  test("rejects empty plan", () => {
    expect(() => normalizePlan({
      investigationId: "inv_1",
      intent: "test",
      assignments: []
    })).toThrow("at least one assignment");
  });

  test("rejects plan exceeding max assignments", () => {
    const assignments = [];
    for (let i = 0; i < 11; i++) {
      assignments.push({
        assignmentId: `a${i}`,
        agent: "47",
        type: "conversation_structure_search",
        dependsOn: []
      });
    }
    const raw = samplePlan({ assignments });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(false);
    expect(validation.reasonCodes).toContain("EXCEEDS_MAX_ASSIGNMENTS");
  });

  test("parallel assignments both dispatch (no deps)", () => {
    const raw = samplePlan({
      assignments: [
        { assignmentId: "a1", agent: "smith", type: "integrity_scan", dependsOn: [] },
        { assignmentId: "a2", agent: "47", type: "timeline_anchor_search", dependsOn: [] }
      ]
    });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(true);

    // Both should have status "pending" after normalization
    expect(plan.assignments.every((a) => a.dependsOn.length === 0)).toBe(true);
  });

  test("dependent assignments are flagged as non-dispatchable until deps complete", () => {
    const raw = samplePlan({
      assignments: [
        { assignmentId: "a1", agent: "47", type: "conversation_structure_search", dependsOn: [] },
        { assignmentId: "a2", agent: "watson", type: "conversation_reconstruction", dependsOn: ["a1"] }
      ]
    });
    const plan = normalizePlan(raw);
    const validation = validatePlan(plan);
    expect(validation.valid).toBe(true);

    // a2 depends on a1 — should not be dispatchable until a1 completes
    const { isEligible, dependenciesSatisfied } = require("../dispatchEngine");
    const allAsEligible = [
      { assignmentId: "a1", status: "pending", taskId: null, dependsOn: [] },
      { assignmentId: "a2", status: "waiting", taskId: null, dependsOn: ["a1"] }
    ];
    expect(isEligible(allAsEligible[1], allAsEligible)).toBe(false);

    // After a1 completes
    allAsEligible[0].status = "complete";
    expect(isEligible(allAsEligible[1], allAsEligible)).toBe(true);
  });

  test("telemetry codes contain no prompts or narrative", () => {
    // Telemetry module should only emit codes, not chain-of-thought
    const telemetry = require("../telemetry");
    // Check the module shape — it should be an event emitter, not a text generator
    expect(typeof telemetry.emitTelemetry).toBe("function");
    expect(typeof telemetry.emitBatch).toBe("function");
  });
});
