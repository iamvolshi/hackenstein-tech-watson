const {
  EDITABLE_FIELDS,
  isValidInvestigationTransition,
  validateEditablePlan,
  proposalAssignments
} = require("../investigationWorkspace");
const { artifactEvidenceContent } = require("../ingestion/artifactSearch");

describe("Investigation workspace contract", () => {
  test("authoritative lifecycle rejects terminal regression", () => {
    expect(isValidInvestigationTransition("draft", "ready_for_review")).toBe(true);
    expect(isValidInvestigationTransition("ready_for_review", "approved")).toBe(true);
    expect(isValidInvestigationTransition("approved", "active")).toBe(true);
    expect(isValidInvestigationTransition("active", "complete")).toBe(true);
    expect(isValidInvestigationTransition("active", "complete_with_warnings")).toBe(true);
    expect(isValidInvestigationTransition("complete", "active")).toBe(false);
    expect(isValidInvestigationTransition("failed", "complete")).toBe(false);
    expect(isValidInvestigationTransition("cancelled", "active")).toBe(false);
  });

  test("plan edits are bounded and strip duplicate list entries", () => {
    const plan = validateEditablePlan({
      question: `  ${"q".repeat(2200)}  `,
      title: " Evidence review ",
      scope: "Current case",
      evidenceTargets: ["artifact-a", "artifact-a", "artifact-b"],
      openQuestions: ["What changed?", "What changed?"],
      exclusions: ["No unsupported motives"]
    });
    expect(plan.question).toHaveLength(2000);
    expect(plan.title).toBe("Evidence review");
    expect(plan.evidenceTargets).toEqual(["artifact-a", "artifact-b"]);
    expect(plan.openQuestions).toEqual(["What changed?"]);
  });

  test("unknown and privileged edit fields are rejected", () => {
    for (const field of ["userId", "caseId", "projectId", "status", "findings", "artifactIds"]) {
      expect(() => validateEditablePlan({
        question: "Question",
        title: "Title",
        [field]: "forged"
      })).toThrow("cannot be edited");
      expect(EDITABLE_FIELDS.has(field)).toBe(false);
    }
  });

  test("proposal creates deterministic real specialist assignments", () => {
    const assignments = proposalAssignments("inv-a", ["ev-a", "ev-b"]);
    expect(assignments.map((item) => item.agent)).toEqual(["smith", "evidence_association_specialist", "watson"]);
    expect(assignments[2].dependsOn).toEqual(["asgn_smith_inv-a", "asgn_association_inv-a"]);
    expect(assignments.every((item) => item.evidenceIds.length === 2)).toBe(true);
  });

  test("short canonical text artifacts remain eligible investigation evidence", () => {
    expect(artifactEvidenceContent({
      matchedContent: null,
      extractedContent: "Phoenix deployment conflict",
      preview: "shorter preview"
    })).toBe("Phoenix deployment conflict");
    expect(artifactEvidenceContent({ preview: "Canonical preview only" })).toBe("Canonical preview only");
  });
});
