const mockDelete = Symbol("delete");
let mockNowMs = 1_000_000;

jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: {
    serverTimestamp: jest.fn(() => ({ toMillis: () => mockNowMs })),
    delete: jest.fn(() => mockDelete),
    increment: jest.fn((value) => ({ __increment: value }))
  },
  Timestamp: {
    now: jest.fn(() => ({ toMillis: () => mockNowMs })),
    fromMillis: jest.fn((value) => ({ toMillis: () => value }))
  }
}));

const {
  CHRONOS_STATUSES,
  FAILURE_CATEGORIES,
  WARNING_CATEGORIES,
  isValidTransition,
  initializeChronos,
  transitionChronos,
  failChronos,
  completeChronos,
  publicChronosOutcome
} = require("../chronosLifecycle");
const {
  buildJobId,
  parseSignalPath,
  inspectChronosRecovery,
  requestChronosRetry
} = require("../chronosRecovery");

function fakeDb() {
  const documents = new Map();
  const refFor = (path) => ({
    path,
    collection(name) { return collectionFor(`${path}/${name}`); },
    async get() { return snapshot(this); },
    async set(data, options) { apply(this, data, options); },
    async create(data) {
      if (documents.has(path)) throw Object.assign(new Error("exists"), { code: 6 });
      apply(this, data);
    }
  });
  const collectionFor = (path) => ({
    path,
    doc(id) { return refFor(`${path}/${id}`); }
  });
  const snapshot = (ref) => ({
    exists: documents.has(ref.path),
    data: () => documents.get(ref.path)
  });
  const apply = (ref, data, options = {}) => {
    const existing = options.merge ? { ...(documents.get(ref.path) || {}) } : {};
    for (const [key, value] of Object.entries(data)) {
      if (value === mockDelete) delete existing[key];
      else existing[key] = value;
    }
    documents.set(ref.path, existing);
  };
  return {
    documents,
    collection: collectionFor,
    recoveryDocs: [],
    collectionGroup() {
      const db = this;
      return {
        where() { return this; },
        limit() { return this; },
        async get() { return { docs: db.recoveryDocs, size: db.recoveryDocs.length }; }
      };
    },
    async runTransaction(callback) {
      return callback({
        get: async (ref) => snapshot(ref),
        set: apply
      });
    }
  };
}

const identity = {
  userId: "user-a",
  caseId: "case-a",
  projectId: "case-a",
  sourceId: "source-a"
};

