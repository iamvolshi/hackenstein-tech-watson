// Stub worker modules so dispatchEngine never executes real worker logic
// during unit tests. Only dispatch/linking is under test.
const WORKER_STUBS = [
  require.resolve("../watsonWorker"),
  require.resolve("../smithWorker"),
  require.resolve("../agent47Worker")
];
for (const workerPath of WORKER_STUBS) {
  require.cache[workerPath] = {
    id: workerPath,
    filename: workerPath,
    loaded: true,
    exports: {
      processTask: async () => ({ ok: true, skipped: "unit-test-worker-stub" })
    }
  };
}

jest.mock("../theco", () => ({
  completeInvestigation: jest.fn(async () => ({ complete: true, success: true, __stubbed: true }))
}));

const { syncAssignmentFromTask, repairTaskAssignmentLineage, dispatchReadyPlans, reclaimStaleWatsonTask, advanceSynthesisIfReady } = require("../taskManager");

jest.mock("firebase-admin/firestore", () => {
  const actual = jest.requireActual("firebase-admin/firestore");
  return {
    ...actual,
    getFirestore: jest.fn()
  };
});

const { getFirestore } = require("firebase-admin/firestore");

function makeDoc(data) {
  return {
    exists: data != null,
    data: () => data,
    id: data?.taskId || "task_1"
  };
}

function makeQuerySnapshot(docs) {
  return { docs, empty: docs.length === 0 };
}

function buildFirestoreMock() {
  const store = new Map(); // "path" -> data
  const get = (path) => store.get(path);

  const docRef = (path) => ({
    id: path.split("/").pop(),
    path,
    get: async () => makeDoc(get(path)),
    set: async (data) => { store.set(path, data); },
    update: async (patch) => { store.set(path, { ...(get(path) || {}), ...patch }); },
    collection: (sub) => collectionRef(`${path}/${sub}`)
  });

  const collectionRef = (name) => ({
    doc: (id) => docRef(`${name}/${id}`),
    add: async (data) => {
      const id = "task_1";
      store.set(`${name}/task_1`, data);
      return { id, update: async (patch) => { store.set(`${name}/${id}`, { ...(get(`${name}/${id}`) || {}), ...patch }); } };
    },
    get: async () => {
      const docs = [...store.entries()]
        .filter(([path]) => path.startsWith(`${name}/`))
        .map(([path, data]) => ({ id: path.split("/").pop(), data: () => data }));
      return makeQuerySnapshot(docs);
    },
    limit: (n) => ({
      get: async () => {
        const docs = [...store.entries()]
          .filter(([path]) => path.startsWith(`${name}/`))
          .slice(0, n)
          .map(([path, data]) => ({ id: path.split("/").pop(), data: () => data }));
        return makeQuerySnapshot(docs);
      }
    }),
    where: (field, op, value) => {
      const getDocs = async () => {
        const docs = [...store.entries()]
          .filter(([path]) => path.startsWith(`${name}/`))
          .filter(([, data]) => data && data[field] === value)
          .map(([path, data]) => ({ id: path.split("/").pop(), data: () => data }));
        return makeQuerySnapshot(docs);
      };
      return {
        limit: () => ({ get: async () => {
          const docs = await (await getDocs()).docs;
          return makeQuerySnapshot(docs.slice(0, 1));
        } }),
        orderBy: () => ({ get: getDocs }),
        get: getDocs
      };
    },
    orderBy: () => ({ limit: () => ({ get: async () => makeQuerySnapshot([]) }) })
  });

  getFirestore.mockReturnValue({
    collection: collectionRef,
    runTransaction: (fn) => fn({ get, update: async (r, patch) => { store.set(r.path, { ...(get(r.path) || {}), ...patch }); } })
  });

  return { store, get };
}

