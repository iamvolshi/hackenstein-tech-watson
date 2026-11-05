jest.mock("firebase-functions", () => ({
  logger: { info: jest.fn(), error: jest.fn(), warn: jest.fn() }
}));
jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: { serverTimestamp: jest.fn(() => "SERVER_TIMESTAMP") }
}));
jest.mock("../artifactReader", () => ({
  readProjectArtifacts: jest.fn(async () => []),
  selectArtifactFirstRecords: jest.fn((records) => ({ records, readPath: "artifacts" })),
  recordCompatibilityUsage: jest.fn(async () => {})
}));
jest.mock("../firestoreBatch", () => ({
  writeBatchesBySize: jest.fn(async (db, operations) => {
    for (const op of operations) {
      if (op.type === "delete") await op.ref.delete();
      else await op.ref.set(op.data, op.options || {});
    }
    return {};
  })
}));

const { getFirestore } = require("firebase-admin/firestore");
const artifactReader = require("../artifactReader");
const chronosSummary = require("../chronosSummaryGenerator");
const {
  affectedAncestors,
  dayKeysFromTimestamps,
  weekKeyOfDay,
  monthKeyOfWeek,
  yearKeyOfMonth,
  refineTemporalSummaries
} = require("../temporalSummaryRefinement");

/* ------------------------------------------------------------------ */
/*  In-memory Firestore lookalike                                      */
/* ------------------------------------------------------------------ */

function memDb(seed = []) {
  const docs = new Map(seed.map((s) => [s.path, { ...s.data, id: s.path.split("/").pop() }]));
  const dataOf = (k) => {
    const d = { ...docs.get(k) };
    delete d.id;
    return d;
  };
  function matches(doc, field, value) {
    const parts = String(field).split(".");
    let v = doc;
    for (const part of parts) {
      if (v === null || v === undefined) return false;
      v = v[part];
    }
    return v === value;
  }
  function docRef(path) {
    return {
      path,
      id: path.split("/").pop(),
      async get() {
        const d = docs.get(path);
        return d ? { exists: true, data: () => dataOf(path) } : { exists: false };
      },
      async set(payload, options = {}) {
        const id = path.split("/").pop();
        const prior = docs.get(path);
        docs.set(path, { ...(options.merge === true ? prior || {} : {}), ...payload, id });
        return { id };
      },
      async delete() {
        docs.delete(path);
      },
      collection(name) {
        return collRef(`${path}/${name}`);
      },
      doc(id) {
        return docRef(`${path}/${id}`);
      }
    };
  }
  function collRef(path) {
    const depth = path.split("/").length + 1;
    const childPaths = () => [...docs.keys()].filter(
      (k) => k.startsWith(`${path}/`) && k.split("/").length === depth
    );
    const toDoc = (k) => ({ id: docs.get(k).id, data: () => dataOf(k), ref: docRef(k) });
    return {
      path,
      doc(id) {
        return docRef(`${path}/${id}`);
      },
      limit() {
        return this;
      },
      where(field, op, value) {
        return {
          path,
          limit() {
            return this;
          },
          async get() {
            const out = childPaths()
              .filter((k) => matches(docs.get(k), field, value))
              .map(toDoc);
            return { docs: out, size: out.length };
          }
        };
      },
      async get() {
        const out = childPaths().map(toDoc);
        return { docs: out, size: out.length };
      }
    };
  }
  return { db: { collection: (name) => collRef(name) }, docs };
}

function evidence(id, createdAt, overrides = {}) {
  return {
    id,
    data: {
      type: "conversation",
      sourceId: "archive.zip",
      projectId: "P1",
      caseId: "P1",
      title: `Conversation ${id}`,
      createdAt,
      updatedAt: createdAt,
      messageCount: 2,
      preview: `Project work discussion ${id}.`,
      checksum: `checksum-${id}`,
      ...overrides
    }
  };
}

const UID = "u1";
const PROJECT_ID = "P1";
const BASE = `users/${UID}/projects/${PROJECT_ID}`;

function seedSummary(tier, dateKey, overrides = {}) {
  const bounds = chronosSummary.periodBounds(tier, dateKey);
  return {
    path: `${BASE}/temporalSummaries/${tier}_${dateKey}`,
    data: {
      summaryId: `${tier}_${dateKey}`,
      chronosSummary: true,
      chronosVersion: 1,
      tier,
      dateKey,
      status: "complete",
      periodStart: bounds.start,
      periodEnd: bounds.end,
      narrative: `prebuilt ${tier} ${dateKey}`,
      ...overrides
    }
  };
}

