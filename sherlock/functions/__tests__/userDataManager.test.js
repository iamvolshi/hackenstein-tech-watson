/* ------------------------------------------------------------------ */
/*  Mocks                                                              */
/* ------------------------------------------------------------------ */

const mockDeleteFn = jest.fn().mockResolvedValue();
const mockGet = jest.fn();
const mockListDocs = jest.fn();
const mockListColls = jest.fn();
const mockGetFiles = jest.fn();
const mockSet = jest.fn().mockResolvedValue();

function querySnapshot(docs = []) {
  return {
    docs,
    forEach: (cb) => docs.forEach((d) => cb(d)),
    size: docs.length,
    empty: docs.length === 0,
    data: () => ({})
  };
}

function docSnapshot(existsVal = false) {
  return { exists: existsVal, data: () => ({}) };
}

function docWithRef(id, data = {}) {
  return { id, ref: { delete: mockDeleteFn, listCollections: mockListColls }, data: () => data };
}

function relationship(ctx) {
  return {
    uid: ctx.uid,
    caseId: ctx.pid,
    projectId: ctx.pid,
    schemaVersion: 1,
    relationshipMode: "canonical-v1",
    legacy: false
  };
}

jest.mock("firebase-admin/firestore", () => {
  const col = () => ({
    where: () => col(),
    get: mockGet,
    orderBy: () => col(),
    limit: () => col(),
    startAfter: () => col(),
    listDocuments: mockListDocs,
    add: jest.fn(),
    doc: () => doc()
  });
  const doc = () => ({
    delete: mockDeleteFn,
    get: mockGet,
    set: mockSet,
    collection: () => col(),
    listCollections: mockListColls
  });
  return {
    getFirestore: () => ({
      collection: jest.fn().mockReturnValue(col()),
      doc: () => doc(),
      runTransaction: jest.fn(),
      batch: () => ({ delete: jest.fn(), commit: jest.fn() })
    }),
    FieldValue: { serverTimestamp: () => "ST", increment: (n) => ({ __inc: n }), arrayUnion: (...a) => ({ __au: a }) },
    Timestamp: class { static fromDate(d) { return d; } static now() { return new Date(); } }
  };
});

jest.mock("firebase-admin/storage", () => ({
  getStorage: () => ({ bucket: () => ({ delete: jest.fn(), getFiles: mockGetFiles }) })
}));

jest.mock("firebase-functions", () => ({ logger: { info: jest.fn(), warn: jest.fn(), error: jest.fn() } }));

const { deleteUserData, PROJECT_RESET_COLLECTIONS, RESET_STAGES } = require("../userDataManager");
const fs = require("fs");
const path = require("path");

/* ------------------------------------------------------------------ */
/*  Tests                                                              */
/* ------------------------------------------------------------------ */

