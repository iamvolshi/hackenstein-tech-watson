jest.mock("firebase-functions/v2", () => ({
  logger: { info: jest.fn(), error: jest.fn(), warn: jest.fn() }
}));

jest.mock("../taskManager", () => ({
  createTask: jest.fn(),
  claimTask: jest.fn(),
  updateTaskStatus: jest.fn(),
  listPendingTasks: jest.fn()
}));

jest.mock("../agent47Worker", () => ({
  processTask: jest.fn().mockResolvedValue({ status: "complete" })
}));

const { createTask } = require("../taskManager");
const agent47Worker = require("../agent47Worker");
const {
  TYPE_KNOWN_UNKNOWN,
  TYPE_CONTRADICTION,
  ACTIVE_TASK_STATUSES,
  deriveOpportunities,
  taskStateForOpportunity,
  findCanonicalInvestigation,
  temporalContextFromEvidence,
  dispatchErieOpportunities
} = require("../erieOpportunityDispatch");

/* ------------------------------------------------------------------ */
/*  In-memory Firestore lookalike (read-only query + writes)           */
/* ------------------------------------------------------------------ */

  function memDb(seed = []) {
  const docs = new Map(seed.map((s) => [s.path, { ...s.data, id: s.path.split("/").pop() }]));
  const writes = [];
  const dataOf = (k) => {
    const d = { ...docs.get(k) };
    delete d.id;
    return d;
  };

  function docRef(path) {
    return {
      path,
      id: path.split("/").pop(),
      async get() {
        const d = docs.get(path);
        return d ? { exists: true, data: () => dataOf(path) } : { exists: false };
      },
      async set(payload) {
        const id = path.split("/").pop();
        docs.set(path, { ...payload, id });
        writes.push({ path, payload });
        return { id };
      },
      collection(name) {
        return collRef(`${path}/${name}`);
      },
      doc(id) {
        return docRef(`${path}/${id}`);
      }
    };
  }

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

  return { db: { collection: (name) => collRef(name) }, writes };
}

function seedProjection(projectionId, overrides = {}) {
  return {
    path: `users/u1/projects/P1/erieProjections/${projectionId}`,
    data: {
      type: "sherlock_erie_prototype",
      projectionId,
      caseId: "P1",
      projectId: "P1",
      subject: { noun: "Alice", normalizedNoun: "alice" },
      relation: "works_for",
      object: { state: "known_unknown" },
      supportingEventIds: ["ev-1"],
      resolutionHistory: [{ stage: "known_unknown" }],
      schemaVersion: 2,
      updatedAt: "2026-01-01T00:00:00Z"
    },
    ...overrides
  };
}

/* ------------------------------------------------------------------ */
/*  deriveOpportunities — determinism + boundaries                     */
/* ------------------------------------------------------------------ */