/* ------------------------------------------------------------------ */
/*  Pure helpers                                                       */
/* ------------------------------------------------------------------ */

describe("temporal membership helpers", () => {
  test("day belongs to its ISO week, month, and year", () => {
    expect(weekKeyOfDay("2026-08-14")).toBe("2026-W33");
    expect(monthKeyOfWeek("2026-W33")).toBe("2026-08");
    expect(yearKeyOfMonth("2026-08")).toBe("2026");
  });

  test("week membership follows the ISO week start across year boundaries", () => {
    expect(weekKeyOfDay("2026-01-01")).toBe("2026-W01");
    // ISO week 2026-W01 begins Mon 2025-12-29, so its month is 2025-12 —
    // deterministic membership by week start, never a fabricated boundary.
    expect(monthKeyOfWeek("2026-W01")).toBe("2025-12");
  });

  test("affectedAncestors derives exactly one ancestor per level, upward only", () => {
    const result = affectedAncestors(["2026-08-14"]);
    expect(result).toEqual({ weeks: ["2026-W33"], months: ["2026-08"], years: ["2026"] });
  });

  test("affectedAncestors merges siblings that share ancestors", () => {
    const result = affectedAncestors(["2026-08-13", "2026-08-14"]);
    expect(result.weeks).toEqual(["2026-W33"]);
    expect(result.months).toEqual(["2026-08"]);
  });

  test("affectedAncestors spans two weeks, two months, two years", () => {
    const result = affectedAncestors(["2025-12-31", "2026-08-14"]);
    // Dec 31 2025 falls in ISO week 2026-W01 (week starts Mon Dec 29 2025).
    expect(result.weeks).toEqual(["2026-W01", "2026-W33"]);
    expect(result.months).toEqual(["2025-12", "2026-08"]);
    expect(result.years).toEqual(["2025", "2026"]);
  });

  test("dayKeysFromTimestamps: undated timestamps never produce a day key", () => {
    expect(dayKeysFromTimestamps([Date.parse("2026-08-14T10:00:00Z"), null, undefined, NaN, "garbage"])).toEqual(["2026-08-14"]);
    expect(dayKeysFromTimestamps([])).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  Period-scoped refinement (DB-level)                                */
/* ------------------------------------------------------------------ */

function buildSeeds() {
  return [
    // 2026 week 33 (Aug 10-16) — affected period
    seedSummary("day", "2026-08-13", { evidenceIds: ["ev-old-1"] }),
    seedSummary("day", "2026-08-14", { evidenceIds: ["ev-old-2"] }),
    seedSummary("week", "2026-W33", { childSummaryIds: ["day_2026-08-13", "day_2026-08-14"] }),
    seedSummary("month", "2026-08", { childSummaryIds: ["week_2026-W33"] }),
    seedSummary("year", "2026", { childSummaryIds: ["month_2026-08"] }),
    // Unrelated periods (Dec 2025) — must never be rebuilt
    seedSummary("day", "2025-12-31", { evidenceIds: ["ev-dec"] }),
    seedSummary("week", "2025-W01", { childSummaryIds: ["day_2025-12-31"] }),
    seedSummary("month", "2025-12", { childSummaryIds: ["week_2025-W01"] }),
    seedSummary("year", "2025", { childSummaryIds: ["month_2025-12"] })
  ];
}

async function runRefine(seed, dayKeys, force = false) {
  const mem = memDb(seed);
  getFirestore.mockReturnValue(mem.db);
  const result = await refineTemporalSummaries({
    userId: UID,
    projectId: PROJECT_ID,
    dayKeys,
    force,
    reason: "test"
  });
  return { result, mem };
}

function docOf(mem, tier, dateKey) {
  const doc = mem.docs.get(`${BASE}/temporalSummaries/${tier}_${dateKey}`);
  return doc ? { data: doc } : undefined;
}

describe("refineTemporalSummaries", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    artifactReader.readProjectArtifacts.mockResolvedValue([
      evidence("ev-a", "2026-08-14T10:00:00.000Z"),
      evidence("ev-b", "2026-08-14T12:00:00.000Z"),
      evidence("ev-c", "2026-08-13T09:00:00.000Z"),
      evidence("ev-dec", "2025-12-31T08:00:00.000Z"),
      evidence("ev-undated", null)
    ]);
  });

  test("rebuilds the affected day and its ancestors only", async () => {
    const { result, mem } = await runRefine(buildSeeds(), ["2026-08-14"]);
    expect(result.status).toBe("complete");
    expect(result.affected).toEqual({ days: ["2026-08-14"], weeks: ["2026-W33"], months: ["2026-08"], years: ["2026"] });

    const day = docOf(mem, "day", "2026-08-14").data;
    expect(day.evidenceIds).toEqual(["ev-a", "ev-b"]);
    expect(day.refinement.status).toBe("ok");
    expect(day.status).toBe("complete");

    const week = docOf(mem, "week", "2026-W33").data;
    expect(week.refinement.status).toBe("ok");
    expect(week.childSummaryIds).toEqual(["day_2026-08-13", "day_2026-08-14"]);
    expect(week.derivedFrom.tier).toBe("day");

    const month = docOf(mem, "month", "2026-08").data;
    expect(month.refinement.status).toBe("ok");
    const year = docOf(mem, "year", "2026").data;
    expect(year.refinement.status).toBe("ok");
    expect(year.childSummaryIds).toEqual(["month_2026-08"]);
  });

  test("unrelated periods are never rebuilt", async () => {
    const { result, mem } = await runRefine(buildSeeds(), ["2026-08-14"]);
    expect(result.affected).toEqual({ days: ["2026-08-14"], weeks: ["2026-W33"], months: ["2026-08"], years: ["2026"] });
    for (const [tier, key] of [["day", "2025-12-31"], ["week", "2025-W01"], ["month", "2025-12"], ["year", "2025"]]) {
      const d = docOf(mem, tier, key).data;
      expect(d.narrative).toBe(`prebuilt ${tier} ${key}`);
      expect(d.refinement).toBeUndefined();
    }
  });

  test("day with no evidence is never fabricated", async () => {
    const { result, mem } = await runRefine(buildSeeds(), ["2026-08-20"]);
    expect(result.status).toBe("complete");
    // No evidence for the day: no summary doc and no stale marker is created.
    expect(docOf(mem, "day", "2026-08-20")).toBeUndefined();
  });

  test("idempotent: repeated refine with unchanged state writes nothing new", async () => {
    const { result: first, mem } = await runRefine(buildSeeds(), ["2026-08-14"]);
    expect(first.writeResult.written).toBeGreaterThan(0);
    const snapshot = JSON.stringify(docOf(mem, "week", "2026-W33").data);

    getFirestore.mockReturnValue(mem.db);
    const second = await refineTemporalSummaries({ userId: UID, projectId: PROJECT_ID, dayKeys: ["2026-08-14"], reason: "test2" });
    expect(second.writeResult.written).toBe(0);
    expect(second.writeResult.skipped).toBeGreaterThan(0);
    expect(JSON.stringify(docOf(mem, "week", "2026-W33").data)).toBe(snapshot);
  });

  test("failed day never yields a falsely ready parent", async () => {
    const spy = jest.spyOn(chronosSummary, "buildDailySummary")
      .mockImplementationOnce(() => {
        throw new Error("DAY_BUILD_FAILED");
      });
    try {
      const { result, mem } = await runRefine(buildSeeds(), ["2026-08-14"]);
      expect(result.status).toBe("partial");
      expect(result.failedPeriods).toEqual([{ tier: "day", dateKey: "2026-08-14", error: "DAY_BUILD_FAILED" }]);
      // The failed day's ancestors stay stale — never upgraded to complete.
      expect(docOf(mem, "week", "2026-W33").data.refinement.status).toBe("stale");
      expect(docOf(mem, "month", "2026-08").data.refinement.status).toBe("stale");
      expect(docOf(mem, "year", "2026").data.refinement.status).toBe("stale");
      const state = mem.docs.get(`${BASE}/state/chronosSummaryGeneration`);
      expect(state.status).toBe("partial");
      expect(state.failedPeriods).toHaveLength(1);
    } finally {
      spy.mockRestore();
    }
  });

  test("retry after failure uses the same canonical summary identity", async () => {
    const spy = jest.spyOn(chronosSummary, "buildDailySummary")
      .mockImplementationOnce(() => {
        throw new Error("DAY_BUILD_FAILED");
      });
    try {
      await runRefine(buildSeeds(), ["2026-08-14"]);
    } finally {
      spy.mockRestore();
    }
    const { result, mem } = await runRefine(buildSeeds(), ["2026-08-14"]);
    expect(result.status).toBe("complete");
    expect(docOf(mem, "day", "2026-08-14").data.summaryId).toBe("day_2026-08-14");
    expect(docOf(mem, "week", "2026-W33").data.summaryId).toBe("week_2026-W33");
    expect(docOf(mem, "year", "2026").data.summaryId).toBe("year_2026");
  });

  test("no period keys is a clean no-op", async () => {
    const { result } = await runRefine(buildSeeds(), []);
    expect(result.status).toBe("skipped");
    expect(result.reason).toBe("no_periods");
  });
});