describe("taskManager -> assignment sync", () => {
  let mock;

  beforeEach(() => {
    mock = buildFirestoreMock();
  });

  test("syncAssignmentFromTask sets assignment complete with taskId", async () => {
    const invPath = "investigations/inv_1";
    const assignmentPath = `${invPath}/assignments/asgn_smith_s1`;
    const taskPath = `${invPath}/tasks/task_1`;
    mock.store.set(taskPath, { taskId: "task_1", assignmentId: "asgn_smith_s1", metadata: {} });
    mock.store.set(assignmentPath, { assignmentId: "asgn_smith_s1", status: "dispatched", taskId: null });

    await syncAssignmentFromTask("inv_1", "task_1", "complete", { findingId: "find_1", decisionId: "dec_1" });

    const assignment = mock.get(assignmentPath);
    expect(assignment.status).toBe("complete");
    expect(assignment.taskId).toBe("task_1");
    expect(assignment.completedAt).toBeDefined();
    expect(assignment.result).toEqual({ findingId: "find_1", decisionId: "dec_1", resultId: null, output: null });
  });

  test("syncAssignmentFromTask sets assignment failed safely without fake result", async () => {
    const invPath = "investigations/inv_1";
    const assignmentPath = `${invPath}/assignments/asgn_watson_s1`;
    const taskPath = `${invPath}/tasks/task_1`;
    mock.store.set(taskPath, { taskId: "task_1", assignmentId: "asgn_watson_s1", metadata: {} });
    mock.store.set(assignmentPath, { assignmentId: "asgn_watson_s1", status: "dispatched", taskId: null });

    await syncAssignmentFromTask("inv_1", "task_1", "failed", { errorLog: "No evidence found." });

    const assignment = mock.get(assignmentPath);
    expect(assignment.status).toBe("failed");
    expect(assignment.failedAt).toBeDefined();
    expect(assignment.failure).toEqual({ code: null, message: "No evidence found." });
    expect(assignment.result).toBeUndefined();
  });

  test("syncAssignmentFromTask falls back to legacy metadata.assignmentId", async () => {
    const invPath = "investigations/inv_1";
    const assignmentPath = `${invPath}/assignments/asgn_legacy_s1`;
    const taskPath = `${invPath}/tasks/task_1`;
    mock.store.set(taskPath, { taskId: "task_1", assignmentId: null, metadata: { assignmentId: "asgn_legacy_s1" } });
    mock.store.set(assignmentPath, { assignmentId: "asgn_legacy_s1", status: "dispatched", taskId: null });

    await syncAssignmentFromTask("inv_1", "task_1", "complete");

    const assignment = mock.get(assignmentPath);
    expect(assignment.status).toBe("complete");
    expect(assignment.taskId).toBe("task_1");
  });

  test("syncAssignmentFromTask is idempotent and skips missing assignment", async () => {
    const invPath = "investigations/inv_1";
    const taskPath = `${invPath}/tasks/task_1`;
    mock.store.set(taskPath, { taskId: "task_1", assignmentId: "asgn_missing", metadata: {} });

    await expect(syncAssignmentFromTask("inv_1", "task_1", "complete"))
      .resolves.toBeUndefined();
    // No assignment created, no crash.
    expect(mock.get(`${invPath}/assignments/asgn_missing`)).toBeUndefined();
  });

  test("syncAssignmentFromTask does nothing when task has no assignmentId", async () => {
    const invPath = "investigations/inv_1";
    mock.store.set(`${invPath}/tasks/task_1`, { taskId: "task_1", assignmentId: null, metadata: {} });

    await expect(syncAssignmentFromTask("inv_1", "task_1", "complete"))
      .resolves.toBeUndefined();
  });
});

