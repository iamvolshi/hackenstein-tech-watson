const {
  BATCH_SIZE,
  MAX_ATTEMPTS,
  leaseExpired,
  createOrClaimJob
} = require("../recoveryBackfill");
const fs = require("fs");
const path = require("path");

function fakeDb(existing = null) {
  const writes = [];
  const ref = { path: "job" };
  ref.collection = () => ref;
  ref.doc = () => ref;
  return {
    writes,
    collection: () => ref,
    async runTransaction(callback) {
      return callback({
        get: async () => ({ exists: Boolean(existing), data: () => existing }),
        set: (_ref, data) => writes.push(data)
      });
    }
  };
}

describe("recovery backfill lifecycle", () => {
  test("uses a bounded batch and retry budget", () => {
    expect(BATCH_SIZE).toBe(75);
    expect(MAX_ATTEMPTS).toBe(3);
  });

  test("lease expiry is authoritative", () => {
    expect(leaseExpired({ leaseExpiresAt: { toMillis: () => 999 } }, 1000)).toBe(true);
    expect(leaseExpired({ leaseExpiresAt: { toMillis: () => 1001 } }, 1000)).toBe(false);
  });

  test("creates a checkpointed owner/case/project job", async () => {
    const db = fakeDb();
    const claim = await createOrClaimJob({ db, uid: "u1", caseId: "case-1", projectId: "case-1", nowMs: 1000, workerId: "worker-1" });
    expect(claim.alreadyComplete).toBe(false);
    expect(db.writes[0]).toMatchObject({
      userId: "u1", caseId: "case-1", projectId: "case-1",
      cursor: null, processedCount: 0, status: "running",
      attempt: 1, maxAttempts: 3, leaseOwner: "worker-1"
    });
  });

  test("rejects duplicate active jobs", async () => {
    const db = fakeDb({ status: "running", attempt: 1, leaseExpiresAt: { toMillis: () => 5000 } });
    await expect(createOrClaimJob({ db, uid: "u1", caseId: "case-1", projectId: "case-1", nowMs: 1000 })).rejects.toMatchObject({ code: "ACTIVE_JOB_EXISTS" });
  });

  test("resumes an expired lease from its checkpoint", async () => {
    const db = fakeDb({ status: "running", cursor: "artifact-75", processedCount: 75, attempt: 1, leaseExpiresAt: { toMillis: () => 500 } });
    await createOrClaimJob({ db, uid: "u1", caseId: "case-1", projectId: "case-1", nowMs: 1000, workerId: "worker-2", resume: true });
    expect(db.writes[0]).toMatchObject({ cursor: "artifact-75", processedCount: 75, attempt: 1, leaseOwner: "worker-2" });
  });

  test("increments failed attempts and enforces the maximum", async () => {
    const retry = fakeDb({ status: "failed", cursor: "a", processedCount: 1, attempt: 2 });
    await createOrClaimJob({ db: retry, uid: "u", caseId: "c", projectId: "c", resume: true });
    expect(retry.writes[0].attempt).toBe(3);
    const exhausted = fakeDb({ status: "failed", attempt: 3 });
    await expect(createOrClaimJob({ db: exhausted, uid: "u", caseId: "c", projectId: "c", resume: true })).rejects.toMatchObject({ code: "MAX_ATTEMPTS" });
  });

  test("completed jobs are idempotent unless an explicit resume is requested", async () => {
    const existing = { status: "complete", processedCount: 500, recoveredCount: 73 };
    const db = fakeDb(existing);
    const claim = await createOrClaimJob({ db, uid: "u", caseId: "c", projectId: "c" });
    expect(claim).toMatchObject({ alreadyComplete: true, job: existing });
    expect(db.writes).toHaveLength(0);
  });

  test("job telemetry does not publish canonical inventory counters", () => {
    const source = fs.readFileSync(path.resolve(__dirname, "../recoveryBackfill.js"), "utf8");
    expect(source).toContain('stage: complete ? "recovery_complete" : "waiting_for_next_batch"');
    expect(source).toContain("publishSummary: complete");
    expect(source).toContain("recoveredCount: FieldValue.delete()");
    expect(source).toContain("duplicateCount: FieldValue.delete()");
    expect(source).toContain("revisionCount: FieldValue.delete()");
    expect(source).toContain("unclassifiedCount: FieldValue.delete()");
    expect(source).toContain("totalRecords");
    expect(source).toContain("currentBatch");
    expect(source).toContain("heartbeatAt");
    expect(source).toContain('continuationState: complete ? "canonical_inventory_published" : "next_batch_queued"');
  });
});
