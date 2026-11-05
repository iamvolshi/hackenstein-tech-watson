const {
  extractTargetCognitionFromRecord,
  assembleTargetCognition,
  targetId,
  criterionId,
  evaluateCriterionSatisfaction,
  REQ_REQUIRED,
  REQ_OPTIONAL,
  CRIT_UNKNOWN,
  CRIT_SATISFIED,
  CRIT_UNSATISFIED,
  CRIT_CONFLICTED,
  TARGET_UNKNOWN,
  TARGET_PARTIAL,
  TARGET_SATISFIED,
  TARGET_UNSATISFIED,
  TARGET_CONFLICTED,
  COMPLETENESS_COMPLETE,
  COMPLETENESS_UNKNOWN
} = require("../erieTargets");

function rec(id, text) {
  return { id, data: { extractedContent: text } };
}

function assemble(docs) {
  return assembleTargetCognition(docs.map(([id, text]) => rec(id, text)));
}

describe("ERIE targets, criteria, satisfaction", () => {
  describe("target extraction", () => {
    test("deterministic target extraction from explicit intent", () => {
      const a = extractTargetCognitionFromRecord(rec("a1", "We need to launch the application."));
      const b = extractTargetCognitionFromRecord(rec("a1", "We need to launch the application."));
      expect(JSON.stringify(a.targets)).toBe(JSON.stringify(b.targets));
      expect(a.targets[0].targetText).toContain("launch");
    });

    test("speculation is never a target", () => {
      const out = extractTargetCognitionFromRecord(rec("a1", "Maybe we should launch the application.\nCould we hire more people?"));
      expect(out.targets).toHaveLength(0);
    });

    test("goal/objective forms are targets", () => {
      const out = extractTargetCognitionFromRecord(rec("a1", "The goal is to deploy the service."));
      expect(out.targets.length).toBeGreaterThan(0);
      expect(out.targets[0].targetText).toContain("deploy");
    });

    test("target requires canonical evidence provenance", async () => {
      const { targets } = assemble([["a1", "We need to launch the application."]]);
      expect(targets[0].evidenceRefs.length).toBeGreaterThan(0);
      expect(targets[0].evidenceRefs[0].artifactId).toBe("a1");
    });
  });

  describe("identity stability", () => {
    test("same target produces stable target ID", () => {
      const a = assemble([["a1", "We need to launch the application."]]);
      const b = assemble([["a1", "We need to launch the application."]]);
      expect(a.targets[0].targetId).toBe(b.targets[0].targetId);
      expect(a.targets[0].targetId).toBe(targetId("case", "launch the application"));
    });

    test("target identity survives criterion discovery and satisfaction changes", () => {
      const stage1 = assemble([["a1", "We need to launch the application."]]);
      const stage2 = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."]
      ]);
      const stage3 = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a4", "The only requirements are passing tests and confirmed production health."],
        ["a5", "Production health check passed."]
      ]);
      expect(stage2.targets[0].targetId).toBe(stage1.targets[0].targetId);
      expect(stage3.targets[0].targetId).toBe(stage1.targets[0].targetId);
    });

    test("criterion identity survives satisfaction changes", () => {
      const c1 = assemble([["a0", "We need to launch the application."], ["a1", "Launch only if the tests pass."]]);
      const c2 = assemble([["a0", "We need to launch the application."], ["a1", "Launch only if the tests pass."], ["a2", "All tests passed."]]);
      expect(c2.criteria[0].criterionId).toBe(c1.criteria[0].criterionId);
    });
  });

  describe("criteria extraction", () => {
    test("deterministic criterion extraction with provenance", () => {
      const out = extractTargetCognitionFromRecord(rec("a1", "Launch only if the tests pass and production health is confirmed."));
      expect(out.criteria).toHaveLength(2);
      for (const c of out.criteria) {
        expect(c.strength).toBe(REQ_REQUIRED);
        expect(c.artifactId).toBe("a1");
      }
    });

    test("criterion provenance differs from satisfaction provenance", () => {
      const { criteria } = assemble([
        ["a0", "We need to launch the application."],
        ["a1", "Launch only if the tests pass."],
        ["a2", "All tests passed."]
      ]);
      const criterion = criteria.find((c) => c.normalizedCriterion.includes("tests"));
      expect(criterion.criterionEvidenceRefs[0].artifactId).toBe("a1");
      expect(criterion.satisfactionEvidenceRefs.length).toBeGreaterThan(0);
      // The criterion-establishing line is never satisfaction evidence.
      expect(criterion.satisfactionEvidenceRefs.some((l) => l.includes("only if"))).toBe(false);
    });

    test("target may exist with zero criteria and is not automatically satisfied", () => {
      const { targets, criteria } = assemble([["a1", "We need to launch the application."]]);
      expect(targets[0].criterionIds).toHaveLength(0);
      expect(criteria).toHaveLength(0);
      expect(targets[0].satisfactionState).toBe(TARGET_UNKNOWN);
    });

    test("unknown criterion is not unsatisfied and vice versa", () => {
      const unknown = assemble([["a0", "We need to launch the application."], ["a1", "Launch only if the tests pass."]]);
      expect(unknown.criteria[0].state).toBe(CRIT_UNKNOWN);
      const unsat = assemble([["a0", "We need to launch the application."], ["a1", "Launch only if the tests pass."], ["a2", "Three tests are still failing."]]);
      expect(unsat.criteria[0].state).toBe(CRIT_UNSATISFIED);
    });
  });

  describe("satisfaction lifecycle", () => {
    test("one satisfied + one unknown required criterion produces partial", () => {
      const { targets } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."]
      ]);
      expect(targets[0].satisfactionState).toBe(TARGET_PARTIAL);
    });

    test("required unsatisfied criterion produces unsatisfied target", () => {
      const { targets } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a4", "The only requirements are passing tests and confirmed production health."],
        ["a5", "Production health check failed."]
      ]);
      expect(targets[0].satisfactionState).toBe(TARGET_UNSATISFIED);
    });

    test("all required satisfied does not claim final satisfied without completeness", () => {
      const { targets } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a5", "Production health check passed."]
      ]);
      expect(targets[0].satisfactionState).not.toBe(TARGET_SATISFIED);
      expect(targets[0].satisfactionState).toBe(TARGET_PARTIAL);
      expect(targets[0].criteriaCompleteness).toBe(COMPLETENESS_UNKNOWN);
    });

    test("explicit criteria completeness permits satisfied target", () => {
      const { targets } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a4", "The only requirements are passing tests and confirmed production health."],
        ["a5", "Production health check passed."]
      ]);
      expect(targets[0].satisfactionState).toBe(TARGET_SATISFIED);
      expect(targets[0].criteriaCompleteness).toBe(COMPLETENESS_COMPLETE);
      // Prior partial state is preserved in history.
      expect(targets[0].satisfactionHistory.length).toBeGreaterThan(0);
    });

    test("conflicting satisfaction evidence produces conflicted criterion and target", () => {
      const { targets, criteria } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a4", "The only requirements are passing tests and confirmed production health."],
        ["a5", "Production health check passed."],
        ["a6", "Production health check failed."]
      ]);
      const health = criteria.find((c) => c.normalizedCriterion.includes("production health"));
      expect(health.state).toBe(CRIT_CONFLICTED);
      expect(targets[0].satisfactionState).toBe(TARGET_CONFLICTED);
    });

    test("legitimate chronology resolves satisfaction conflict with history preserved", () => {
      const { targets, criteria } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."],
        ["a4", "The only requirements are passing tests and confirmed production health."],
        ["a5", "Production health check failed."],
        ["a6", "The health check now passed."]
      ]);
      const health = criteria.find((c) => c.normalizedCriterion.includes("production health"));
      expect(health.state).toBe(CRIT_SATISFIED);
      expect(health.satisfactionHistory.map((h) => h.stage)).toEqual([CRIT_UNSATISFIED, CRIT_SATISFIED]);
      expect(targets[0].satisfactionState).toBe(TARGET_SATISFIED);
    });

    test("ingestion order never resolves satisfaction conflict", () => {
      const out = assemble([
        ["a0", "We need to launch the application."],
        ["a1", "Launch only if the tests pass."],
        ["a2", "All tests passed."],
        ["a3", "The tests are failing."]
      ]);
      expect(out.criteria[0].state).toBe(CRIT_CONFLICTED);
    });

    test("numeric criterion evaluates deterministically", () => {
      const ok = assemble([["a0", "We need to launch the application."], ["a1", "Launch requires latency below 200ms."], ["a2", "Latency measured 173ms."]]);
      const bad = assemble([["a0", "We need to launch the application."], ["a1", "Launch requires latency below 200ms."], ["a2", "Latency measured 241ms."]]);
      expect(ok.criteria[0].state).toBe(CRIT_SATISFIED);
      expect(bad.criteria[0].state).toBe(CRIT_UNSATISFIED);
      expect(ok.criteria[0].numeric.comparator).toBe("<");
      expect(ok.criteria[0].numeric.threshold).toBe(200);
    });

    test("incompatible numeric units never fabricate evaluation", () => {
      const out = assemble([["a0", "We need to launch the application."], ["a1", "Launch requires latency below 200ms."], ["a2", "Latency measured 0.2s."]]);
      expect(out.criteria[0].state).toBe(CRIT_UNKNOWN);
    });
  });

  describe("requirements and aggregation", () => {
    test("required criterion blocks satisfaction while optional does not", () => {
      const blocked = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass."],
        ["a3", "The tests are still failing."]
      ]);
      expect(blocked.targets[0].satisfactionState).toBe(TARGET_UNSATISFIED);
      const optional = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass."],
        ["a3", "The only requirement is passing tests."],
        ["a4", "All tests passed."]
      ]);
      expect(optional.targets[0].satisfactionState).toBe(TARGET_SATISFIED);
    });

    test("no averaging, no percentages", () => {
      const { targets, criteria } = assemble([
        ["a1", "We need to launch the application."],
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."]
      ]);
      expect(targets[0].satisfactionState).toBe(TARGET_PARTIAL);
      expect(targets[0].satisfactionState).not.toMatch(/\d+%/);
      expect(criteria.length).toBe(2);
    });
  });

  describe("rebuild and staleness", () => {
    const fullDocs = [
      ["a1", "We need to launch the application."],
      ["a2", "Launch only if the tests pass and production health is confirmed."],
      ["a3", "All tests passed."],
      ["a4", "The only requirements are passing tests and confirmed production health."],
      ["a5", "Production health check passed."]
    ];

    test("rebuild produces same target and criterion IDs and no duplicate history", () => {
      const a = assemble(fullDocs);
      const b = assemble(fullDocs);
      expect(a.targets[0].targetId).toBe(b.targets[0].targetId);
      expect(JSON.stringify(a.criteria.map((c) => c.criterionId))).toBe(JSON.stringify(b.criteria.map((c) => c.criterionId)));
      expect(JSON.stringify(a.criteria[0].satisfactionHistory)).toBe(JSON.stringify(b.criteria[0].satisfactionHistory));
    });

    test("stale target and criterion disappear when their canonical evidence disappears", () => {
      const withTarget = assemble(fullDocs);
      expect(withTarget.targets.length).toBe(1);
      const without = assemble([
        ["a2", "Launch only if the tests pass and production health is confirmed."],
        ["a3", "All tests passed."]
      ]);
      // Criterion lines without a matching target are skipped (precision).
      expect(without.targets).toHaveLength(0);
      expect(without.criteria).toHaveLength(0);
    });

    test("causal dependency is not required to establish failure", () => {
      const { targets } = assemble([
        ["a1", "We need to deploy the application."],
        ["a2", "Deploy only if the build succeeds."],
        ["a3", "The build failed."]
      ]);
      expect(targets[0].satisfactionState).toBe(TARGET_UNSATISFIED);
    });
  });

  describe("Bret regression boundary", () => {
    test("Bret conversation creates no fabricated targets or criteria", () => {
      const bret = [
        "Alex: my sister said Crumb Together is too cute, she rejected it hard.",
        "Alex: Okay, decided: Second Rise it is.",
        "Alex: Going with the Sellwood spot."
      ].join("\n");
      const out = extractTargetCognitionFromRecord(rec("conv_1", bret));
      expect(out.targets).toHaveLength(0);
      expect(out.criteria).toHaveLength(0);
    });
  });
});