describe("userDataManager", () => {
  const ctx = { uid: "u1", pid: "p1" };

  beforeEach(() => {
    jest.clearAllMocks();
    mockGet.mockReset();
    mockListDocs.mockResolvedValue([]);
    mockListColls.mockResolvedValue([]);
    mockGetFiles.mockResolvedValue([[]]);
  });

  test("returns error when neither sourceId nor deleteAll", async () => {
    const r = await deleteUserData({ uid: "u1", projectId: "p1" });
    expect(r.error).toBeTruthy();
  });

  test("Workspace Reset preserves ticket history, completed export job, and export storage", () => {
    const source = fs.readFileSync(path.resolve(__dirname, "../userDataManager.js"), "utf8");
    expect(PROJECT_RESET_COLLECTIONS).not.toContain("exportTicketLedgers");
    expect(source).toContain('if (job.id === "artifactArchiveExport") continue;');
    expect(source).toContain('if (file.name.includes("/exports/")) continue;');
  });

  test("deletes single source — derived records and recovery job, no investigation", async () => {
    mockGet.mockResolvedValue(querySnapshot([]));
    const r = await deleteUserData({ uid: ctx.uid, projectId: ctx.pid, sourceId: "s1" });
    expect(r.deletedDocs).toBe(4);
    expect(r.errors.length).toBe(0);
  });

  test("deletes single source and investigation", async () => {
    mockGet
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValue(docSnapshot(true));
    const r = await deleteUserData({ uid: ctx.uid, projectId: ctx.pid, sourceId: "s1" });
    expect(r.deletedDocs).toBe(5);
    expect(r.errors.length).toBe(0);
  });

  test("deletes source-scoped recovery projections", async () => {
    mockGet
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([docWithRef("recovery-1")]))
      .mockResolvedValue(querySnapshot([]));
    const r = await deleteUserData({ uid: ctx.uid, projectId: ctx.pid, sourceId: "s1" });
    expect(r.deletedDocs).toBe(5);
    expect(mockDeleteFn).toHaveBeenCalled();
  });

  test("deletes storage files for source", async () => {
    mockGet.mockResolvedValue(querySnapshot([]));
    mockGetFiles
      .mockResolvedValueOnce([[{ name: "x.zip", delete: jest.fn().mockResolvedValue() }]])
      .mockResolvedValueOnce([[]]);
    const r = await deleteUserData({ uid: ctx.uid, projectId: ctx.pid, sourceId: "s1" });
    expect(r.deletedStorageFiles).toBe(1);
  });

  test("handles storage failure gracefully", async () => {
    mockGet.mockResolvedValue(querySnapshot([]));
    mockGetFiles.mockRejectedValue(new Error("oops"));
    const r = await deleteUserData({ uid: ctx.uid, projectId: ctx.pid, sourceId: "s1" });
    expect(r.deletedDocs).toBe(4);
  });

  function mockPage(docs) {
    return { docs, empty: docs.length === 0, size: docs.length };
  }

  test("deletes all data", async () => {
    const d = docWithRef("s1", { caseId: ctx.pid });
    const ref = { delete: mockDeleteFn, listCollections: mockListColls };
    mockListDocs.mockResolvedValue([{ id: "rj1", delete: mockDeleteFn, listCollections: mockListColls }]);
    mockListColls.mockResolvedValue([]);
    const emptyPage = mockPage([]);
    const nonEmpty = mockPage([d]);
    const callSequence = [
      nonEmpty,  // 0  validate sources.get()
      nonEmpty,  // 1  validate jobs.get()
      nonEmpty,  // 2  validate investigations.get()
    ];
    // 13 evidence collections × 2 calls each (first=nonEmpty, second=empty)
    const COLLECTION_COUNT = 13;
    for (let i = 0; i < COLLECTION_COUNT; i++) {
      callSequence.push(nonEmpty, emptyPage);
    }
    mockGet.mockImplementation(() => Promise.resolve(callSequence.shift() || emptyPage));
    const fileDelete = jest.fn().mockResolvedValue();
    mockGetFiles.mockResolvedValue([[{ name: "f1", delete: fileDelete }]]);

    const r = await deleteUserData({
      uid: ctx.uid,
      caseId: ctx.pid,
      projectId: ctx.pid,
      deleteAll: true,
      relationship: relationship(ctx)
    });
    expect(r.deletedDocs).toBeGreaterThan(2);
    expect(mockGetFiles).toHaveBeenCalled();
    expect(fileDelete).toHaveBeenCalled();
    expect(r.deletedStorageFiles).toBe(1);
    expect(r.errors.length).toBe(0);
  });

  test("full reset emits real staged progress with increasing counters", async () => {
    const d = docWithRef("s1", { caseId: ctx.pid });
    mockListDocs.mockResolvedValue([{ id: "rj1", delete: mockDeleteFn, listCollections: mockListColls }]);
    mockListColls.mockResolvedValue([]);
    const emptyPage = mockPage([]);
    const nonEmpty = mockPage([d]);
    const seq = [nonEmpty, nonEmpty, nonEmpty];
    const COLLECTION_COUNT = 13;
    for (let i = 0; i < COLLECTION_COUNT; i++) seq.push(nonEmpty, emptyPage);
    mockGet.mockImplementation(() => Promise.resolve(seq.shift() || emptyPage));
    const fileDelete = jest.fn().mockResolvedValue();
    mockGetFiles.mockResolvedValue([[{ name: "f1", delete: fileDelete }]]);
    const onProgress = jest.fn().mockResolvedValue();

    const r = await deleteUserData({
      uid: ctx.uid,
      caseId: ctx.pid,
      projectId: ctx.pid,
      deleteAll: true,
      onProgress,
      relationship: relationship(ctx)
    });

    expect(r.deletedDocs).toBeGreaterThan(0);
    expect(r.deletedStorageFiles).toBe(1);
    const emittedStages = onProgress.mock.calls.map(([payload]) => payload.stage);
    expect(emittedStages).toEqual(expect.arrayContaining(RESET_STAGES.map((stage) => stage.id)));
    expect(emittedStages.indexOf("removing_evidence")).toBeLessThan(emittedStages.indexOf("removing_investigations"));
    expect(emittedStages.indexOf("removing_investigations")).toBeLessThan(emittedStages.indexOf("removing_specialist_telemetry"));
    expect(emittedStages.indexOf("removing_specialist_telemetry")).toBeLessThan(emittedStages.indexOf("removing_chronos_summaries"));
    expect(emittedStages.indexOf("removing_chronos_summaries")).toBeLessThan(emittedStages.indexOf("resetting_mission_control"));
    expect(onProgress.mock.calls.some(([payload]) => payload.deletedDocs > 0)).toBe(true);
    expect(onProgress.mock.calls.some(([payload]) => payload.deletedStorageFiles === 1)).toBe(true);
    expect(onProgress.mock.calls.some(([payload]) => (
      payload.stage === "removing_investigations"
      && payload.completedStageIds.includes("removing_investigations")
    ))).toBe(true);
  });

  test("full reset performs zero deletion when sibling-case data is detected", async () => {
    mockGet
      .mockResolvedValueOnce(querySnapshot([{
        id: "sibling-source",
        data: () => ({ caseId: "case-2" })
      }]))
      .mockResolvedValueOnce(querySnapshot([]))
      .mockResolvedValueOnce(querySnapshot([]));

    const r = await deleteUserData({
      uid: ctx.uid,
      caseId: ctx.pid,
      projectId: ctx.pid,
      deleteAll: true,
      relationship: relationship(ctx)
    });

    expect(r.errors).toEqual(["CROSS_CASE_DATA_DETECTED"]);
    expect(r.deletedDocs).toBe(0);
    expect(mockDeleteFn).not.toHaveBeenCalled();
    expect(mockGetFiles).not.toHaveBeenCalled();
  });

  test("full reset requires the exact prevalidated identity context", async () => {
    const r = await deleteUserData({
      uid: ctx.uid,
      caseId: ctx.pid,
      projectId: ctx.pid,
      deleteAll: true,
      relationship: { ...relationship(ctx), projectId: "case-2" }
    });

    expect(r.errors).toEqual(["PREVALIDATED_RELATIONSHIP_REQUIRED"]);
    expect(r.deletedDocs).toBe(0);
    expect(mockDeleteFn).not.toHaveBeenCalled();
  });

  test("full reset covers artifact and derived summary collections", () => {
    expect(PROJECT_RESET_COLLECTIONS).toEqual(expect.arrayContaining([
      "artifacts",
      "recoveryArtifacts",
      "recoveryArtifactEdits",
      "temporalSummaries",
      "chronosJobs",
      "state",
      "transcripts",
      "reconstructedProjects",
      "narrativeEvents",
      "projectArcs",
      "agentLogs"
    ]));
  });

  test("full reset deletes nested job events via deleteDocumentTree", async () => {
    const d = docWithRef("s1", { caseId: ctx.pid });
    mockListColls.mockResolvedValue([]);
    const emptyPage = mockPage([]);
    const jobRef = { delete: mockDeleteFn, listCollections: jest.fn().mockResolvedValue([]) };
    const jobDoc = { id: "job-1", ref: jobRef, data: () => ({ uid: ctx.uid, projectId: ctx.pid }) };
    const seq = [
      mockPage([d]),                                              // sources.get (validate)
      mockPage([jobDoc]),                                         // jobs.get (validate)
      emptyPage,                                                  // investigations.get (validate)
    ];
    for (let i = 0; i < 13; i++) seq.push(emptyPage, emptyPage); // 13 colls × 2 empty pages
    mockGet.mockImplementation(() => Promise.resolve(seq.shift() || emptyPage));
    mockListDocs.mockResolvedValue([]);

    const r = await deleteUserData({
      uid: ctx.uid, caseId: ctx.pid, projectId: ctx.pid,
      deleteAll: true, relationship: relationship(ctx)
    });

    expect(jobRef.listCollections).toHaveBeenCalled();
    expect(mockDeleteFn).toHaveBeenCalled();
    expect(r.errors.length).toBe(0);
  });

  test("full reset deletes narrative reconstruction collections", async () => {
    expect(PROJECT_RESET_COLLECTIONS).toEqual(expect.arrayContaining([
      "transcripts", "reconstructedProjects", "narrativeEvents", "projectArcs"
    ]));
    const source = fs.readFileSync(path.resolve(__dirname, "../userDataManager.js"), "utf8");
    for (const col of ["transcripts", "reconstructedProjects", "narrativeEvents", "projectArcs"]) {
      expect(source).toContain(`"${col}"`);
    }
  });

  test("full reset deletes agentLogs collection", async () => {
    expect(PROJECT_RESET_COLLECTIONS).toContain("agentLogs");
    const source = fs.readFileSync(path.resolve(__dirname, "../userDataManager.js"), "utf8");
    expect(source).toContain('"agentLogs"');
  });

  test("deleteCollection paginates until no documents remain", async () => {
    const ref = { delete: mockDeleteFn, listCollections: mockListColls };
    mockListColls.mockResolvedValue([]);
    const pages = [
      mockPage([{ id: "a", ref }, { id: "b", ref }]),  // page 1: 2 docs
      mockPage([{ id: "c", ref }]),                      // page 2: 1 doc
      mockPage([]),                                       // page 3: empty → stop
    ];
    const next = () => Promise.resolve(pages.shift() || mockPage([]));
    const queryObj = { get: next, startAfter: () => ({ get: next }) };
    const { deleteCollection } = require("../userDataManager");
    const fakeCol = { orderBy: () => ({ limit: () => queryObj }) };
    const count = await deleteCollection(fakeCol);
    expect(count).toBe(3);
  });
});
