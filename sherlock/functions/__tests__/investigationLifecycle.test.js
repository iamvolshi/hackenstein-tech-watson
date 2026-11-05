/* ------------------------------------------------------------------ */
/*  SHERLOCK End-to-End Investigation Lifecycle Validation             */
/* ------------------------------------------------------------------ */

const mockState = { docs: {}, createdTasks: [], workerResults: [] };
const mockKey = (...parts) => parts.join("__");
function resetMockState() {
  mockState.docs = {};
  mockState.createdTasks.length = 0;
  mockState.workerResults = {};
}

function mockMakeFsStub() {
  const stub = () => stub;
  const filters = [];
  stub.collection = jest.fn(() => stub);
  stub.doc = jest.fn((id) => {
    const parent = stub._name || "root";
    const key = mockKey(parent, id);
    if (!mockState.docs[key]) {
      mockState.docs[key] = {
        exists: false, data: () => null, _data: null,
        set: jest.fn().mockImplementation((val) => { mockState.docs[key]._data = val; mockState.docs[key].exists = true; }),
        update: jest.fn().mockImplementation((val) => { mockState.docs[key]._data = { ...(mockState.docs[key]._data || {}), ...val }; }),
        get: jest.fn().mockImplementation(() => {
          const d = mockState.docs[key];
          return Promise.resolve(d && d.exists ? { exists: true, data: () => ({ ...d._data }) } : { exists: false, data: () => null });
        })
      };
    }
    const d = mockState.docs[key];
    return {
      get: d.get, set: d.set, update: d.update, id,
      collection: jest.fn((sub) => {
        const child = mockMakeFsStub();
        child._name = sub;
        return child;
      })
    };
  });
  stub.where = jest.fn((field, op, val) => {
    filters.push({ field, op, val });
    const qStub = mockMakeFsStub();
    qStub._filters = filters;
    qStub._collectionName = stub._name;
    qStub.where = jest.fn((f, o, v) => { filters.push({ field: f, op: o, val: v }); return qStub; });
    qStub.orderBy = jest.fn(() => qStub);
    qStub.limit = jest.fn(() => qStub);
    qStub.get = jest.fn().mockImplementation(() => {
      const prefix = mockKey("investigations", stub._parentInvId || "", stub._name || qStub._collectionName || "");
      const matching = Object.entries(mockState.docs)
        .filter(([k]) => k.startsWith(prefix))
        .filter(([, v]) => v._data && v.exists)
        .filter(([, v]) => {
          for (const flt of filters) {
            if (flt.op === "==" && v._data[flt.field] !== flt.val) return false;
          }
          return true;
        })
        .map(([k, v]) => ({ id: k.split("__").pop(), data: () => ({ ...v._data }), exists: true }));
      return Promise.resolve({ docs: matching, size: matching.length, empty: matching.length === 0 });
    });
    return qStub;
  });
  stub.orderBy = jest.fn(() => stub);
  stub.limit = jest.fn(() => stub);
  stub.add = jest.fn();
  stub._name = null;
  stub._parentInvId = null;
  return stub;
}