describe("Chronos lifecycle state machine", () => {
  test("accepts only explicit lifecycle transitions", () => {
    expect(isValidTransition("not_requested", "queued")).toBe(true);
    expect(isValidTransition("queued", "building")).toBe(true);
    expect(isValidTransition("building", "complete")).toBe(true);
    expect(isValidTransition("building", "complete_with_warnings")).toBe(true);
    expect(isValidTransition("failed", "queued")).toBe(true);
    expect(isValidTransition("timed_out", "queued")).toBe(true);
    expect(isValidTransition("complete", "building")).toBe(false);
    expect(isValidTransition("failed", "complete")).toBe(false);
    expect(isValidTransition("cancelled", "queued")).toBe(false);
  });

  test("initialization, build, and completion are attempt guarded and idempotent", async () => {
    const db = fakeDb();
    expect((await initializeChronos({ db, ...identity, attempt: 1 })).applied).toBe(true);
    expect((await transitionChronos({
      db,
      ...identity,
      attempt: 1,
      toStatus: CHRONOS_STATUSES.BUILDING
    })).applied).toBe(true);
    expect((await completeChronos({
      db,
      ...identity,
      attempt: 1,
      counts: { evidence: 1 }
    })).applied).toBe(true);
    const duplicate = await completeChronos({ db, ...identity, attempt: 1, counts: { evidence: 1 } });
    expect(duplicate).toMatchObject({ applied: false, reason: "already_terminal" });
    const staleAttempt = await transitionChronos({
      db,
      ...identity,
      attempt: 2,
      toStatus: CHRONOS_STATUSES.BUILDING
    });
    expect(staleAttempt).toMatchObject({ applied: false, reason: "attempt_mismatch" });
    const regression = await transitionChronos({
      db,
      ...identity,
      attempt: 1,
      toStatus: CHRONOS_STATUSES.BUILDING
    });
    expect(regression).toMatchObject({ applied: false, reason: "invalid_transition" });
  });

  test("failed and timed-out operations can create one new queued attempt", async () => {
    const db = fakeDb();
    await initializeChronos({ db, ...identity, attempt: 1 });
    await failChronos({ db, ...identity, attempt: 1, category: "SUMMARY_WRITE_FAILED" });
    const retry = await initializeChronos({ db, ...identity, attempt: 2, jobId: "build_source-a_a2" });
    expect(retry).toMatchObject({ applied: true, attempt: 2 });
    const duplicate = await initializeChronos({ db, ...identity, attempt: 2, jobId: "build_source-a_a2" });
    expect(duplicate).toMatchObject({ applied: false, reason: "already_active" });
  });

  test("warning and failure vocabularies are bounded and public outcomes exclude diagnostics", () => {
    expect(Object.keys(FAILURE_CATEGORIES)).toContain("LEASE_EXPIRED");
    expect(Object.keys(WARNING_CATEGORIES)).toContain("MISSING_TIMESTAMPS");
    const outcome = publicChronosOutcome({
      chronosStatus: "failed",
      chronosAttempt: 2,
      chronosRetryable: true,
      chronosErrorCategory: "SUMMARY_WRITE_FAILED",
      chronosDiagnosticCode: "private_operator_detail",
      rawMetadata: { secret: "never" }
    });
    expect(outcome).toEqual({
      status: "failed",
      attempt: 2,
      retryable: true,
      errorCategory: "SUMMARY_WRITE_FAILED",
      message: FAILURE_CATEGORIES.SUMMARY_WRITE_FAILED.userMessage,
      warningCategories: []
    });
    expect(JSON.stringify(outcome)).not.toContain("private_operator_detail");
    expect(JSON.stringify(outcome)).not.toContain("secret");
  });

  test("recovery report is dry by default and repair marks an expired build timed out", async () => {
    const db = fakeDb();
    await initializeChronos({ db, ...identity, attempt: 1, jobId: "summary_source-a_a1" });
    await transitionChronos({ db, ...identity, attempt: 1, toStatus: CHRONOS_STATUSES.BUILDING, details: { chronosJobId: "summary_source-a_a1" } });
    const signalPath = "users/user-a/projects/case-a/sourceSignals/source-a";
    const signalRef = db.collection("users").doc("user-a").collection("projects").doc("case-a").collection("sourceSignals").doc("source-a");
    db.recoveryDocs = [{ ref: signalRef, data: () => db.documents.get(signalPath) }];

    const expiredNow = { toMillis: () => mockNowMs + (11 * 60 * 1000) };
    const report = await inspectChronosRecovery({ db, repair: false, now: expiredNow });
    expect(report).toMatchObject({ mode: "report", findingCount: 1, repairedCount: 0 });
    expect(db.documents.get(signalPath).chronosStatus).toBe("building");

    const repaired = await inspectChronosRecovery({ db, repair: true, now: expiredNow });
    expect(repaired).toMatchObject({ mode: "repair", findingCount: 1, repairedCount: 1 });
    expect(db.documents.get(signalPath)).toMatchObject({
      chronosStatus: "timed_out",
      chronosRetryable: true,
      chronosErrorCategory: "LEASE_EXPIRED"
    });
  });

  test("retry job identities are deterministic and scoped to source attempt", () => {
    expect(buildJobId("source/a", 2)).toBe("build_source_a_a2");
    expect(parseSignalPath({ path: "users/u/projects/c/sourceSignals/s" })).toEqual({
      userId: "u",
      projectId: "c",
      sourceId: "s"
    });
    expect(parseSignalPath({ path: "sourceSignals/s" })).toBeNull();
  });

  test("retry reuses the source, advances attempt, and creates no evidence records", async () => {
    const db = fakeDb();
    const base = "users/user-a/projects/case-a";
    db.documents.set(`${base}/sources/source-a`, { caseId: "case-a", status: "text_extracted" });
    db.documents.set(`${base}/sourceSignals/source-a`, {
      userId: "user-a",
      caseId: "case-a",
      projectId: "case-a",
      sourceId: "source-a",
      chronosStatus: "failed",
      status: "failed",
      chronosAttempt: 1,
      chronosRetryable: true
    });
    const beforePaths = [...db.documents.keys()];
    const result = await requestChronosRetry({ db, ...identity });
    expect(result).toMatchObject({ accepted: true, attempt: 2 });
    expect(db.documents.get(`${base}/sourceSignals/source-a`)).toMatchObject({
      chronosStatus: "queued",
      chronosAttempt: 2
    });
    expect([...db.documents.keys()].filter((path) => path.includes("/artifacts/") || path.includes("/scanResults/"))).toEqual([]);
    expect(beforePaths).toContain(`${base}/sources/source-a`);
  });

  test.each(["queued", "building", "complete"])("retry is denied while Chronos is %s", async (status) => {
    const db = fakeDb();
    const base = "users/user-a/projects/case-a";
    db.documents.set(`${base}/sources/source-a`, { caseId: "case-a", status: "text_extracted" });
    db.documents.set(`${base}/sourceSignals/source-a`, {
      chronosStatus: status,
      chronosAttempt: 1,
      chronosRetryable: status !== "complete"
    });
    const result = await requestChronosRetry({ db, ...identity });
    expect(result.accepted).toBe(false);
  });

  test("cross-case retry is denied before Firestore mutation", async () => {
    const db = fakeDb();
    const result = await requestChronosRetry({
      db,
      userId: "user-a",
      caseId: "case-a",
      projectId: "case-b",
      sourceId: "source-a"
    });
    expect(result).toEqual({ accepted: false, reason: "relationship_invalid" });
    expect(db.documents.size).toBe(0);
  });
});
