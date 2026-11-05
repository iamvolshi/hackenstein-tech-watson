/* ------------------------------------------------------------------ */
/*  Mocks — must come before any require() due to Jest hoisting       */
/* ------------------------------------------------------------------ */

const firestoreState = { docs: {} };

function FsKey(name, id) { return `${name||"?"}__${id||"?"}`; }

function resetFirestoreState() { firestoreState.docs = {}; }

function setInvestigationDoc(id, data) {
  const key = FsKey("investigations", id);
  const getFn = jest.fn().mockResolvedValue({ exists: true, data: () => data });
  firestoreState.docs[key] = {
    exists: true, data: () => data, set: jest.fn(), update: jest.fn(), get: getFn
  };
}

function mockMakeFirestoreStub() {
  const stub = () => stub;
  stub.collection = jest.fn(() => stub);
  stub.doc = jest.fn((id) => {
    const key = FsKey(stub._name, id);
    if (!firestoreState.docs[key]) {
      firestoreState.docs[key] = {
        exists: false, data: () => null,
        set: jest.fn(), update: jest.fn(),
        get: jest.fn().mockResolvedValue({ exists: false, data: () => null })
      };
    }
    const d = firestoreState.docs[key];
    return {
      get: d.get, set: d.set, update: d.update, id,
      collection: jest.fn((sub) => {
        const child = mockMakeFirestoreStub();
        child._parentKey = key;
        child._name = sub;
        return child;
      })
    };
  });
  stub.get = jest.fn().mockResolvedValue({ docs: [], size: 0, empty: true });
  stub.where = jest.fn(() => stub);
  stub.orderBy = jest.fn(() => stub);
  stub.limit = jest.fn(() => stub);
  stub.add = jest.fn();
  stub._name = null;
  return stub;
}

jest.mock("firebase-admin/firestore", () => {
  class FakeTimestamp {
    static fromDate(d) { return d; }
    static now() { return new Date(); }
  }
  return {
    getFirestore: () => {
      const stub = mockMakeFirestoreStub();
      stub.collection = jest.fn((name) => {
        const child = mockMakeFirestoreStub();
        child._name = name;
        return child;
      });
      stub.runTransaction = jest.fn();
      stub.batch = jest.fn(() => ({ set: jest.fn(), update: jest.fn(), commit: jest.fn() }));
      return stub;
    },
    FieldValue: {
      serverTimestamp: () => "SERVER_TIMESTAMP",
      increment: (n) => ({ __increment: n }),
      arrayUnion: (...args) => ({ __arrayUnion: args })
    },
    Timestamp: FakeTimestamp
  };
});

jest.mock("firebase-functions", () => ({
  logger: { info: jest.fn(), warn: jest.fn(), error: jest.fn() }
}));

const mockDispatchPlan = jest.fn();
jest.mock("../theco", () => ({
  dispatchPlan: (...args) => mockDispatchPlan(...args)
}));

jest.mock("../telemetryMirror", () => ({
  ensureInvestigationDoc: jest.fn().mockResolvedValue(undefined)
}));

/* ------------------------------------------------------------------ */
/*  Module under test                                                  */
/* ------------------------------------------------------------------ */

const { dispatchInvestigationAgents } = require("../dispatchAgents");

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

function setupDefaultMocks() {
  resetFirestoreState();
  mockDispatchPlan.mockReset();
  mockDispatchPlan.mockResolvedValue({
    success: true,
    planId: "auto_dispatch",
    investigationId: "inv_src_001",
    status: "dispatched",
    assignmentsCreated: 3,
    tasksCreated: 2,
    assignmentsWaiting: 1,
    reasonCodes: ["ELIGIBLE_WORK_DISPATCHED", "DEPENDENCIES_INCOMPLETE"]
  });
}

/* ------------------------------------------------------------------ */
/*  Tests                                                              */
/* ------------------------------------------------------------------ */

