const {
  evaluateSourceSignals,
  checkIndexingReadiness,
  buildIndexingWarningResponse
} = require("../sherlockReadiness");

describe("Ask Sherlock indexing readiness gate (Phase 2 regression)", () => {
  test("all sources complete -> ready", () => {
    const result = evaluateSourceSignals([
      { sourceId: "s1", chronosStatus: "complete" },
      { sourceId: "s2", chronosStatus: "complete_with_warnings" }
    ]);
    expect(result.ready).toBe(true);
    expect(result.state).toBe("complete");
  });

  test("empty signals (legacy case) -> ready", () => {
    const result = evaluateSourceSignals([]);
    expect(result.ready).toBe(true);
  });

  test("active building/queued sources -> NOT ready (canonical artifacts still building)", () => {
    const result = evaluateSourceSignals([
      { sourceId: "s1", chronosStatus: "complete" },
      { sourceId: "s2", chronosStatus: "building" },
      { sourceId: "s3", chronosStatus: "queued" }
    ]);
    expect(result.ready).toBe(false);
    expect(result.state).toBe("indexing");
    expect(result.activeSources).toEqual(["s2", "s3"]);
    expect(result.reason).toContain("still being built");
  });

  test("failed/timed_out sources -> NOT ready (incomplete canonical evidence)", () => {
    const result = evaluateSourceSignals([
      { sourceId: "s1", chronosStatus: "failed" },
      { sourceId: "s2", chronosStatus: "timed_out" }
    ]);
    expect(result.ready).toBe(false);
    expect(result.state).toBe("incomplete");
    expect(result.reason).toContain("did not complete indexing");
  });

  test("legacy status field fallback is honored", () => {
    const result = evaluateSourceSignals([
      { sourceId: "s1", status: "building" }
    ]);
    expect(result.ready).toBe(false);
    expect(result.state).toBe("indexing");
  });

  test("warning response blocks explicitly and never claims a completed search", () => {
    const readiness = {
      ready: false,
      state: "indexing",
      reason: "Canonical artifacts are still being built (2 sources indexing).",
      counts: { active: 2, incomplete: 0, complete: 0 }
    };
    const built = buildIndexingWarningResponse(readiness);
    expect(built.response).toContain("still indexing");
    expect(built.response).not.toMatch(/searched (all|the complete|every)/i);
    expect(built.confidence.level).toBe("insufficient");
  });

  test("checkIndexingReadiness reads sourceSignals and classifies", async () => {
    const snapshot = { docs: [
      { id: "s1", data: () => ({ chronosStatus: "complete" }) },
      { id: "s2", data: () => ({ chronosStatus: "building" }) }
    ] };
    const sourceSignals = { limit: () => sourceSignals, get: jest.fn(async () => snapshot) };
    const projectDoc = { collection: jest.fn(() => sourceSignals) };
    const db = { collection: jest.fn(() => ({ doc: jest.fn(() => ({ collection: jest.fn(() => ({ doc: jest.fn(() => projectDoc) })) })) })) };
    const result = await checkIndexingReadiness({ db, uid: "u1", projectId: "p1" });
    expect(result.ready).toBe(false);
    expect(result.state).toBe("indexing");
    expect(result.counts.active).toBe(1);
  });

  test("read failure does not block (no evidence readiness gate)", async () => {
    const sourceSignals = { limit: () => sourceSignals, get: jest.fn(async () => { throw new Error("denied"); }) };
    const projectDoc = { collection: jest.fn(() => sourceSignals) };
    const db = { collection: jest.fn(() => ({ doc: jest.fn(() => ({ collection: jest.fn(() => ({ doc: jest.fn(() => projectDoc) })) })) })) };
    const result = await checkIndexingReadiness({ db, uid: "u1", projectId: "p1" });
    expect(result.ready).toBe(true);
  });
});
