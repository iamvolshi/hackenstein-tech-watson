jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: { serverTimestamp: jest.fn(() => "TS") }
}));

const { getFirestore } = require("firebase-admin/firestore");
const {
  STATES,
  projectCaseCognition,
  buildCognitionNote,
  readCaseCognition
} = require("../caseCognitionReadiness");

const READY_NOUNS = { status: "ready", discoveredNounCount: 86, existenceNounCount: 86, materializedNounCount: 23 };
const READY_ERIE = { status: "ready", eventsDiscovered: 5, projectionsCreated: 2, currentKnownUnknownCount: 1 };
const READY_SUMMARIES = { status: "complete", counts: { day: 6, week: 6, month: 6, year: 2 } };
const READY_SOURCES = [{ status: "text_extracted" }];
const READY_SIGNALS = [{ chronosStatus: "complete" }];

function readyState(overrides = {}) {
  return { sources: READY_SOURCES, signals: READY_SIGNALS, nounState: READY_NOUNS, erieState: READY_ERIE, summaryState: READY_SUMMARIES, ...overrides };
}

describe("projectCaseCognition (pure)", () => {
  test("empty state projects everything WAITING — never READY from nothing", () => {
    const p = projectCaseCognition({});
    expect(p.components).toEqual({
      ingestion: STATES.WAITING, chronos: STATES.WAITING, nouns: STATES.WAITING,
      erie: STATES.WAITING, summaries: STATES.WAITING
    });
    expect(p.caseCognition).toBe(STATES.WAITING);
  });

  test("all ready -> CASE COGNITION READY + summary-first READY", () => {
    const p = projectCaseCognition(readyState());
    expect(p.caseCognition).toBe(STATES.READY);
    expect(p.summaryFirst).toBe(STATES.READY);
    expect(p.counts.nouns).toEqual({ discovered: 86, existence: 86, materialized: 23 });
    expect(p.counts.erie.events).toBe(5);
    expect(p.counts.summaries).toEqual({ day: 6, week: 6, month: 6, year: 2 });
  });

  test("chronos building -> BUILDING; failed -> FAILED; summary-first tracks it", () => {
    expect(projectCaseCognition(readyState({ signals: [{ chronosStatus: "building" }] })).components.chronos).toBe(STATES.BUILDING);
    expect(projectCaseCognition(readyState({ signals: [{ chronosStatus: "failed" }] })).components.chronos).toBe(STATES.FAILED);
    expect(projectCaseCognition(readyState({ signals: [{ chronosStatus: "failed" }] })).summaryFirst).toBe(STATES.FAILED);
  });

  test("summaries partial -> FAILED with failedPeriods count", () => {
    const p = projectCaseCognition(readyState({ summaryState: { status: "partial", counts: { day: 6 }, failedPeriods: [1, 2] } }));
    expect(p.components.summaries).toBe(STATES.FAILED);
    expect(p.counts.summaryFailedPeriods).toBe(2);
    expect(p.caseCognition).toBe(STATES.FAILED);
  });

  test("nouns/erie missing -> WAITING; building -> BUILDING", () => {
    expect(projectCaseCognition(readyState({ nounState: null })).components.nouns).toBe(STATES.WAITING);
    expect(projectCaseCognition(readyState({ erieState: { status: "building" } })).components.erie).toBe(STATES.BUILDING);
  });

  test("deterministic: identical input -> identical output", () => {
    expect(JSON.stringify(projectCaseCognition(readyState()))).toBe(JSON.stringify(projectCaseCognition(readyState())));
  });
});

