const { MAX_BATCH_BYTES, MAX_BATCH_OPS, serializedBytes, writeBatchesBySize } = require("../firestoreBatch");

function fakeDb() {
  const commits = [];
  return {
    commits,
    batch() {
      const operations = [];
      return {
        operations,
        set(ref, data, options) { operations.push({ type: "set", ref, data, options }); },
        delete(ref) { operations.push({ type: "delete", ref }); },
        async commit() { commits.push(operations.slice()); }
      };
    }
  };
}

function setOp(ref, data, options = {}) {
  return { type: "set", ref, data, options };
}

function deleteOp(ref) {
  return { type: "delete", ref };
}

function refFor(id) {
  return { id };
}

describe("firestoreBatch byte-aware writer", () => {
  test("single batch when total payload is below the byte threshold", async () => {
    const db = fakeDb();
    const operations = [
      setOp(refFor("a"), { id: "a", text: "x".repeat(100) }),
      setOp(refFor("b"), { id: "b", text: "y".repeat(100) }),
      deleteOp(refFor("stale"))
    ];
    const stats = await writeBatchesBySize(db, operations);
    expect(stats.batchCount).toBe(1);
    expect(db.commits).toHaveLength(1);
    expect(db.commits[0].map((op) => op.type)).toEqual(["set", "set", "delete"]);
    expect(stats.largestBatchBytes).toBeLessThanOrEqual(MAX_BATCH_BYTES);
  });

  test("large payloads split into multiple byte-bounded batches", async () => {
    const db = fakeDb();
    const docSize = 2 * 1024 * 1024;
    const operations = Array.from({ length: 6 }, (_, index) =>
      setOp(refFor(String(index)), { id: String(index), text: "z".repeat(docSize) })
    );
    const stats = await writeBatchesBySize(db, operations);
    expect(stats.batchCount).toBeGreaterThan(1);
    for (const commit of db.commits) {
      const commitBytes = commit.reduce((sum, op) => sum + serializedBytes(op.data), 0);
      expect(commitBytes).toBeLessThanOrEqual(MAX_BATCH_BYTES);
    }
    expect(stats.largestBatchBytes).toBeLessThanOrEqual(MAX_BATCH_BYTES);
    expect(stats.batchSizes.every((size) => size <= MAX_BATCH_BYTES)).toBe(true);
  });

  test("never splits a single oversized document into a partial batch", async () => {
    const db = fakeDb();
    const oversized = setOp(refFor("big"), { id: "big", text: "q".repeat(MAX_BATCH_BYTES + 1024) });
    const small = setOp(refFor("small"), { id: "small", text: "tiny" });
    const stats = await writeBatchesBySize(db, [oversized, small]);
    const committedSet = db.commits.flatMap((commit) => commit.filter((op) => op.type === "set"));
    expect(committedSet).toHaveLength(2);
    expect(stats.batchCount).toBeGreaterThanOrEqual(1);
    expect(stats.largestDocBytes).toBeGreaterThan(MAX_BATCH_BYTES);
  });

  test("operation-count cap is still respected alongside byte cap", async () => {
    const db = fakeDb();
    const operations = Array.from({ length: MAX_BATCH_OPS + 100 }, (_, index) =>
      setOp(refFor(String(index)), { id: String(index), text: "s" })
    );
    const stats = await writeBatchesBySize(db, operations);
    for (const commit of db.commits) {
      expect(commit.length).toBeLessThanOrEqual(MAX_BATCH_OPS);
    }
    expect(stats.batchCount).toBeGreaterThan(1);
  });

  test("empty operation list produces no commits", async () => {
    const db = fakeDb();
    const stats = await writeBatchesBySize(db, []);
    expect(stats.batchCount).toBe(0);
    expect(db.commits).toHaveLength(0);
  });

  test("custom maxBatchBytes option overrides the default threshold", async () => {
    const db = fakeDb();
    const threshold = 4096;
    const operations = Array.from({ length: 20 }, (_, index) =>
      setOp(refFor(String(index)), { id: String(index), text: "v".repeat(512) })
    );
    const stats = await writeBatchesBySize(db, operations, { maxBatchBytes: threshold });
    expect(stats.batchCount).toBeGreaterThan(1);
    for (const commit of db.commits) {
      const commitBytes = commit.reduce((sum, op) => sum + serializedBytes(op.data), 0);
      expect(commitBytes).toBeLessThanOrEqual(threshold);
    }
  });

  test("serializedBytes reflects JSON payload size", () => {
    expect(serializedBytes({ a: "x".repeat(100) })).toBeGreaterThan(100);
    expect(serializedBytes(null)).toBe(4);
  });
});