describe("dispatchInvestigationAgents", () => {
  const ctx = {
    userId: "user_001",
    projectId: "proj_001",
    sourceId: "src_001",
    fileName: "export.zip",
    mimeType: "application/zip",
    scanData: {
      extractedContent: "Hello world\nThis is test content.\n",
      fileName: "export.zip",
      mimeType: "application/zip",
      fileSize: 1024,
      uploadedAt: "2026-01-01T00:00:00Z",
      lastModified: "2026-01-01T00:00:00Z"
    }
  };

  test("new upload dispatches THECO plan with 3 agents", async () => {
    setupDefaultMocks();
    const result = await dispatchInvestigationAgents(ctx);
    expect(result.skipped).toBe(false);
    expect(result.investigationId).toBe("inv_src_001");
    expect(mockDispatchPlan).toHaveBeenCalledTimes(1);
    const plan = mockDispatchPlan.mock.calls[0][0];
    expect(plan.assignments).toHaveLength(3);
    expect(plan.assignments.map((a) => a.agent)).toEqual(["smith", "evidence_association_specialist", "watson"]);
  });

  test("Mycroft assignment depends on Lestrade and Wiggins", async () => {
    setupDefaultMocks();
    await dispatchInvestigationAgents(ctx);
    const plan = mockDispatchPlan.mock.calls[0][0];
    const watsonAsgn = plan.assignments.find((a) => a.agent === "watson");
    expect(watsonAsgn.dependsOn).toEqual(["asgn_smith_src_001", "asgn_association_src_001"]);
  });

  test("evidence doc is stored with extracted content", async () => {
    setupDefaultMocks();
    await dispatchInvestigationAgents(ctx);
    const { getFirestore } = require("firebase-admin/firestore");
    const db = getFirestore();
    const evidenceSetCall = db
      .collection("investigations")
      .doc("inv_src_001")
      .collection("evidence")
      .doc("src_001")
      .set;
    expect(evidenceSetCall).toHaveBeenCalledTimes(1);
    const evidenceData = evidenceSetCall.mock.calls[0][0];
    expect(evidenceData.evidenceId).toBe("src_001");
    expect(evidenceData.extractedContent).toContain("Hello world");
    expect(evidenceData.contentPreview).toBe("Hello world\nThis is test content.\n");
    expect(evidenceData.wordCount).toBe(6);
  });

  test("idempotency: repeated calls do not re-dispatch", async () => {
    setupDefaultMocks();
    const first = await dispatchInvestigationAgents(ctx);
    expect(first.skipped).toBe(false);

    setInvestigationDoc("inv_src_001", {
      agentDispatch: { status: "completed", completedAt: "now" }
    });
    const second = await dispatchInvestigationAgents(ctx);
    expect(second.skipped).toBe(true);

    expect(mockDispatchPlan).toHaveBeenCalledTimes(1);
  });

  test("dispatches to correct planId", async () => {
    setupDefaultMocks();
    const result = await dispatchInvestigationAgents(ctx);
    const plan = mockDispatchPlan.mock.calls[0][0];
    expect(plan.planId).toBe("auto_dispatch");
    expect(plan.intent).toBe("investigate uploaded evidence");
    expect(plan.investigationId).toBe("inv_src_001");
  });

  test("returns dispatch result from THECO", async () => {
    setupDefaultMocks();
    const result = await dispatchInvestigationAgents(ctx);
    expect(result.dispatchResult.success).toBe(true);
    expect(result.dispatchResult.tasksCreated).toBe(2);
    expect(result.dispatchResult.assignmentsWaiting).toBe(1);
  });

  test("handles THECO dispatch failure gracefully", async () => {
    setupDefaultMocks();
    mockDispatchPlan.mockResolvedValue({
      success: false,
      error: "INVALID_AGENT: unsupported agent",
      reasonCodes: ["PLAN_MALFORMED"]
    });
    const result = await dispatchInvestigationAgents(ctx);
    expect(result.dispatchResult.success).toBe(false);
    expect(result.investigationId).toBe("inv_src_001");
  });

  test("logs structured events at each boundary", async () => {
    setupDefaultMocks();
    const { logger } = require("firebase-functions");
    logger.info.mockClear();
    await dispatchInvestigationAgents(ctx);
    const infoCalls = logger.info.mock.calls.map((c) => c[0]);
    expect(infoCalls).toContain("investigation_resolved");
    expect(infoCalls).toContain("THECO_PLAN_DISPATCHED");
  });
});