describe("buildCognitionNote", () => {
  test("temporal + Chronos building -> incomplete-cognition disclosure, not evidence absence", () => {
    const note = buildCognitionNote({ cognition: projectCaseCognition(readyState({ signals: [{ chronosStatus: "building" }] })), isTemporalQuestion: true });
    expect(note).toMatch(/still processing this case/);
  });

  test("temporal + summaries building -> same disclosure", () => {
    const note = buildCognitionNote({ cognition: projectCaseCognition(readyState({ summaryState: { status: "building" } })), isTemporalQuestion: true });
    expect(note).toMatch(/still processing this case/);
  });

  test("temporal + failed -> processing-failure claim, distinct from absence", () => {
    const note = buildCognitionNote({ cognition: projectCaseCognition(readyState({ summaryState: { status: "failed" } })), isTemporalQuestion: true });
    expect(note).toMatch(/temporal index required .* has not completed/);
  });

  test("ready cognition -> no disclosure", () => {
    expect(buildCognitionNote({ cognition: projectCaseCognition(readyState()), isTemporalQuestion: true })).toBeNull();
    expect(buildCognitionNote({ cognition: projectCaseCognition(readyState()), isTemporalQuestion: false })).toBeNull();
  });

  test("non-temporal + building -> no disclosure; non-temporal + failed -> disclosure", () => {
    expect(buildCognitionNote({ cognition: projectCaseCognition(readyState({ erieState: { status: "building" } })), isTemporalQuestion: false })).toBeNull();
    expect(buildCognitionNote({ cognition: projectCaseCognition(readyState({ erieState: { status: "failed" } })), isTemporalQuestion: false })).toMatch(/failed to complete/);
  });
});

describe("readCaseCognition (bounded, read-only)", () => {
  function memDb(seed = []) {
    const docs = new Map(seed.map((s) => [s.path, { ...s.data, id: s.path.split("/").pop() }]));
    const writes = [];
    const dataOf = (k) => { const d = { ...docs.get(k) }; delete d.id; return d; };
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
      const childPaths = () => [...docs.keys()].filter((k) => k.startsWith(`${path}/`) && k.split("/").length === depth);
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
              return d ? { exists: true, data: () => dataOf(inner) } : { exists: false };
            },
            async set(payload, options) {
              const id = inner.split("/").pop();
              const prior = docs.get(inner);
              docs.set(inner, { ...(options?.merge ? prior || {} : {}), ...payload, id });
              writes.push({ path: inner, payload });
            },
            collection(name) { return collRef(`${inner}/${name}`); }
          };
        },
        limit() { return this; },
        where(field, op, value) {
          return {
            path,
            limit() { return this; },
            async get() {
              const out = childPaths().filter((k) => matches(docs.get(k), field, value)).map(toDoc);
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
    return { db: { collection: (name) => collRef(name) }, writes };
  }

  const UID = "u1";
  const PID = "P1";
  const P = `users/${UID}/projects/${PID}`;

  test("projects existing canonical lifecycle state", async () => {
    const mem = memDb([
      { path: `${P}/sources/s1`, data: { status: "text_extracted" } },
      { path: `${P}/sourceSignals/s1`, data: { chronosStatus: "complete" } },
      { path: `${P}/state/nounSummary`, data: READY_NOUNS },
      { path: `${P}/state/erieLedger`, data: READY_ERIE },
      { path: `${P}/state/chronosSummaryGeneration`, data: READY_SUMMARIES }
    ]);
    getFirestore.mockReturnValue(mem.db);
    const p = await readCaseCognition({ uid: UID, projectId: PID });
    expect(p.caseCognition).toBe(STATES.READY);
    expect(p.components.ingestion).toBe(STATES.READY);
    expect(p.components.chronos).toBe(STATES.READY);
    expect(p.components.erie).toBe(STATES.READY);
    expect(p.components.summaries).toBe(STATES.READY);
    expect(mem.writes).toEqual([]);
  });

  test("missing ERIE state -> ERIE WAITING, case not ready", async () => {
    const mem = memDb([
      { path: `${P}/sources/s1`, data: { status: "text_extracted" } },
      { path: `${P}/sourceSignals/s1`, data: { chronosStatus: "building" } },
      { path: `${P}/state/nounSummary`, data: READY_NOUNS },
      { path: `${P}/state/chronosSummaryGeneration`, data: READY_SUMMARIES }
    ]);
    getFirestore.mockReturnValue(mem.db);
    const p = await readCaseCognition({ uid: UID, projectId: PID });
    expect(p.components.erie).toBe(STATES.WAITING);
    expect(p.components.chronos).toBe(STATES.BUILDING);
    expect(p.caseCognition).toBe(STATES.BUILDING);
    expect(mem.writes).toEqual([]);
  });

  test("read-only: the reader never writes", async () => {
    const mem = memDb([]);
    getFirestore.mockReturnValue(mem.db);
    await readCaseCognition({ uid: UID, projectId: PID });
    expect(mem.writes).toEqual([]);
  });
});