describe("taskManager -> assignment lineage repair (backfill)", () => {
  let mock;

  beforeEach(() => {
    mock = buildFirestoreMock();
  });

  const inv = "inv_1";
  const invPath = `investigations/${inv}`;
  const taskPath = (id) => `${invPath}/tasks/${id}`;
  const asgnPath = (id) => `${invPath}/assignments/${id}`;

  test("dry run reports stale completed assignments without writing", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith" } });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "dispatched", taskId: null });
    mock.store.set(taskPath("t_assoc"), { taskId: "t_assoc", status: "complete", metadata: { assignmentId: "asgn_assoc" } });
    mock.store.set(asgnPath("asgn_assoc"), { assignmentId: "asgn_assoc", status: "dispatched", taskId: null });
    mock.store.set(`${invPath}/findings/f_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d_t_smith`, { taskId: "t_smith" });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: true });

    expect(report.investigationId).toBe("inv_1");
    expect(report.scannedTasks).toBe(2);
    expect(report.eligibleRepairs).toBe(2);
    expect(report.wouldRepair).toHaveLength(2);
    expect(report.repairedAssignments).toBe(0);
    // No write happened in dry run.
    expect(mock.get(asgnPath("asgn_smith")).status).toBe("dispatched");
    expect(mock.get(asgnPath("asgn_assoc")).status).toBe("dispatched");
  });

  test("repair updates stale completed assignments with taskId + completedAt + refs", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith" } });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "dispatched", taskId: null });
    mock.store.set(taskPath("t_assoc"), { taskId: "t_assoc", status: "complete", metadata: { assignmentId: "asgn_assoc" } });
    mock.store.set(asgnPath("asgn_assoc"), { assignmentId: "asgn_assoc", status: "dispatched", taskId: null });
    mock.store.set(`${invPath}/findings/f_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d_t_smith`, { taskId: "t_smith" });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: false });

    expect(report.repairedAssignments).toBe(2);
    const smith = mock.get(asgnPath("asgn_smith"));
    expect(smith.status).toBe("complete");
    expect(smith.taskId).toBe("t_smith");
    expect(smith.completedAt).toBeDefined();
    expect(smith.result).toEqual({ findingId: "f_t_smith", decisionId: "d_t_smith", resultId: null, output: null });
    const assoc = mock.get(asgnPath("asgn_assoc"));
    expect(assoc.status).toBe("complete");
    expect(assoc.taskId).toBe("t_assoc");
    expect(assoc.completedAt).toBeDefined();
  });

  test("repair updates stale failed assignment safely", async () => {
    mock.store.set(taskPath("t_watson"), { taskId: "t_watson", status: "failed", errorLog: "No evidence.", metadata: { assignmentId: "asgn_watson" } });
    mock.store.set(asgnPath("asgn_watson"), { assignmentId: "asgn_watson", status: "running", taskId: null });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: false });

    expect(report.repairedAssignments).toBe(1);
    const watson = mock.get(asgnPath("asgn_watson"));
    expect(watson.status).toBe("failed");
    expect(watson.taskId).toBe("t_watson");
    expect(watson.failedAt).toBeDefined();
    expect(watson.result).toBeUndefined();
  });

  test("repair skips already-complete assignments", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith" } });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "complete", taskId: "t_smith", completedAt: {} });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: false });

    expect(report.repairedAssignments).toBe(0);
    expect(report.skippedAssignments).toBe(1);
    expect(report.skipped[0].reason).toBe("already_terminal");
  });

  test("repair skips tasks without an assignment link", async () => {
    mock.store.set(taskPath("t_orphan"), { taskId: "t_orphan", status: "complete", metadata: {} });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: false });

    expect(report.repairedAssignments).toBe(0);
    expect(report.skippedAssignments).toBe(1);
    expect(report.skipped[0].reason).toBe("no_assignment_link");
  });

  test("repair is idempotent on second run", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith" } });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "dispatched", taskId: null });
    mock.store.set(`${invPath}/findings/f_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d_t_smith`, { taskId: "t_smith" });

    const first = await repairTaskAssignmentLineage(inv, { dryRun: false });
    expect(first.repairedAssignments).toBe(1);
    expect(first.repaired.length).toBe(1);

    const second = await repairTaskAssignmentLineage(inv, { dryRun: false });
    expect(second.repairedAssignments).toBe(0);
    expect(second.skippedAssignments).toBe(1);
    expect(second.skipped[0].reason).toBe("already_terminal");
  });

  test("repair does not create duplicate assignments", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith" } });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "dispatched", taskId: null });
    mock.store.set(`${invPath}/findings/f_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d_t_smith`, { taskId: "t_smith" });

    await repairTaskAssignmentLineage(inv, { dryRun: false });
    await repairTaskAssignmentLineage(inv, { dryRun: false });

    const assignments = [...mock.store.entries()]
      .filter(([path]) => path.startsWith(`${invPath}/assignments/`))
      .map(([path]) => path);
    expect(assignments).toHaveLength(1);
  });
});

