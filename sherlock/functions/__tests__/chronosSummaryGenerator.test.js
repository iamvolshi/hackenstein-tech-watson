jest.mock("firebase-functions", () => ({ logger: { info: jest.fn(), error: jest.fn() } }));
jest.mock("firebase-functions/v2/firestore", () => ({
  onDocumentWritten: jest.fn(() => jest.fn())
}));
jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: {
    serverTimestamp: jest.fn(() => "SERVER_TIMESTAMP")
  }
}));

const {
  buildChronosHierarchy,
  normalizeEvidenceRecord,
  getPeriodKeys
} = require("../chronosSummaryGenerator");

function evidence(id, createdAt, overrides = {}) {
  return {
    id,
    data: {
      type: "conversation",
      sourceId: "archive.zip",
      projectId: "project_sherlock_live",
      title: `Conversation ${id}`,
      createdAt,
      updatedAt: createdAt,
      messageCount: 4,
      preview: `Project Sherlock decision and milestone discussion ${id}. What remains open?`,
      checksum: `checksum-${id}`,
      ...overrides
    }
  };
}

describe("Chronos summary generation", () => {
  test("daily generation records counts, timestamps, sections, and confidence", () => {
    const hierarchy = buildChronosHierarchy([
      evidence("a", "2026-01-05T10:00:00.000Z"),
      evidence("b", "2026-01-05T12:00:00.000Z", { type: "artifact", title: "Design artifact" })
    ]);

    expect(hierarchy.counts.day).toBe(1);
    const day = hierarchy.levels.day[0];
    expect(day.summaryId).toBe("day_2026-01-05");
    expect(day.evidenceCount).toBe(2);
    expect(day.conversationCount).toBe(1);
    expect(day.artifactCount).toBe(2);
    expect(day.firstTimestamp).toBe("2026-01-05T10:00:00.000Z");
    expect(day.lastTimestamp).toBe("2026-01-05T12:00:00.000Z");
    expect(day.sections).toHaveProperty("whatHappened");
    expect(day.sections).toHaveProperty("projectsWorkedOn");
    expect(day.sections).toHaveProperty("majorIdeas");
    expect(day.sections).toHaveProperty("decisionsMade");
    expect(day.sections).toHaveProperty("openQuestions");
    expect(day.confidence).toBeGreaterThan(0);
  });

  test("weekly, monthly, and yearly summaries derive only from the level below", () => {
    const hierarchy = buildChronosHierarchy([
      evidence("a", "2026-01-05T10:00:00.000Z"),
      evidence("b", "2026-01-06T10:00:00.000Z"),
      evidence("c", "2026-01-15T10:00:00.000Z")
    ]);

    expect(hierarchy.counts.day).toBe(3);
    expect(hierarchy.counts.week).toBe(2);
    expect(hierarchy.counts.month).toBe(1);
    expect(hierarchy.counts.year).toBe(1);

    for (const week of hierarchy.levels.week) {
      expect(week.derivedFrom.tier).toBe("day");
      expect(week.childSummaryIds.every((id) => id.startsWith("day_"))).toBe(true);
    }
    const month = hierarchy.levels.month[0];
    expect(month.derivedFrom.tier).toBe("week");
    expect(month.childSummaryIds.every((id) => id.startsWith("week_"))).toBe(true);

    const year = hierarchy.levels.year[0];
    expect(year.derivedFrom.tier).toBe("month");
    expect(year.childSummaryIds).toEqual(["month_2026-01"]);
  });

  test("monthly summaries are generated from weekly summaries, not evidence", () => {
    const hierarchy = buildChronosHierarchy([
      evidence("a", "2026-03-02T10:00:00.000Z"),
      evidence("b", "2026-03-09T10:00:00.000Z")
    ]);

    const month = hierarchy.levels.month[0];
    expect(month.derivedFrom).toEqual({
      tier: "week",
      summaryIds: hierarchy.levels.week.map((summary) => summary.summaryId)
    });
    expect(month.evidenceIds).toBeUndefined();
  });

  test("deterministic rebuild produces identical hierarchy content", () => {
    const records = [
      evidence("b", "2026-02-01T12:00:00.000Z"),
      evidence("a", "2026-01-31T12:00:00.000Z")
    ];

    const first = buildChronosHierarchy(records);
    const second = buildChronosHierarchy(records);
    expect(second.summaries).toEqual(first.summaries);
  });

  test("regeneration hash changes when evidence content changes", () => {
    const original = buildChronosHierarchy([
      evidence("a", "2026-01-05T10:00:00.000Z", { preview: "Original project decision." })
    ]);
    const changed = buildChronosHierarchy([
      evidence("a", "2026-01-05T10:00:00.000Z", { preview: "Updated project decision with a milestone." })
    ]);

    expect(changed.levels.day[0].sourceHash).not.toBe(original.levels.day[0].sourceHash);
    expect(changed.levels.week[0].sourceHash).not.toBe(original.levels.week[0].sourceHash);
    expect(changed.levels.month[0].sourceHash).not.toBe(original.levels.month[0].sourceHash);
    expect(changed.levels.year[0].sourceHash).not.toBe(original.levels.year[0].sourceHash);
  });

  test("chronological ordering is stable regardless of input order", () => {
    const hierarchy = buildChronosHierarchy([
      evidence("late", "2026-04-03T10:00:00.000Z"),
      evidence("early", "2026-04-01T10:00:00.000Z"),
      evidence("middle", "2026-04-02T10:00:00.000Z")
    ]);

    expect(hierarchy.levels.day.map((summary) => summary.summaryId)).toEqual([
      "day_2026-04-01",
      "day_2026-04-02",
      "day_2026-04-03"
    ]);
  });

  test("empty-period behavior produces no summary documents", () => {
    const hierarchy = buildChronosHierarchy([]);
    expect(hierarchy.counts).toEqual({ evidence: 0, day: 0, week: 0, month: 0, year: 0 });
    expect(hierarchy.summaries).toEqual([]);
  });

  test("untimestamped evidence is excluded from summaries", () => {
    const hierarchy = buildChronosHierarchy([
      evidence("a", "2026-05-01T10:00:00.000Z"),
      { id: "missing", data: { title: "No timestamp", preview: "Untimestamped content" } }
    ]);

    expect(hierarchy.counts.evidence).toBe(1);
    expect(hierarchy.levels.day[0].evidenceCount).toBe(1);
  });

  test("period keys use ISO week dates", () => {
    const normalized = normalizeEvidenceRecord(evidence("a", "2026-01-01T10:00:00.000Z"));
    expect(normalized.keys).toEqual(getPeriodKeys(Date.parse("2026-01-01T10:00:00.000Z")));
    expect(normalized.keys.week).toBe("2026-W01");
  });
});