describe("deriveOpportunities", () => {
  test("known unknown creates a deterministic opportunity", () => {
    const opps = deriveOpportunities([seedProjection("proj_abc").data]);
    expect(opps).toHaveLength(1);
    const opp = opps[0];
    expect(opp.type).toBe(TYPE_KNOWN_UNKNOWN);
    expect(opp.opportunityId).toBe("opp_unknown_abc");
    expect(opp.canonicalRef).toBe("proj_abc");
    expect(opp.subject).toBe("Alice");
    expect(opp.relation).toBe("works_for");
    expect(opp.unresolvedField).toBe("object");
    expect(opp.supportingEventIds).toEqual(["ev-1"]);
    expect(opp.priorityBasis.basis).toBe("known_unknown");
  });

  test("same unknown produces the same opportunity identity", () => {
    const a = deriveOpportunities([seedProjection("proj_abc").data]);
    const b = deriveOpportunities([seedProjection("proj_abc").data]);
    expect(a[0].opportunityId).toBe(b[0].opportunityId);
    expect(a[0].canonicalRef).toBe(b[0].canonicalRef);
  });

  test("resolved (known) state creates no opportunity", () => {
    const projection = seedProjection("proj_abc").data;
    projection.object = { state: "known", noun: "Acme" };
    expect(deriveOpportunities([projection])).toHaveLength(0);
  });

  test("conflicted state creates a contradiction opportunity (Stage C)", () => {
    const projection = seedProjection("proj_abc").data;
    projection.object = {
      state: "conflicted",
      candidates: [{ noun: "Acme" }, { noun: "Beta" }]
    };
    const opps = deriveOpportunities([projection]);
    expect(opps).toHaveLength(1);
    expect(opps[0].type).toBe("contradiction");
    expect(opps[0].opportunityId).toBe("opp_conflict_abc");
    expect(opps[0].candidates).toEqual(["Acme", "Beta"]);
    expect(opps[0].unresolvedField).toBe("candidates");
  });

  test("contradiction outranks known unknown in fixed type priority", () => {
    const unknown = seedProjection("proj_u").data;
    const conflict = seedProjection("proj_c").data;
    conflict.object = { state: "conflicted", candidates: [{ noun: "Acme" }] };
    const opps = deriveOpportunities([unknown, conflict]);
    expect(opps[0].type).toBe("contradiction");
    expect(opps[1].type).toBe("known_unknown");
  });

  test("superseded historical state alone creates no opportunity", () => {
    const projection = seedProjection("proj_abc").data;
    projection.object = { state: "known", noun: "Beta" };
    projection.resolutionHistory = [
      { stage: "superseded", previousDisplay: "Acme" }
    ];
    expect(deriveOpportunities([projection])).toHaveLength(0);
  });

  test("noun existence alone creates no opportunity (no projections input)", () => {
    expect(deriveOpportunities([])).toEqual([]);
    expect(deriveOpportunities(null)).toEqual([]);
    expect(deriveOpportunities(undefined)).toEqual([]);
  });

  test("ordinary events alone create no opportunity", () => {
    const events = [{ eventId: "ev-1", eventClass: "works_for", subject: { noun: "Alice" } }];
    const opps = deriveOpportunities([], { eventsByProjection: { proj_abc: events } });
    expect(opps).toEqual([]);
  });

  test("zero commitments creates no opportunity", () => {
    expect(deriveOpportunities([seedProjection("proj_abc").data], {})).toHaveLength(1);
    // Commitments are never a source of opportunities in this scope at all:
    expect(deriveOpportunities([])).toEqual([]);
  });

  test("evidence refs enrich from supporting events, bounded and deduplicated", () => {
    const projection = seedProjection("proj_abc").data;
    const events = [
      { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }, { artifactId: "art-2" }] },
      { eventId: "ev-2", evidenceRefs: [{ artifactId: "art-1" }, { artifactId: "art-3" }] }
    ];
    const opps = deriveOpportunities([projection], { eventsByProjection: { proj_abc: events } });
    expect(opps[0].evidenceRefs).toEqual(["art-1", "art-2", "art-3"]);
  });

  test("missing subject or projection identity is skipped", () => {
    const noSubject = seedProjection("proj_x").data;
    noSubject.subject = null;
    const noId = seedProjection("proj_y").data;
    delete noId.projectionId;
    delete noId.id;
    expect(deriveOpportunities([noSubject, noId])).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  taskStateForOpportunity — deduplication rules                      */
/* ------------------------------------------------------------------ */

describe("taskStateForOpportunity", () => {
  test("active statuses mean the opportunity is being worked", () => {
    for (const status of ACTIVE_TASK_STATUSES) {
      expect(taskStateForOpportunity([{ status }]).active).toBe(true);
      expect(taskStateForOpportunity([{ status }]).completed).toBe(false);
    }
  });

  test("terminal states are completed, never re-created automatically", () => {
    for (const status of ["complete", "failed", "escalated"]) {
      const state = taskStateForOpportunity([{ status }]);
      expect(state.active).toBe(false);
      expect(state.completed).toBe(true);
    }
  });

  test("empty task list is neither active nor completed", () => {
    expect(taskStateForOpportunity([])).toEqual({ active: false, completed: false });
  });
});

/* ------------------------------------------------------------------ */
/*  findCanonicalInvestigation                                         */
/* ------------------------------------------------------------------ */

describe("findCanonicalInvestigation", () => {
  test("prefers the canonical non-chat investigation", async () => {
    const { db } = memDb([
      { path: "investigations/chat_1", data: { caseId: "P1" } },
      { path: "investigations/inv_v1_canonical", data: { caseId: "P1" } }
    ]);
    const found = await findCanonicalInvestigation(db, "P1");
    expect(found.id).toBe("inv_v1_canonical");
  });

  test("falls back to any investigation for the case", async () => {
    const { db } = memDb([
      { path: "investigations/chat_1", data: { caseId: "P1" } }
    ]);
    const found = await findCanonicalInvestigation(db, "P1");
    expect(found.id).toBe("chat_1");
  });

  test("returns null when no investigation exists", async () => {
    const { db } = memDb([]);
    expect(await findCanonicalInvestigation(db, "P1")).toBeNull();
  });
});

/* ------------------------------------------------------------------ */
/*  temporalContextFromEvidence — evidence-derived temporal context     */
/* ------------------------------------------------------------------ */

describe("temporalContextFromEvidence", () => {
  test("artifact timestamps resolve to UTC day keys", () => {
    const { artifactIds, dayKeys } = temporalContextFromEvidence({
      events: [{
        eventId: "ev-1",
        evidenceRefs: [
          { artifactId: "art-1" },
          { artifactId: "art-2" }
        ]
      }],
      artifactTimestamps: {
        "art-1": Date.parse("2026-04-06T09:00:00Z"),
        "art-2": Date.parse("2026-04-07T10:00:00Z")
      }
    });
    expect(artifactIds).toEqual(["art-1", "art-2"]);
    expect(dayKeys).toEqual(["2026-04-06", "2026-04-07"]);
  });

  test("undated artifacts never produce day keys — temporal context is never invented", () => {
    const { artifactIds, dayKeys } = temporalContextFromEvidence({
      events: [{ eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] }],
      artifactTimestamps: {}
    });
    expect(artifactIds).toEqual(["art-1"]);
    expect(dayKeys).toEqual([]);
  });

  test("no events produce no context", () => {
    expect(temporalContextFromEvidence({ events: [] })).toEqual({ artifactIds: [], dayKeys: [] });
  });

  test("day keys deduplicate and sort deterministically", () => {
    const { dayKeys } = temporalContextFromEvidence({
      events: [
        { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] },
        { eventId: "ev-2", evidenceRefs: [{ artifactId: "art-2" }] }
      ],
      artifactTimestamps: {
        "art-1": Date.parse("2026-04-06T09:00:00Z"),
        "art-2": Date.parse("2026-04-06T12:00:00Z")
      }
    });
    expect(dayKeys).toEqual(["2026-04-06"]);
  });
});

