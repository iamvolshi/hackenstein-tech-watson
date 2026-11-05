jest.mock("firebase-functions", () => ({
  logger: { info: jest.fn(), error: jest.fn(), warn: jest.fn() }
}));

const { readSummaryHierarchyAtScope } = require("../temporalHierarchyRetrieval");
const { resolveTemporalScope } = require("../temporalScopeResolver");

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
  function collRef(path) {
    const depth = path.split("/").length + 1;
    const childPaths = () => [...docs.keys()].filter(
      (k) => k.startsWith(`${path}/`) && k.split("/").length === depth
    );
    const toDoc = (k) => ({ id: docs.get(k).id, data: () => dataOf(k) });
    return {
      path,
      doc(id) {
        const inner = `${path}/${id}`;
        return {
          path: inner,
          id,
          async get() {
            const d = docs.get(inner);
            return d ? { exists: true, id: d.id, data: () => dataOf(inner) } : { exists: false };
          },
          collection(name) {
            return collRef(`${inner}/${name}`);
          }
        };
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

const UID = "u1";
const PROJECT_ID = "P1";
const BASE = `users/${UID}/projects/${PROJECT_ID}`;

function seedSummary(tier, dateKey, narrative, overrides = {}) {
  return {
    path: `${BASE}/temporalSummaries/${tier}_${dateKey}`,
    data: {
      summaryId: `${tier}_${dateKey}`,
      chronosSummary: true,
      chronosVersion: 1,
      tier,
      dateKey,
      status: "complete",
      narrative,
      sections: { dominantThemes: [] },
      childSummaryIds: [],
      ...overrides
    }
  };
}

function expandedQuery(terms) {
  return { expandedTerms: terms, phrases: [] };
}

describe("readSummaryHierarchyAtScope", () => {
  test("year question starts at the YEAR summary", async () => {
    const scope = resolveTemporalScope("What happened in 2026?");
    expect(scope.level).toBe("year");
    const mem = memDb([
      seedSummary("year", "2026", "In 2026 WATSON experienced significant export work in August.", {
        childSummaryIds: ["month_2026-08"]
      }),
      seedSummary("month", "2026-08", "August 2026 was dominated by export milestones.")
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["export"])
    });
    expect(result.descended).toBe(false);
    expect(result.level).toBe("year");
    expect(result.summariesRead).toBe(1);
    expect(result.windows.length).toBeGreaterThan(0);
    expect(result.windows[0].artifactId).toBe("summary:year_2026");
    expect(result.windows[0].conversationTitle).toContain("year summary 2026");
  });

  test("sufficient broad summary does not descend", async () => {
    const scope = resolveTemporalScope("What happened in 2026?");
    const mem = memDb([
      seedSummary("year", "2026", "The year covered the full Second Rise and Crumb Together campaign.", {
        childSummaryIds: ["month_2026-08"]
      }),
      seedSummary("month", "2026-08", "Month detail that would only matter on descent.")
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["campaign"])
    });
    expect(result.descended).toBe(false);
    expect(result.windows.length).toBe(1);
    expect(result.windows[0].artifactId).toBe("summary:year_2026");
  });

  test("insufficient year summary descends via childSummaryIds to MONTH", async () => {
    const scope = resolveTemporalScope("What happened in 2026?");
    const mem = memDb([
      seedSummary("year", "2026", "Broad year narrative without the answer.", {
        childSummaryIds: ["month_2026-08"]
      }),
      seedSummary("month", "2026-08", "The August export surge began here.", {
        childSummaryIds: ["week_2026-W33"]
      })
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["export"])
    });
    expect(result.descended).toBe(true);
    expect(result.level).toBe("month");
    expect(result.childSummariesRead).toBe(1);
    expect(result.windows.length).toBeGreaterThan(0);
    expect(result.windows[0].artifactId).toBe("summary:month_2026-08");
  });

  test("month question starts at the MONTH summary", async () => {
    const scope = resolveTemporalScope("What happened in August 2026?");
    expect(scope.level).toBe("month");
    const mem = memDb([
      seedSummary("month", "2026-08", "August 2026: the launch target moved forward.")
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["launch"])
    });
    expect(result.descended).toBe(false);
    expect(result.level).toBe("month");
    expect(result.windows[0].artifactId).toBe("summary:month_2026-08");
  });

  test("day question starts at the DAY summary", async () => {
    const scope = resolveTemporalScope("What happened on 2026-08-14?");
    expect(scope.level).toBe("day");
    const mem = memDb([
      seedSummary("day", "2026-08-14", "Alice was hired on this day.", {
        evidenceIds: ["ev-hire"]
      })
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["hired"])
    });
    expect(result.descended).toBe(false);
    expect(result.level).toBe("day");
    expect(result.windows[0].artifactId).toBe("summary:day_2026-08-14");
  });

  test("year-less month matches by suffix across bounded summaries", async () => {
    const scope = resolveTemporalScope("What happened in August?");
    expect(scope.dateKeySuffix).toBe("-08");
    const mem = memDb([
      seedSummary("month", "2025-08", "August 2025 work."),
      seedSummary("month", "2026-08", "August 2026 work."),
      seedSummary("month", "2026-09", "September 2026 — must never match.")
    ]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["work"])
    });
    expect(result.summariesRead).toBe(2);
    const ids = result.windows.map((w) => w.artifactId).sort();
    expect(ids).toEqual(["summary:month_2025-08", "summary:month_2026-08"]);
  });

  test("summary absence is never evidence absence: empty result falls back", async () => {
    const scope = resolveTemporalScope("What happened in 2026?");
    const mem = memDb([]);
    const result = await readSummaryHierarchyAtScope({
      db: mem.db,
      uid: UID,
      projectId: PROJECT_ID,
      scope,
      expandedQuery: expandedQuery(["anything"])
    });
    expect(result.windows).toEqual([]);
    expect(result.summariesRead).toBe(0);
  });

  test("no temporal scope yields an empty report without touching summaries", async () => {
    const scope = resolveTemporalScope("Why did the export fail?");
    expect(scope).toBeNull();
  });
});