describe("taskManager -> dispatch-after-repair handoff", () => {
  let mock;

  beforeEach(() => {
    mock = buildFirestoreMock();
  });

  const inv = "inv_1";
  const invPath = `investigations/${inv}`;
  const taskPath = (id) => `${invPath}/tasks/${id}`;
  const asgnPath = (id) => `${invPath}/assignments/${id}`;

  function seedPipeline() {
    // Completed smith + association assignments (already terminal).
    mock.store.set(asgnPath("asgn_smith_x"), { assignmentId: "asgn_smith_x", planId: "auto_dispatch", status: "complete", taskId: "t_smith", agent: "smith", type: "integrity_scan", createdAt: {} });
    mock.store.set(asgnPath("asgn_assoc_x"), { assignmentId: "asgn_assoc_x", planId: "auto_dispatch", status: "complete", taskId: "t_assoc", agent: "evidence_association_specialist", type: "structure_scan", createdAt: {} });
    // Ready-but-stuck WATSON downstream assignment.
    mock.store.set(asgnPath("asgn_watson_x"), { assignmentId: "asgn_watson_x", planId: "auto_dispatch", status: "waiting", taskId: null, agent: "watson", type: "conversation_reconstruction", dependsOn: ["asgn_smith_x", "asgn_assoc_x"], createdAt: {} });
  }

  test("dry run reports ready downstream WATSON without writing", async () => {
    seedPipeline();
    const report = await dispatchReadyPlans(inv, { dryRun: true });
    expect(report.wouldDispatch).toHaveLength(1);
    expect(report.wouldDispatch[0].assignmentId).toBe("asgn_watson_x");
    expect(report.wouldDispatch[0].agent).toBe("watson");
    expect(report.dispatched).toHaveLength(0);
    const watson = mock.get(asgnPath("asgn_watson_x"));
    expect(watson.status).toBe("waiting");
    expect(watson.taskId).toBeNull();
  });

  test("repair with dispatchAfterRepair dispatches ready downstream assignment", async () => {
    // Stale dependency assignments (dispatched, not terminal) to be repaired.
    mock.store.set(asgnPath("asgn_smith_x"), { assignmentId: "asgn_smith_x", planId: "auto_dispatch", status: "dispatched", taskId: "t_smith", agent: "smith", type: "integrity_scan", createdAt: {} });
    mock.store.set(asgnPath("asgn_assoc_x"), { assignmentId: "asgn_assoc_x", planId: "auto_dispatch", status: "dispatched", taskId: "t_assoc", agent: "evidence_association_specialist", type: "structure_scan", createdAt: {} });
    mock.store.set(asgnPath("asgn_watson_x"), { assignmentId: "asgn_watson_x", planId: "auto_dispatch", status: "waiting", taskId: null, agent: "watson", type: "conversation_reconstruction", dependsOn: ["asgn_smith_x", "asgn_assoc_x"], createdAt: {} });
    // Terminal tasks whose assignments are stale.
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", status: "complete", metadata: { assignmentId: "asgn_smith_x" } });
    mock.store.set(taskPath("t_assoc"), { taskId: "t_assoc", status: "complete", metadata: { assignmentId: "asgn_assoc_x" } });
    mock.store.set(`${invPath}/findings/f_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d_t_smith`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/findings/f_t_assoc`, { taskId: "t_assoc" });
    mock.store.set(`${invPath}/decisions/d_t_assoc`, { taskId: "t_assoc" });

    const report = await repairTaskAssignmentLineage(inv, { dryRun: false, dispatchAfterRepair: true });

    expect(report.repairedAssignments).toBe(2);
    expect(report.dispatch.wouldDispatch.some((d) => d.assignmentId === "asgn_watson_x")).toBe(true);
    expect(report.dispatch.dispatched.some((d) => d.assignmentId === "asgn_watson_x")).toBe(true);
    const watson = mock.get(asgnPath("asgn_watson_x"));
    expect(watson.taskId).toBeTruthy();
    expect(["dispatched", "eligible", "running"]).toContain(watson.status);
  });

  test("assignment with unsatisfied dependencies does not dispatch", async () => {
    mock.store.set(asgnPath("asgn_watson_x"), { assignmentId: "asgn_watson_x", planId: "auto_dispatch", status: "waiting", taskId: null, agent: "watson", type: "conversation_reconstruction", dependsOn: ["asgn_smith_x", "asgn_assoc_x"], createdAt: {} });
    mock.store.set(asgnPath("asgn_smith_x"), { assignmentId: "asgn_smith_x", planId: "auto_dispatch", status: "dispatched", taskId: "t_smith", createdAt: {} });
    // asgn_assoc_x missing -> dependency unsatisfied.

    const report = await dispatchReadyPlans(inv, { dryRun: false });

    expect(report.dispatched).toHaveLength(0);
    expect(report.skipped.some((s) => s.assignmentId === "asgn_watson_x" && s.reason === "dependencies_unsatisfied")).toBe(true);
    const watson = mock.get(asgnPath("asgn_watson_x"));
    expect(watson.taskId).toBeNull();
  });

  test("second dispatch invocation is idempotent (no duplicate task)", async () => {
    seedPipeline();
    await dispatchReadyPlans(inv, { dryRun: false });
    const firstTaskId = mock.get(asgnPath("asgn_watson_x")).taskId;

    const report = await dispatchReadyPlans(inv, { dryRun: false });
    expect(report.dispatched).toHaveLength(0);
    const watson = mock.get(asgnPath("asgn_watson_x"));
    expect(watson.taskId).toBe(firstTaskId);
  });
});

describe("taskManager -> stale WATSON task reclaim", () => {
  let mock;

  beforeEach(() => {
    mock = buildFirestoreMock();
  });

  const inv = "inv_1";
  const invPath = `investigations/${inv}`;
  const taskPath = (id) => `${invPath}/tasks/${id}`;
  const asgnPath = (id) => `${invPath}/assignments/${id}`;
  const stale = new Date(Date.now() - 600000).toISOString(); // 10 min old

  function seedOrphanedWatson() {
    mock.store.set(taskPath("t_watson"), {
      taskId: "t_watson", agent: "watson", status: "running",
      claimedBy: "watson", claimedAt: stale, updatedAt: stale,
      assignmentId: "asgn_watson", metadata: { assignmentId: "asgn_watson" }
    });
    mock.store.set(asgnPath("asgn_watson"), { assignmentId: "asgn_watson", status: "dispatched", taskId: "t_watson" });
  }

  test("dry run identifies stale running WATSON task without writing", async () => {
    seedOrphanedWatson();
    const report = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: true, staleMs: 60000 });
    expect(report.reclaimable).toBe(true);
    expect(report.requeued).toBe(false);
    const task = mock.get(taskPath("t_watson"));
    expect(task.status).toBe("running");
  });

  test("fresh running task is not reclaimed", async () => {
    mock.store.set(taskPath("t_watson"), { taskId: "t_watson", agent: "watson", status: "running", claimedBy: "watson", updatedAt: new Date().toISOString(), assignmentId: "asgn_watson" });
    mock.store.set(asgnPath("asgn_watson"), { assignmentId: "asgn_watson", status: "dispatched", taskId: "t_watson" });
    const report = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    expect(report.reclaimable).toBe(false);
    expect(report.reason).toBe("fresh_heartbeat");
  });

  test("complete task is not reclaimed", async () => {
    mock.store.set(taskPath("t_watson"), { taskId: "t_watson", agent: "watson", status: "complete", completedAt: stale, updatedAt: stale, assignmentId: "asgn_watson" });
    mock.store.set(asgnPath("asgn_watson"), { assignmentId: "asgn_watson", status: "complete", taskId: "t_watson" });
    const report = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    expect(report.reclaimable).toBe(false);
    expect(report.reason).toBe("status_complete");
  });

  test("non-WATSON task is not reclaimed", async () => {
    mock.store.set(taskPath("t_smith"), { taskId: "t_smith", agent: "smith", status: "running", claimedBy: "smith", updatedAt: stale, assignmentId: "asgn_smith" });
    mock.store.set(asgnPath("asgn_smith"), { assignmentId: "asgn_smith", status: "dispatched", taskId: "t_smith" });
    const report = await reclaimStaleWatsonTask(inv, "t_smith", { dryRun: false, staleMs: 60000 });
    expect(report.reclaimable).toBe(false);
    expect(report.reason).toBe("agent_smith");
  });

  test("task with mismatched assignment is not reclaimed", async () => {
    mock.store.set(taskPath("t_watson"), { taskId: "t_watson", agent: "watson", status: "running", claimedBy: "watson", updatedAt: stale, assignmentId: "asgn_watson" });
    mock.store.set(asgnPath("asgn_watson"), { assignmentId: "asgn_watson", status: "dispatched", taskId: "other_task" });
    const report = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    expect(report.reclaimable).toBe(false);
    expect(report.reason).toBe("assignment_task_mismatch");
  });

  test("reclaim requeues stale task safely with recovery metadata", async () => {
    seedOrphanedWatson();
    const report = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    expect(report.reclaimable).toBe(true);
    expect(report.requeued).toBe(true);
    const task = mock.get(taskPath("t_watson"));
    expect(task.status).toBe("pending");
    expect(task.claimedBy).toBeNull();
    expect(task.recovery.reason).toBe("orphaned_local_dispatch_process");
    expect(task.recovery.previousStatus).toBe("running");
    expect(task.recovery.previousClaimedBy).toBe("watson");
    // Assignment remains honest.
    const asgn = mock.get(asgnPath("asgn_watson"));
    expect(asgn.status).toBe("dispatched");
    expect(asgn.taskId).toBe("t_watson");
  });

  test("second reclaim is idempotent (no duplicate requeue)", async () => {
    seedOrphanedWatson();
    await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    const second = await reclaimStaleWatsonTask(inv, "t_watson", { dryRun: false, staleMs: 60000 });
    expect(second.reclaimable).toBe(false);
    expect(second.reason).toBe("status_pending");
  });
});

describe("taskManager -> synthesis advancement", () => {
  let mock;

  beforeEach(() => {
    mock = buildFirestoreMock();
  });

  const inv = "inv_1";
  const invPath = `investigations/${inv}`;
  const asgnPath = (id) => `${invPath}/assignments/${id}`;

  function seedCompletePipeline() {
    mock.store.set(`${invPath}`, { status: "processing", caseId: "case_x" });
    mock.store.set(asgnPath("asgn_smith_x"), { assignmentId: "asgn_smith_x", planId: "auto_dispatch", status: "complete", agent: "smith", required: true });
    mock.store.set(asgnPath("asgn_assoc_x"), { assignmentId: "asgn_assoc_x", planId: "auto_dispatch", status: "complete", agent: "evidence_association_specialist", required: true });
    mock.store.set(asgnPath("asgn_watson_x"), { assignmentId: "asgn_watson_x", planId: "auto_dispatch", status: "complete", agent: "watson", required: true });
    mock.store.set(`${invPath}/findings/f1`, { taskId: "t_smith" });
    mock.store.set(`${invPath}/decisions/d1`, { taskId: "t_smith" });
  }

  test("dry run reports synthesis ready without writing", async () => {
    seedCompletePipeline();
    const report = await advanceSynthesisIfReady(inv, { dryRun: true });
    expect(report.wouldStartSynthesis).toBe(true);
    expect(report.blockingAssignments).toHaveLength(0);
    expect(report.started).toBe(false);
    expect(report.synthesisExists).toBe(false);
    // No writes: investigation status unchanged.
    expect(mock.get(`${invPath}`).status).toBe("processing");
  });

  test("non-terminal assignment blocks synthesis", async () => {
    seedCompletePipeline();
    mock.store.set(asgnPath("asgn_watson_x"), { assignmentId: "asgn_watson_x", planId: "auto_dispatch", status: "dispatched", agent: "watson", required: true });
    const report = await advanceSynthesisIfReady(inv, { dryRun: false });
    expect(report.wouldStartSynthesis).toBe(false);
    expect(report.wouldSkipReason).toBe("non_terminal_assignments");
    expect(report.blockingAssignments.some((b) => b.assignmentId === "asgn_watson_x")).toBe(true);
  });

  test("completed WATSON assignment allows synthesis eligibility", async () => {
    seedCompletePipeline();
    const report = await advanceSynthesisIfReady(inv, { dryRun: true });
    expect(report.wouldStartSynthesis).toBe(true);
  });

  test("missing WATSON output (no findings) reports honest reason", async () => {
    seedCompletePipeline();
    mock.store.delete(`${invPath}/findings/f1`);
    const report = await advanceSynthesisIfReady(inv, { dryRun: true });
    expect(report.wouldStartSynthesis).toBe(false);
    expect(report.wouldSkipReason).toBe("missing_findings");
  });

  test("live run invokes synthesis via theco.completeInvestigation", async () => {
    seedCompletePipeline();
    const report = await advanceSynthesisIfReady(inv, { dryRun: false });
    expect(report.wouldStartSynthesis).toBe(true);
    expect(report.started).toBe(true);
  });

  test("already-complete synthesis is skipped idempotently", async () => {
    seedCompletePipeline();
    mock.store.set(`${invPath}/synthesis/latest`, { status: "complete", revision: 1 });
    const report = await advanceSynthesisIfReady(inv, { dryRun: false });
    expect(report.synthesisExists).toBe(true);
    expect(report.wouldStartSynthesis).toBe(false);
    expect(report.wouldSkipReason).toBe("synthesis_already_complete");
    expect(report.started).toBe(false);
  });
});