jest.mock("firebase-admin/firestore", () => {
  class MockTimestamp {
    constructor(s, n) { this.seconds = s; this.nanoseconds = n; }
    static now() { return new MockTimestamp(Math.floor(Date.now() / 1000), 0); }
    static fromDate(d) { return new MockTimestamp(Math.floor(d.getTime() / 1000), 0); }
    toDate() { return new Date(this.seconds * 1000); }
  }
  // Path-based mock: every doc key includes the full Firestore path
  function pathStub(path) {
    const p = path || [];
    const stub = () => stub;
    stub._path = p;
    stub.doc = jest.fn((id) => pathStub(p.concat(id)));
    stub.collection = jest.fn((name) => pathStub(p.concat(name)));
    stub.get = jest.fn(() => {
      const key = mockKey.apply(null, p);
      const d = mockState.docs[key];
      const exactExists = d && d.exists;
      const matching = Object.entries(mockState.docs)
        .filter(([k, v]) => k.startsWith(key + "__") && v.exists)
        .map(([k, v]) => ({ id: k.split("__").pop(), data: () => ({ ...(v._data || {}) }), exists: true }));
      return Promise.resolve({
        exists: exactExists,
        data: () => exactExists ? { ...(d._data || {}) } : null,
        docs: matching,
        size: matching.length,
        empty: matching.length === 0,
        id: p[p.length - 1]
      });
    });
    stub.where = jest.fn(function() {
      var args = arguments;
      const q = pathStub(p);
      q._filters = Array.prototype.slice.call(args);
      q.orderBy = jest.fn(() => q);
      q.limit = jest.fn(() => q);
      q.get = jest.fn().mockImplementation(() => {
        const prefix = mockKey.apply(null, p);
        const filters = q._filters;
        const matching = Object.entries(mockState.docs)
          .filter(([k, v]) => k.startsWith(prefix) && v.exists)
          .filter(([, v]) => {
            if (filters && filters.length >= 3) {
              const field = filters[0], op = filters[1], val = filters[2];
              if (op === "==") return v._data && v._data[field] === val;
            }
            return true;
          })
          .map(([k, v]) => ({ id: k.split("__").pop(), data: () => ({ ...v._data }), exists: true }));
        return Promise.resolve({ docs: matching, size: matching.length, empty: matching.length === 0 });
      });
      return q;
    });
    stub.set = jest.fn((val) => {
      const key = mockKey.apply(null, p);
      mockState.docs[key] = { exists: true, _data: val, set: stub.set, update: stub.update, get: stub.get };
    });
    stub.update = jest.fn((val) => {
      const key = mockKey.apply(null, p);
      if (!mockState.docs[key]) mockState.docs[key] = { exists: true, _data: {}, set: stub.set, update: stub.update, get: stub.get };
      mockState.docs[key]._data = { ...(mockState.docs[key]._data || {}), ...val };
    });
    stub.orderBy = jest.fn(() => stub);
    stub.limit = jest.fn(() => stub);
    stub.add = jest.fn();
    stub.runTransaction = jest.fn(async (callback) => {
      const transaction = {
        get: jest.fn().mockImplementation((ref) => {
          const key = mockKey.apply(null, ref._path || ref?.id ? [ref.id] : []);
          if (ref._path && ref._path.length > 0) {
            const p = ref._path;
            const d = mockState.docs[mockKey.apply(null, p)];
            return Promise.resolve(d && d.exists
              ? { exists: true, data: () => ({ ...d._data }), id: p[p.length - 1] }
              : { exists: false, data: () => null, id: p[p.length - 1] });
          }
          return Promise.resolve({ exists: false, data: () => null });
        }),
        update: jest.fn().mockImplementation((ref, data) => {
          if (ref._path) {
            const key = mockKey.apply(null, ref._path);
            if (!mockState.docs[key]) {
              mockState.docs[key] = { exists: true, _data: {}, set: jest.fn(), update: jest.fn(), get: jest.fn() };
            }
            mockState.docs[key]._data = { ...(mockState.docs[key]._data || {}), ...data };
            mockState.docs[key].exists = true;
          }
        }),
        set: jest.fn().mockImplementation((ref, data) => {
          if (ref._path) {
            const key = mockKey.apply(null, ref._path);
            mockState.docs[key] = { exists: true, _data: data, set: jest.fn(), update: jest.fn(), get: jest.fn() };
          }
        }),
      };
      return callback(transaction);
    });
    stub.batch = jest.fn(() => ({ set: jest.fn(), update: jest.fn(), commit: jest.fn() }));
    return stub;
  }
  return {
    getFirestore: () => pathStub([]),
    FieldValue: {
      serverTimestamp: () => "SERVER_TIMESTAMP",
      increment: (n) => ({ __increment: n }),
      arrayUnion: (...args) => ({ __arrayUnion: args }),
      arrayRemove: (...args) => ({ __arrayRemove: args })
    },
    Timestamp: MockTimestamp
  };
});

jest.mock("firebase-functions", () => ({
  logger: { info: jest.fn(), warn: jest.fn(), error: jest.fn() }
}));

jest.mock("../telemetryMirror", () => ({
  ensureInvestigationDoc: jest.fn().mockResolvedValue(undefined),
  assertInvestigationOwner: jest.fn().mockResolvedValue({
    userId: "u",
    projectId: "p"
  }),
  mirrorTelemetry: jest.fn()
}));

