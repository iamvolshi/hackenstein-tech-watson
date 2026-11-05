const {
  extractLeadingAction,
  buildUnknownActionDistribution,
  cumulativeCoverage,
  assessEventClassCandidates
} = require("../erieEventVocabulary");

function commitment(obligation, state = "unknown", id = "c") {
  return { commitmentId: id, obligation, state };
}

describe("ERIE event vocabulary discovery", () => {
  test("leading action extraction is deterministic", () => {
    expect(extractLeadingAction("fix the authentication bug")).toBe("fix");
    expect(extractLeadingAction("fix the authentication bug")).toBe("fix");
    expect(extractLeadingAction("review the report")).toBe("review");
    expect(extractLeadingAction("deploy the application")).toBe("deploy");
    expect(extractLeadingAction("call Alice")).toBe("call");
    expect(extractLeadingAction("update the documentation")).toBe("update");
  });

  test("discourse fillers are skipped deterministically", () => {
    expect(extractLeadingAction("just fix the bug")).toBe("fix");
    expect(extractLeadingAction("just check the logs")).toBe("check");
    expect(extractLeadingAction("I'll handle it")).toBe("handle");
    expect(extractLeadingAction("then update the docs")).toBe("update");
  });

  test("no semantic verb merging", () => {
    expect(extractLeadingAction("fix the bug")).toBe("fix");
    expect(extractLeadingAction("repair the bug")).toBe("repair");
    expect(extractLeadingAction("make a plan")).toBe("make");
    expect(extractLeadingAction("create a plan")).toBe("create");
  });

  test("empty obligation yields null, not a guess", () => {
    expect(extractLeadingAction("")).toBeNull();
    expect(extractLeadingAction("just the")).toBeNull();
  });

  test("unknown population counted correctly and distribution is deterministic", () => {
    const commitments = [
      commitment("fix the bug", "unknown", "c1"),
      commitment("fix the bug", "unknown", "c2"),
      commitment("update docs", "unknown", "c3"),
      commitment("send the contract", "fulfilled", "c4"),
      commitment("bake a cake", "open", "c5")
    ];
    const a = buildUnknownActionDistribution(commitments);
    const b = buildUnknownActionDistribution(commitments);
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    expect(a).toHaveLength(2); // only unknown-state commitments
    expect(a[0].action).toBe("fix");
    expect(a[0].count).toBe(2);
    expect(a[0].pct).toBe(66.7);
    expect(a[0].exampleCommitmentIds).toContain("c1");
  });

  test("cumulative coverage is deterministic and sorted", () => {
    const distribution = buildUnknownActionDistribution([
      commitment("fix a"), commitment("fix b"), commitment("fix c"),
      commitment("update d"), commitment("update e"),
      commitment("review f"),
      commitment("deploy g"),
      commitment("write h")
    ]);
    const coverage = cumulativeCoverage(distribution, [1, 2, 3, 5]);
    expect(coverage[0]).toEqual({ topN: 1, covered: 3, pct: 37.5 });
    expect(coverage[1]).toEqual({ topN: 2, covered: 5, pct: 62.5 });
    expect(coverage[2]).toEqual({ topN: 3, covered: 6, pct: 75 });
  });

  test("admission candidates require material occurrence", () => {
    const distribution = buildUnknownActionDistribution([
      commitment("fix a"), commitment("fix b"), commitment("fix c"), commitment("fix d"),
      commitment("update e"), commitment("update f"), commitment("update g"),
      commitment("see h"), commitment("see i"), commitment("see j"), commitment("see k"), commitment("see l"), commitment("see m")
    ]);
    const candidates = assessEventClassCandidates(distribution, 4);
    expect(candidates.map((c) => c.action).sort()).toEqual(["fix", "see"]);
    const highBar = assessEventClassCandidates(distribution, 6);
    expect(highBar.map((c) => c.action)).toEqual(["see"]);
  });

  test("example obligations preserve commitment identities", () => {
    const distribution = buildUnknownActionDistribution([
      commitment("fix the auth bug", "unknown", "cmmt_abc"),
      commitment("fix the auth bug", "unknown", "cmmt_def")
    ]);
    expect(distribution[0].exampleObligations).toContain("fix the auth bug");
    expect(distribution[0].exampleCommitmentIds).toEqual(["cmmt_abc", "cmmt_def"]);
  });
});