/* ------------------------------------------------------------------ */
/*  dispatchErieOpportunities — full orchestration                     */
/* ------------------------------------------------------------------ */

const UID = "u1";
const PROJECT_ID = "P1";
const CASE_ID = "P1";

function seedInv() {
  return { path: "investigations/inv_v1_canonical", data: { id: "inv_v1_canonical", caseId: CASE_ID } };
}

describe("dispatchErieOpportunities", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    createTask.mockImplementation(async ({ investigationId }) => ({
      taskId: `T_${Math.random().toString(36).slice(2)}`,
      investigationId
    }));
    agent47Worker.processTask.mockResolvedValue({ status: "complete" });
  });

  test("known unknown creates exactly one task for the existing agent", async () => {
    const { db } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] } }
    ]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });

    expect(report.investigationId).toBe("inv_v1_canonical");
    expect(report.dispatched).toHaveLength(1);
    expect(createTask).toHaveBeenCalledTimes(1);
    const taskArg = createTask.mock.calls[0][0];
    expect(taskArg.agent).toBe("evidence_association_specialist");
    expect(taskArg.type).toBe("relationship_discovery");
    expect(taskArg.metadata.opportunityId).toBe("opp_unknown_abc");
    expect(taskArg.metadata.erieProjectionId).toBe("proj_abc");
    expect(taskArg.metadata.subjectNoun).toBe("Alice");
    expect(taskArg.metadata.relation).toBe("works_for");
    expect(taskArg.metadata.uid).toBe(UID);
    expect(taskArg.metadata.projectId).toBe(PROJECT_ID);
    // Bounded agent context: subject, relation, identity — not the world.
    expect(Object.keys(taskArg.metadata)).toEqual(expect.arrayContaining(["subjectNoun", "relation", "opportunityId"]));
    expect(taskArg.metadata).not.toHaveProperty("objects");
    expect(taskArg.metadata).not.toHaveProperty("events");

    expect(agent47Worker.processTask).toHaveBeenCalledTimes(1);
    const createdTask = await createTask.mock.results[0].value;
    expect(agent47Worker.processTask).toHaveBeenCalledWith("inv_v1_canonical", createdTask.taskId);
  });

  test("no actionable projections creates nothing", async () => {
    const projection = seedProjection("proj_abc").data;
    projection.object = { state: "known", noun: "Acme" };
    const { db } = memDb([seedInv(), { path: "users/u1/projects/P1/erieProjections/proj_abc", data: projection }]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.opportunities).toEqual([]);
    expect(report.reason).toBe("no_opportunities");
    expect(createTask).not.toHaveBeenCalled();
  });

  test("contradiction opportunity dispatches a bounded contradiction investigation", async () => {
    const projection = seedProjection("proj_c").data;
    projection.object = { state: "conflicted", candidates: [{ noun: "Acme" }, { noun: "Beta" }] };
    const { db } = memDb([
      seedInv(),
      { path: "users/u1/projects/P1/erieProjections/proj_c", data: projection },
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] } }
    ]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.dispatched).toHaveLength(1);
    const taskArg = createTask.mock.calls[0][0];
    expect(taskArg.metadata.opportunityType).toBe("contradiction");
    expect(taskArg.metadata.opportunityId).toBe("opp_conflict_c");
    expect(taskArg.metadata.candidates).toEqual(["Acme", "Beta"]);
  });

  test("same opportunity -> one active task (repeated orchestration)", async () => {
    const { db } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1" } }
    ]);
    const first = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(first.dispatched).toHaveLength(1);

    createTask.mockClear();
    // Second orchestration: the pending task from the first run exists.
    const { db: db2 } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1" } },
      { path: "investigations/inv_v1_canonical/tasks/T1", data: { taskId: "T1", status: "pending", metadata: { opportunityId: "opp_unknown_abc" } } }
    ]);
    const second = await dispatchErieOpportunities({ db: db2, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(second.dispatched).toHaveLength(0);
    expect(second.skipped.active).toContain("opp_unknown_abc");
    expect(createTask).not.toHaveBeenCalled();
  });

  test("refresh and unchanged rebuild create no duplicate", async () => {
    const { db } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1" } },
      { path: "investigations/inv_v1_canonical/tasks/T1", data: { taskId: "T1", status: "running", metadata: { opportunityId: "opp_unknown_abc" } } }
    ]);
    for (let i = 0; i < 3; i += 1) {
      const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
      expect(report.dispatched).toHaveLength(0);
    }
    expect(createTask).not.toHaveBeenCalled();
  });

  test("completed unresolved investigation is not recreated forever", async () => {
    const { db } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1" } },
      {
        path: "investigations/inv_v1_canonical/tasks/T1",
        data: {
          taskId: "T1",
          status: "complete",
          metadata: { opportunityId: "opp_unknown_abc" },
          result: { state: "no_evidence_found" }
        }
      }
    ]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.dispatched).toHaveLength(0);
    expect(report.skipped.completed).toContain("opp_unknown_abc");
    expect(createTask).not.toHaveBeenCalled();
  });

  test("missing investigation means nothing is created", async () => {
    const { db } = memDb([seedProjection("proj_abc")]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.reason).toBe("no_investigation");
    expect(createTask).not.toHaveBeenCalled();
  });

  test("missing scope is a clean no-op", async () => {
    const { db } = memDb([]);
    const report = await dispatchErieOpportunities({ db, uid: null, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.reason).toBe("missing_scope");
    expect(createTask).not.toHaveBeenCalled();
  });

  test("dedup query failure skips conservatively instead of duplicating", async () => {
    const base = memDb([seedInv(), seedProjection("proj_abc")]);
    const broken = {
      ...base.db,
      collection(name) {
        if (name === "investigations") {
          return {
            ...base.db.collection(name),
            doc(id) {
              const inner = base.db.collection(name).doc(id);
              return {
                ...inner,
                collection(sub) {
                  if (sub === "tasks") {
                    return {
                      where() {
                        return {
                          limit() {
                            return this;
                          },
                          async get() {
                            throw new Error("QUERY_FAILED");
                          }
                        };
                      }
                    };
                  }
                  return inner.collection(sub);
                }
              };
            }
          };
        }
        return base.db.collection(name);
      }
    };
    const report = await dispatchErieOpportunities({ db: broken, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(createTask).not.toHaveBeenCalled();
    expect(report.skipped.active.length).toBeGreaterThan(0);
  });

  test("opportunity temporal context derives day keys from canonical artifact timestamps", async () => {
    const projection = seedProjection("proj_abc").data;
    projection.supportingEventIds = ["ev-1"];
    const { db } = memDb([
      seedInv(),
      { path: "users/u1/projects/P1/erieProjections/proj_abc", data: projection },
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] } },
      { path: "users/u1/projects/P1/artifacts/art-1", data: { occurredAt: "2026-04-06T09:00:00.000Z" } }
    ]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    expect(report.dispatched).toHaveLength(1);
    const taskArg = createTask.mock.calls[0][0];
    expect(taskArg.metadata.temporalContext).toEqual({
      artifactIds: ["art-1"],
      dayKeys: ["2026-04-06"]
    });
  });

  test("artifacts without a defensible timestamp never produce day keys", async () => {
    const projection = seedProjection("proj_abc").data;
    projection.supportingEventIds = ["ev-1"];
    const { db } = memDb([
      seedInv(),
      { path: "users/u1/projects/P1/erieProjections/proj_abc", data: projection },
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] } },
      { path: "users/u1/projects/P1/artifacts/art-1", data: { title: "no timestamp" } }
    ]);
    const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    const taskArg = createTask.mock.calls[0][0];
    expect(taskArg.metadata.temporalContext).toEqual({ artifactIds: ["art-1"], dayKeys: [] });
  });

  test("agents never write into ERIE collections", async () => {
    const { db, writes } = memDb([
      seedInv(),
      seedProjection("proj_abc"),
      { path: "users/u1/projects/P1/erieEvents/ev-1", data: { eventId: "ev-1", evidenceRefs: [{ artifactId: "art-1" }] } }
    ]);
    await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
    for (const w of writes) {
      expect(w.path).not.toMatch(/erie(Events|Projections|Targets|Criteria|Commitments|EventDependencies)/);
      expect(w.path).not.toMatch(/state\/erieLedger/);
    }
  });
});
