const {
  MAX_PAGE_SIZE,
  encodeCursor,
  decodeCursor,
  normalizeSearch,
  validateInventoryQuery,
  confidenceLabel,
  matchesFilters,
  listProjection
} = require("../recoveryQuery");

function item(overrides = {}) {
  return {
    recoveryId: "recovery_aaaaaaaaaaaaaaaaaaaaaaaa",
    title: "SHERLOCK Architecture Handoff",
    artifactType: "handoff",
    projectId: "case-1",
    projectLabel: "SHERLOCK",
    origin: "user_created",
    confidence: 0.81,
    sourceConversationTitle: "Architecture work",
    contentPreview: "Canonical data model and security plan",
    classification: { signals: ["architecture"] },
    exactDuplicateOf: null,
    revisionGroupId: null,
    ...overrides
  };
}

describe("bounded recovery inventory query contract", () => {
  test("defaults to 25 and caps pages at 50", () => {
    expect(validateInventoryQuery({}).pageSize).toBe(25);
    expect(validateInventoryQuery({ pageSize: MAX_PAGE_SIZE }).pageSize).toBe(50);
    expect(() => validateInventoryQuery({ pageSize: 51 })).toThrow(/pageSize/);
    expect(() => validateInventoryQuery({ pageSize: 0 })).toThrow(/pageSize/);
  });

  test("cursor round trips and malformed cursors fail closed", () => {
    const cursor = encodeCursor({ v: 1, value: "sort|recovery" });
    expect(decodeCursor(cursor)).toEqual({ v: 1, value: "sort|recovery" });
    expect(() => decodeCursor("not-a-cursor")).toThrow(/Invalid inventory cursor/);
    expect(() => decodeCursor(encodeCursor({ v: 99, value: "x" }))).toThrow();
  });

  test.each([
    [{ category: "handoff" }, true],
    [{ category: "prompt" }, false],
    [{ projectLabel: "sherlock" }, true],
    [{ origin: "user_created" }, true],
    [{ origin: "copied_source" }, false],
    [{ duplicate: "unique" }, true],
    [{ duplicate: "exact" }, false],
    [{ revision: "ungrouped" }, true],
    [{ revision: "grouped" }, false],
    [{ confidence: "high" }, true],
    [{ confidence: "low" }, false],
    [{ unclassified: true }, false],
    [{ search: "canonical security" }, true],
    [{ search: "semantic body search" }, false]
  ])("applies supported filter %#", (input, expected) => {
    expect(matchesFilters(item(), validateInventoryQuery(input))).toBe(expected);
  });

  test("rejects unsupported category, origin, duplicate, revision, confidence, and sort", () => {
    for (const input of [
      { category: "secret" }, { origin: "admin" }, { duplicate: "maybe" },
      { revision: "latest" }, { confidence: "perfect" }, { sort: "arbitrary.path" }
    ]) expect(() => validateInventoryQuery(input)).toThrow();
  });

  test("search is normalized, bounded metadata search", () => {
    expect(normalizeSearch("  SHERLOCK—Architecture!! ")).toBe("sherlock architecture");
    expect(normalizeSearch("x".repeat(500)).length).toBeLessThanOrEqual(200);
  });

  test("confidence labels are deterministic", () => {
    expect(confidenceLabel(0.75)).toBe("high");
    expect(confidenceLabel(0.5)).toBe("medium");
    expect(confidenceLabel(0.49)).toBe("low");
  });

  test("overlay changes display fields without mutating canonical fields", () => {
    const projection = listProjection(item(), {
      displayTitle: "Reviewed Handoff",
      chosenCategory: "architecture_note",
      projectLabel: "Sherlock",
      reviewStatus: "reviewed"
    });
    expect(projection).toMatchObject({
      title: "Reviewed Handoff",
      canonicalTitle: "SHERLOCK Architecture Handoff",
      artifactType: "architecture_note",
      canonicalArtifactType: "handoff",
      reviewed: true,
      hasOverlay: true
    });
  });
});