jest.mock("../taskManager", () => ({
  createTask: jest.fn(({ investigationId, agent, type, evidenceIds, metadata }) => {
    const taskId = `task_${agent}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const task = { taskId, investigationId, agent, type, evidenceIds, metadata, status: "pending" };
    mockState.createdTasks.push(task);
    return Promise.resolve(task);
  })
}));

jest.mock("../modelRouter", () => ({
  route: jest.fn().mockResolvedValue({
    decisionId: "costboss_test",
    strategy: "single_model",
    provider: "openrouter",
    model: "test-model",
    reasonCodes: ["CAPABILITY_MATCH"],
    fallbackModels: [],
    status: "selected"
  })
}));

jest.mock("../modelExecutor", () => ({
  execute: jest.fn().mockResolvedValue({
    content: JSON.stringify({
      finding: { confidence: 0.9, summary: "Mock finding for test.", flags: [] },
      decision: { decision: "ACCEPT_EVIDENCE", confidence: 0.9, reasonCodes: ["TEST_MODE"] }
    }),
    usage: { promptTokens: 10, completionTokens: 10 }
  })
}));

jest.mock("../smithWorker", () => {
  const actual = jest.requireActual("../smithWorker");
  return {
    ...actual,
    processTask: jest.fn().mockImplementation(async (invId, taskId) => {
      const task = mockState.createdTasks.find((t) => t.taskId === taskId);
      if (!task) return { status: "failed", error: "task_not_found" };
      task.status = "complete";
      mockState.workerResults[taskId] = { agent: "smith", status: "complete", finding: { confidence: 0.9, summary: "Integrity check passed.", flags: [] } };
      return { status: "complete", finding: mockState.workerResults[taskId] };
    })
  };
});

jest.mock("../agent47Worker", () => {
  const actual = jest.requireActual("../agent47Worker");
  return {
    ...actual,
    processTask: jest.fn().mockImplementation(async (invId, taskId) => {
      const task = mockState.createdTasks.find((t) => t.taskId === taskId);
      if (!task) return { status: "failed", error: "task_not_found" };
      task.status = "complete";
      mockState.workerResults[taskId] = {
        agent: "47", status: "complete",
        finding: { confidence: 0.85, summary: "Structure identified.", structures: ["CONVERSATION_THREAD"], relationships: ["TEMPORAL_SEQUENCE"], anchors: ["TIMELINE_ANCHOR"] }
      };
      return { status: "complete", finding: mockState.workerResults[taskId] };
    })
  };
});

jest.mock("../watsonWorker", () => {
  const actual = jest.requireActual("../watsonWorker");
  return {
    ...actual,
    processTask: jest.fn().mockImplementation(async (invId, taskId) => {
      const task = mockState.createdTasks.find((t) => t.taskId === taskId);
      if (!task) return { status: "failed", error: "task_not_found" };
      task.status = "complete";
      mockState.workerResults[taskId] = {
        agent: "watson", status: "complete",
        finding: { confidence: 0.92, summary: "Reconstruction complete.", sequences: ["CHRONOLOGICAL_CHAIN"], milestones: ["PROJECT_START", "COMPLETION_SIGNAL"], mergedItems: ["Related evidence grouped"] }
      };
      return { status: "complete", finding: mockState.workerResults[taskId] };
    })
  };
});

jest.mock("../sherlockSynthesis", () => ({
  synthesize: jest.fn().mockResolvedValue({
    conclusion: "Investigation complete.",
    summary: "All agents completed successfully.",
    status: "complete",
    keyFindings: ["Finding 1", "Finding 2"],
    contradictions: [],
    evidenceQuality: "Strong",
    recommendations: ["Monitor ongoing"]
  })
}));

const theco = require("../theco");
const dispatchAgents = require("../dispatchAgents");
const { synthesize } = require("../sherlockSynthesis");
const { normalizeSpecialistId } = require("../specialistIdentity");
const { fullEvidenceSet, evidenceWithoutExtractedContent, evidenceExceeding100K, evidenceNoTimestamps, evidenceMalformedTimestamps, evidenceNoStructure, unrelatedEvidenceSet } = require("../evidenceFixtures");

/* ====================== HELPERS ====================== */

async function completeTask(invId, taskId, taskStatus) {
  const task = mockState.createdTasks.find((t) => t.taskId === taskId);
  if (!task) throw new Error(`Task ${taskId} not found`);
  task.status = taskStatus || "complete";
  return await theco.syncTaskResult(invId, task);
}

function getDocs(prefix) {
  return Object.entries(mockState.docs)
    .filter(([k]) => k.startsWith(prefix))
    .map(([, v]) => v._data);
}

function asgnById(invId, agent) {
  const expected = normalizeSpecialistId(agent);
  return getDocs(mockKey("investigations", invId, "assignments"))
    .find((a) => normalizeSpecialistId(a.agent) === expected);
}

function chkDoc(key) {
  const d = mockState.docs[key];
  return d ? d._data : null;
}

/* ====================== SECTION 1 ====================== */

describe("1. Full Successful Investigation", () => {
  const SRC = "lifecycle_src_001";
  const INV = "inv_" + SRC;

  beforeAll(async () => { resetMockState(); jest.clearAllMocks(); });

  test("1.1 dispatchAgent creates investigation and dispatches THECO plan", async () => {
    const r = await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: SRC,
      fileName: "lords-conversations.zip", mimeType: "application/zip",
      scanData: { extractedContent: fullEvidenceSet().map((e) => e.extractedContent).join("\n---\n") }
    });
    expect(r.skipped).toBe(false);
    expect(r.dispatchResult.success).toBe(true);
  });

  test("1.2 THECO created 3 assignments", () => {
    const a = getDocs(mockKey("investigations", INV, "assignments"));
    expect(a).toHaveLength(3);
    expect(a.map((x) => x.agent).sort()).toEqual(["evidence_association_specialist", "smith", "watson"]);
  });

  test("1.3 SMITH and 47 dispatched; WATSON waits", () => {
    expect(asgnById(INV, "smith").taskId).toBeTruthy();
    expect(asgnById(INV, "47").taskId).toBeTruthy();
    expect(asgnById(INV, "watson").taskId).toBeFalsy();
    expect(asgnById(INV, "watson").status).toBe("waiting");
  });

  test("1.4 SMITH completion alone does not dispatch WATSON", async () => {
    await completeTask(INV, asgnById(INV, "smith").taskId);
    expect(asgnById(INV, "watson").taskId).toBeFalsy();
  });

  test("1.5 completing 47 dispatches WATSON", async () => {
    const r = await completeTask(INV, asgnById(INV, "47").taskId);
    expect(r.newlyDispatched).toHaveLength(1);
    expect(r.newlyDispatched[0].agent).toBe("watson");
    expect(asgnById(INV, "watson").taskId).toBeTruthy();
  });

  test("1.6 WATSON completion marks plan ready", async () => {
    await completeTask(INV, asgnById(INV, "watson").taskId);
    const plan = chkDoc(mockKey("investigations", INV, "plans", "auto_dispatch"));
    expect(plan.status).toBe("ready");
  });

  test("1.7 synthesis triggered once", () => {
    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(synthesize).toHaveBeenCalledWith(INV, "auto_dispatch", { revision: 1 });
  });

  test("1.8 investigation status complete", () => {
    const inv = chkDoc(mockKey("investigations", INV));
    expect(inv.status).toBe("complete");
    expect(inv.agentDispatch.status).toBe("completed");
  });
});

/* ====================== SECTION 2 ====================== */

describe("2. Evidence Depth", () => {
  test("2.1 extractedContent truncated to 100K", async () => {
    resetMockState(); jest.clearAllMocks();
    await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: "depth_src_001",
      fileName: "large.txt", mimeType: "text/plain",
      scanData: { extractedContent: "X".repeat(150000) }
    });
    const ev = chkDoc(mockKey("investigations", "inv_depth_src_001", "evidence", "depth_src_001"));
    expect(ev.extractedContent.length).toBe(100000);
    expect(ev.contentPreview.length).toBe(1000);
  });

  test("2.2 uses extractedContent || contentPreview", () => {
    const { analyzeEvidenceStructures } = require("../agent47Worker");
    const w = analyzeEvidenceStructures([{ evidenceId: "e1", fileName: "f.txt", extractedContent: "**Alice:** Hi", contentPreview: "wrong" }]);
    expect(w.assessments[0].conversation.speakers).toContain("Alice");
    const n = analyzeEvidenceStructures([{ evidenceId: "e2", fileName: "f.txt", extractedContent: null, contentPreview: "**Bob:** Hey" }]);
    expect(n.assessments[0].conversation.speakers).toContain("Bob");
    const z = analyzeEvidenceStructures([{ evidenceId: "e3", fileName: "f.txt" }]);
    expect(z.assessments[0].charCount).toBe(0);
  });

  test("2.3 deterministic structure analysis produces assessments with evidenceId provenance", () => {
    const { analyzeEvidenceStructures } = require("../agent47Worker");
    const r = analyzeEvidenceStructures([{ evidenceId: "e1", extractedContent: "**Alice:** Hi" }]);
    expect(r.assessments).toHaveLength(1);
    expect(r.assessments[0].evidenceId).toBe("e1");
    expect(r.assessmentCount).toBeUndefined();
    expect(r.evidenceCount).toBe(1);
  });
});

/* ====================== SECTION 3 ====================== */

describe("3. 47 Deterministic Analysis in Prompt", () => {
  let mod;
  beforeAll(() => { mod = require("../agent47Worker"); });

  test("3.1 formatStructureAnalysis present in prompt", () => {
    const docs = fullEvidenceSet().map((e) => ({ ...e, extractedContent: e.extractedContent || null }));
    const structs = mod.analyzeEvidenceStructures(docs);
    const formatted = mod.formatStructureAnalysis(structs.assessments);
    expect(formatted).toContain("Darren");
    expect(formatted).toContain("Alice");
    expect(formatted).toContain("DETERMINISTIC STRUCTURE ANALYSIS");
  });

  test("3.2 extracts speakers from realistic evidence", () => {
    const r = mod.analyzeConversationStructure(fullEvidenceSet()[0].extractedContent);
    expect(r.speakers).toContain("Alice");
    expect(r.speakers).toContain("Darren");
    expect(r.speakers).toContain("Carol");
  });

  test("3.3 extracts dates and sections", () => {
    const r = mod.extractTimelineAnchors(fullEvidenceSet()[4].extractedContent);
    expect(r.sections).toContain("Overview");
    expect(r.sections).toContain("Key Decisions");
  });

  test("3.4 extracts file refs and URLs", () => {
    const r = mod.findCrossReferences(fullEvidenceSet()[4].extractedContent);
    expect(r.urls).toContain("https://bugs.example.com/lords-234");
    expect(r.fileRefs.some((f) => f.includes("gateway_spec_v2.pdf"))).toBe(true);
  });
});

/* ====================== SECTION 4 ====================== */

describe("4. WATSON Deterministic Reconstruction in Prompt", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("4.1 assessReconstruction produces full analysis with milestones and contradictions", () => {
    const docs = fullEvidenceSet().map((e) => ({ ...e, extractedContent: e.extractedContent || null }));
    const stFindings = [{ hasContradictions: false, contradictions: [], groups: [] }];
    const intFindings = [{ decision: "ACCEPT_EVIDENCE", findings: [] }];
    const analysis = mod.assessReconstruction(docs, stFindings, intFindings);
    expect(mod.formatReconstructionAnalysis(analysis)).toContain("DETERMINISTIC RECONSTRUCTION ANALYSIS");
    expect(analysis.milestoneCount).toBeGreaterThanOrEqual(1);
    expect(analysis.contradictionCount).toBe(0);
    expect(analysis.totalEvidence).toBe(5);
  });

  test("4.2 chronological order matches date order", () => {
    const chains = mod.buildChronologicalChains(fullEvidenceSet());
    expect(chains[0].evidenceId).toBe("conv_lords_001");
    expect(chains[chains.length - 1].evidenceId).toBe("report_lords_summary_005");
  });

  test("4.3 detects temporal gaps across dates", () => {
    expect(mod.detectGaps(mod.buildChronologicalChains(fullEvidenceSet())).length).toBeGreaterThanOrEqual(2);
  });

  test("4.4 groups related text/plain evidence", () => {
    const groups = mod.mergeRelatedEvidence(fullEvidenceSet());
    expect(groups.find((g) => g.includes("conv_lords_001"))).toBeDefined();
  });

  test("4.5 WATSON receives SMITH and 47 finding agents", () => {
    const analysis = mod.analyzeForReconstruction(
      [{ evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" }],
      [{ agent: "smith" }, { agent: "47" }]
    );
    expect(analysis.findingAgents).toContain("smith");
    expect(analysis.findingAgents).toContain("47");
  });
});

/* ====================== SECTION 5 ====================== */

describe("5. Dependency Failure Behavior", () => {
  async function setup() {
    resetMockState(); jest.clearAllMocks();
    const SRC = "fail_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
    const INV = "inv_" + SRC;
    await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: SRC, fileName: "t.txt", mimeType: "text/plain",
      scanData: { extractedContent: "Test content." }
    });
    return INV;
  }

  test("5.1 SMITH failure — pipeline continues", async () => {
    const INV = await setup();
    await completeTask(INV, asgnById(INV, "smith").taskId, "failed");
    expect(asgnById(INV, "smith").status).toBe("failed");
    await completeTask(INV, asgnById(INV, "47").taskId);
    expect(asgnById(INV, "watson").taskId).toBeTruthy();
  });

  test("5.2 47 failure — pipeline continues", async () => {
    const INV = await setup();
    await completeTask(INV, asgnById(INV, "smith").taskId);
    await completeTask(INV, asgnById(INV, "47").taskId, "failed");
    expect(asgnById(INV, "47").status).toBe("failed");
    expect(asgnById(INV, "watson").taskId).toBeTruthy();
  });

  test("5.3 WATSON failure", async () => {
    const INV = await setup();
    await completeTask(INV, asgnById(INV, "smith").taskId);
    await completeTask(INV, asgnById(INV, "47").taskId);
    await completeTask(INV, asgnById(INV, "watson").taskId, "failed");
    expect(asgnById(INV, "watson").status).toBe("failed");
  });

  test("5.4 duplicate completion safe", async () => {
    const INV = await setup();
    const r1 = await completeTask(INV, asgnById(INV, "smith").taskId);
    expect(r1.newStatus).toBe("complete");
    const r2 = await completeTask(INV, asgnById(INV, "smith").taskId);
    expect(r2).not.toBeNull();
  });

  test("5.5 synthesis error caught", async () => {
    synthesize.mockRejectedValueOnce(new Error("Synthesis error"));
    const INV = await setup();
    await completeTask(INV, asgnById(INV, "smith").taskId);
    await completeTask(INV, asgnById(INV, "47").taskId);
    const watson = asgnById(INV, "watson");
    if (watson && watson.taskId) await completeTask(INV, watson.taskId);
    const { logger } = require("firebase-functions");
    expect(logger.warn).toHaveBeenCalledWith(expect.stringContaining("SHERLOCK_SYNTHESIS_FAILED"), expect.any(Object));
  });

  test("5.6 worker dispatch error caught", async () => {
    resetMockState(); jest.clearAllMocks();
    const sw = require("../smithWorker");
    sw.processTask.mockRejectedValueOnce(new Error("fail"));
    const result = await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: "derr", fileName: "t.txt", mimeType: "text/plain",
      scanData: { extractedContent: "Test." }
    });
    expect(result.dispatchResult.success).toBe(true);
    const { logger } = require("firebase-functions");
    expect(logger.error).toHaveBeenCalledWith(expect.stringContaining("DISPATCH_IMMEDIATE_FAILED"), expect.any(Object));
  });
});

/* ====================== SECTION 6 ====================== */

describe("6. Idempotency", () => {
  test("6.1 isEligible prevents double dispatch", () => {
    const { isEligible } = require("../theco/dispatchEngine");
    expect(isEligible({ status: "pending", taskId: null, dependsOn: [] }, [])).toBe(true);
    expect(isEligible({ status: "dispatched", taskId: "t1", dependsOn: [] }, [])).toBe(false);
    expect(isEligible({ status: "complete", taskId: "t2", dependsOn: [] }, [])).toBe(false);
  });

  test("6.2 double complete does not double-dispatch downstream", async () => {
    resetMockState(); jest.clearAllMocks();
    const SRC = "idem_" + Date.now();
    const INV = "inv_" + SRC;
    await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: SRC, fileName: "t.txt", mimeType: "text/plain",
      scanData: { extractedContent: "Test." }
    });
    await completeTask(INV, asgnById(INV, "smith").taskId);
    await completeTask(INV, asgnById(INV, "47").taskId);
    const r = await completeTask(INV, asgnById(INV, "smith").taskId);
    if (r && r.newlyDispatched) expect(r.newlyDispatched.length).toBe(0);
  });
});

/* ====================== SECTION 7 ====================== */

describe("7. Partial and Empty Evidence", () => {
  test("7.1 empty evidence — bounded results", () => {
    const m47 = require("../agent47Worker");
    expect(m47.analyzeEvidenceStructures([]).assessments).toEqual([]);
    expect(m47.formatStructureAnalysis(null)).toBe("");
    expect(m47.formatStructureAnalysis([])).toBe("");

    const mW = require("../watsonWorker");
    const r = mW.analyzeForReconstruction([], []);
    expect(r.totalEvidence).toBe(0);
    expect(mW.formatReconstructionAnalysis(r)).toContain("Total evidence items: 0");
  });

  test("7.2 single evidence works", () => {
    const { analyzeEvidenceStructures } = require("../agent47Worker");
    const r = analyzeEvidenceStructures([{ evidenceId: "e1", fileName: "f.txt", extractedContent: "**Alice:** Hi" }]);
    expect(r.assessments).toHaveLength(1);
    expect(r.assessments[0].conversation.speakers).toContain("Alice");
  });

  test("7.3 no timestamps → empty chain", () => {
    const { buildChronologicalChains } = require("../watsonWorker");
    expect(buildChronologicalChains([evidenceNoTimestamps()])).toEqual([]);
  });

  test("7.4 malformed timestamps excluded", () => {
    const { buildChronologicalChains } = require("../watsonWorker");
    expect(buildChronologicalChains([evidenceMalformedTimestamps()])).toEqual([]);
  });

  test("7.5 no structure → valid result", () => {
    const { analyzeEvidenceStructures } = require("../agent47Worker");
    const r = analyzeEvidenceStructures([evidenceNoStructure()]);
    expect(r.assessments[0].conversation.speakerCount).toBe(0);
  });

  test("7.6 same-day → no gaps", () => {
    const { buildChronologicalChains, detectGaps } = require("../watsonWorker");
    const docs = [{ evidenceId: "a", uploadedAt: "2026-03-10T08:00:00Z" }, { evidenceId: "b", uploadedAt: "2026-03-10T10:00:00Z" }];
    expect(detectGaps(buildChronologicalChains(docs))).toEqual([]);
  });

  test("7.7 unrelated MIME → no groups", () => {
    const { mergeRelatedEvidence } = require("../watsonWorker");
    expect(mergeRelatedEvidence(unrelatedEvidenceSet())).toEqual([]);
  });
});

/* ====================== SECTION 8 ====================== */

describe("8. Synthesis Input Integrity", () => {
  test("8.1 completed findings reach synthesis", async () => {
    resetMockState(); jest.clearAllMocks();
    const SRC = "synthi_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
    const INV = "inv_" + SRC;
    await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: SRC, fileName: "ev.zip", mimeType: "application/zip",
      scanData: { extractedContent: fullEvidenceSet().map((e) => e.extractedContent).join("\n---\n") }
    });
    await completeTask(INV, asgnById(INV, "smith").taskId);
    await completeTask(INV, asgnById(INV, "47").taskId);
    if (asgnById(INV, "watson") && asgnById(INV, "watson").taskId) {
      await completeTask(INV, asgnById(INV, "watson").taskId);
    }
    expect(synthesize).toHaveBeenCalled();
  });
});

/* ====================== SECTION 9 ====================== */

describe("9. Realistic End-to-End Query", () => {
  let m47, mW, evDocs;
  beforeAll(() => {
    m47 = require("../agent47Worker");
    mW = require("../watsonWorker");
    evDocs = fullEvidenceSet().map((e) => ({ ...e, extractedContent: e.extractedContent || null }));
  });

  test("9.1 all 5 evidence docs present", () => {
    expect(evDocs).toHaveLength(5);
  });

  test("9.2 speaker extraction identifies Darren and team", () => {
    const all = new Set();
    for (const d of evDocs) {
      for (const s of m47.analyzeConversationStructure(d.extractedContent || "").speakers) all.add(s);
    }
    for (const name of ["Darren", "Alice", "Bob", "Carol", "Frank", "Grace", "Dave"]) {
      expect(all).toContain(name);
    }
  });

  test("9.3 timeline Mar 10 → Apr 10", () => {
    const chains = mW.buildChronologicalChains(evDocs);
    expect(chains[0].label).toContain("2026-03-10");
    expect(chains[chains.length - 1].label).toContain("2026-04-10");
  });

  test("9.4 cross-refs include Lords URLs and file refs", () => {
    const refs = { fileRefs: [], urls: [] };
    for (const d of evDocs) {
      const r = m47.findCrossReferences(d.extractedContent || "");
      refs.fileRefs.push(...r.fileRefs);
      refs.urls.push(...r.urls);
    }
    expect(refs.urls).toContain("https://bugs.example.com/lords-234");
    expect(refs.urls).toContain("https://legacy.example.com/lords");
    expect(refs.fileRefs.some((f) => f.includes("gateway_spec_v2.pdf"))).toBe(true);
  });

  test("9.5 reconstruction: 5 evidence, 2+ gaps", () => {
    const analysis = mW.analyzeForReconstruction(evDocs, []);
    expect(analysis.totalEvidence).toBe(5);
    expect(analysis.temporalGaps.length).toBeGreaterThanOrEqual(2);
  });

  test("9.6 dependency sequencing SMITH+47 → WATSON", async () => {
    resetMockState(); jest.clearAllMocks();
    const SRC = "e2es_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
    const INV = "inv_" + SRC;
    await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: SRC, fileName: "ld.zip", mimeType: "application/zip",
      scanData: { extractedContent: evDocs.map((e) => e.extractedContent).join("\n---\n") }
    });
    expect(asgnById(INV, "smith").taskId).toBeTruthy();
    expect(asgnById(INV, "47").taskId).toBeTruthy();
    expect(asgnById(INV, "watson").taskId).toBeFalsy();
    await completeTask(INV, asgnById(INV, "smith").taskId);
    expect(asgnById(INV, "watson").taskId).toBeFalsy();
    await completeTask(INV, asgnById(INV, "47").taskId);
    expect(asgnById(INV, "watson").taskId).toBeTruthy();
    await completeTask(INV, asgnById(INV, "watson").taskId);
    expect(chkDoc(mockKey("investigations", INV, "plans", "auto_dispatch")).status).toBe("ready");
  });
});

/* ====================== SECTION 10 ====================== */

describe("10. Edge Cases", () => {
  test("10.1 empty scanData", async () => {
    resetMockState(); jest.clearAllMocks();
    const r = await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: "esd", fileName: "e.txt", mimeType: "text/plain", scanData: {}
    });
    expect(r.skipped).toBe(false);
  });

  test("10.2 missing scanData", async () => {
    resetMockState(); jest.clearAllMocks();
    const r = await dispatchAgents.dispatchInvestigationAgents({
      userId: "u", projectId: "p", sourceId: "msd", fileName: "m.txt", mimeType: "text/plain"
    });
    expect(r.skipped).toBe(false);
  });
});

/* ====================== SECTION 11 ====================== */

describe("11. Synchronous Investigation (runSynchronousInvestigation)", () => {
  test("11.1 dispatches plan, runs workers, returns synthesis", async () => {
    resetMockState(); jest.clearAllMocks();
    const SRC = "sync_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
    const INV = "inv_" + SRC;

    const evidenceDocs = [
      {
        evidenceId: "ev_0_test",
        fileName: "test.txt",
        mimeType: "text/plain",
        charCount: 100,
        wordCount: 15,
        lineCount: 3,
        contentPreview: "Alice: Hello Bob\nBob: Hi Alice\nAlice: Did you finish the project?",
        extractedContent: "Alice: Hello Bob\nBob: Hi Alice\nAlice: Did you finish the project?"
      }
    ];

    const plan = {
      planId: `plan_sync_${SRC}`,
      investigationId: INV,
      intent: "test synchronous investigation",
      priority: "normal",
      assignments: [
        {
          assignmentId: `asgn_smith_${SRC}`,
          agent: "smith",
          type: "integrity_scan",
          evidenceIds: ["ev_0_test"],
          dependsOn: [],
          required: true
        },
        {
          assignmentId: `asgn_47_${SRC}`,
          agent: "47",
          type: "conversation_structure_search",
          evidenceIds: ["ev_0_test"],
          dependsOn: [],
          required: true
        },
        {
          assignmentId: `asgn_watson_${SRC}`,
          agent: "watson",
          type: "conversation_reconstruction",
          evidenceIds: ["ev_0_test"],
          dependsOn: [`asgn_smith_${SRC}`, `asgn_47_${SRC}`],
          required: true
        }
      ]
    };

    const result = await theco.runSynchronousInvestigation(INV, plan, evidenceDocs);
    expect(result.success).toBe(true);
    expect(result.planId).toBe(plan.planId);
    expect(result.synthesis).toBeTruthy();
    expect(result.synthesis.status).toBe("complete");

    // Verify evidence was stored
    const ev = chkDoc(mockKey("investigations", INV, "evidence", "ev_0_test"));
    expect(ev).toBeTruthy();
    expect(ev.contentPreview).toContain("Alice");

    // Verify plan reached ready status
    const planDoc = chkDoc(mockKey("investigations", INV, "plans", plan.planId));
    expect(planDoc.status).toBe("ready");

    const smithWorker = require("../smithWorker");
    const agent47Worker = require("../agent47Worker");
    const watsonWorker = require("../watsonWorker");
    expect(smithWorker.processTask).toHaveBeenCalledTimes(1);
    expect(agent47Worker.processTask).toHaveBeenCalledTimes(1);
    expect(watsonWorker.processTask).toHaveBeenCalledTimes(1);

    const assignments = plan.assignments
      .map((assignment) => chkDoc(mockKey("investigations", INV, "assignments", assignment.assignmentId)))
      .filter(Boolean);
    expect(assignments).toHaveLength(3);
    expect(assignments.every((assignment) => assignment.status === "complete")).toBe(true);
    expect(mockState.createdTasks).toHaveLength(3);
    expect(mockState.createdTasks.every((task) => task.status === "complete")).toBe(true);
  });

  test("11.2 handles worker failure gracefully", async () => {
    resetMockState(); jest.clearAllMocks();
    const SRC = "sync_fail_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
    const INV = "inv_" + SRC;

    // Make smithWorker throw
    const sw = require("../smithWorker");
    sw.processTask.mockRejectedValueOnce(new Error("simulated failure"));

    const result = await theco.runSynchronousInvestigation(INV, {
      planId: `plan_sync_fail_${SRC}`,
      investigationId: INV,
      intent: "test failure handling",
      priority: "normal",
      assignments: [
        {
          assignmentId: `asgn_smith_${SRC}`,
          agent: "smith",
          type: "integrity_scan",
          evidenceIds: ["ev_0"],
          dependsOn: [],
          required: true
        }
      ]
    }, [{ evidenceId: "ev_0", fileName: "t.txt", mimeType: "text/plain", charCount: 10, wordCount: 2, lineCount: 1, contentPreview: "test", extractedContent: "test" }]);

    // Pipeline should complete even with failures
    expect(result.success).toBe(true);
    expect(result.planId).toBeTruthy();
  });
});
