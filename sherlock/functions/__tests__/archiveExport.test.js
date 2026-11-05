const {
  BATCH_SIZE,
  MAX_SELECTED_ITEMS,
  allocateFilename,
  allocateNativeFilename,
  readNativeSource,
  archiveIndex,
  sourceMap,
  normalizeSelection,
  cleanSegment,
  projectFolder,
  checksum,
  leaseExpired,
  warningTaxonomy,
  mergeWarningCounts,
  selectedBatch
} = require("../archiveExport");

function memoryDb(seed = {}) {
  const store = new Map(Object.entries(seed));
  class Ref {
    constructor(path = "") { this.path = path; }
    collection(name) { return new Ref(`${this.path}/${name}`.replace(/^\//, "")); }
    doc(id) { return new Ref(`${this.path}/${id}`.replace(/^\//, "")); }
  }
  const snapshot = (ref) => ({
    exists: store.has(ref.path),
    data: () => store.get(ref.path)
  });
  return {
    store,
    collection: (name) => new Ref(name),
    runTransaction: async (work) => work({
      get: async (ref) => snapshot(ref),
      set: (ref, value) => store.set(ref.path, value),
      update: (ref, value) => store.set(ref.path, { ...store.get(ref.path), ...value })
    })
  };
}

function item(overrides = {}) {
  return {
    recoveryId: "recovery_aaaaaaaaaaaaaaaaaaaaaaaa",
    exportFilename: "SHERLOCK/2026-01-01_Test.md",
    title: "Test", category: "document", project: "SHERLOCK",
    confidence: 0.72, canonicalArtifactId: "artifact-1",
    conversationId: "conversation-1", messageRange: { start: 2, end: 4 },
    warnings: [], checksum: "abc", ...overrides
  };
}

describe("archive export contract", () => {
  test("worker batches remain bounded without imposing a full-case ceiling", () => {
    expect(BATCH_SIZE).toBe(50);
    expect(MAX_SELECTED_ITEMS).toBe(500);
    const source = require("fs").readFileSync(require("path").resolve(__dirname, "../archiveExport.js"), "utf8");
    expect(source).not.toContain("processed > MAX_EXPORT_ITEMS");
    expect(source).not.toContain('limit(MAX_EXPORT_ITEMS)');
    expect(source).toContain("limit(BATCH_SIZE + 1)");
  });

  test("stable filenames route projects and resolve collisions without overwrite", () => {
    const counts = {};
    const reconstruction = { title: "Project: Plan?", estimatedDate: "2026-01-02T00:00:00Z", project: "Sherlock", category: "plan" };
    expect(allocateFilename(reconstruction, counts)).toBe("SHERLOCK/2026-01-02_Project Plan.md");
    expect(allocateFilename(reconstruction, counts)).toBe("SHERLOCK/2026-01-02_Project Plan (2).md");
    expect(cleanSegment("../bad/name")).toBe("bad name");
    expect(projectFolder("CONTROL TOWER")).toBe("CONTROL-TOWER");
  });

  test("native filenames preserve original extensions and binary bytes", async () => {
    const counts = {};
    const reconstruction = {
      title: "Recovered presentation",
      estimatedDate: "2026-01-02T00:00:00Z",
      project: "Sherlock",
      category: "document",
      nativeSource: {
        storagePath: "users/u/projects/p/sources/s/presentation.pptx",
        displayFileName: "Roadmap.pptx",
        originalFileName: "Roadmap.pptx",
        mimeType: "application/vnd.openxmlformats-officedocument.presentationml.presentation"
      }
    };
    expect(allocateNativeFilename(reconstruction, counts)).toBe("SHERLOCK/2026-01-02_Roadmap.pptx");
    const original = Buffer.from([0x50, 0x4b, 0x03, 0x04, 0xff, 0x00]);
    const bucket = { file: jest.fn(() => ({ download: jest.fn(async () => [original]) })) };
    const recovered = await readNativeSource(bucket, reconstruction.nativeSource);
    expect(recovered.equals(original)).toBe(true);
    expect(checksum(recovered)).toBe(checksum(original));
  });

  test("manifest helpers create an index and traceable CSV without bodies", () => {
    const record = item();
    const index = archiveIndex([record], "2026-01-01T00:00:00.000Z", 0);
    const csv = sourceMap([record]);
    expect(index).toContain("[Test](SHERLOCK/2026-01-01_Test.md)");
    expect(index).toContain("source artifact-1");
    expect(csv).toContain('"recovery_aaaaaaaaaaaaaaaaaaaaaaaa"');
    expect(csv).toContain('"2-4"');
    expect(csv).not.toContain("reconstructed body");
  });

  test("selection modes reject forged or unbounded IDs", () => {
    expect(normalizeSelection({ mode: "all" })).toMatchObject({ mode: "all" });
    expect(normalizeSelection({ mode: "selected", selectedIds: [item().recoveryId] }).selectedIds).toHaveLength(1);
    expect(() => normalizeSelection({ mode: "selected", selectedIds: ["bad"] })).toThrow("valid recovery IDs");
    expect(() => normalizeSelection({ mode: "unknown" })).toThrow("Unsupported export mode");
  });

  test("paid export entry point rejects filtered archives but admits selected selection", async () => {
    const ref = {};
    ref.collection = () => ref;
    ref.doc = () => ref;
    const db = { collection: () => ref };
    await expect(require("../archiveExport").claimJob({
      db, uid: "owner", caseId: "case-1", projectId: "case-1",
      input: { mode: "filtered", filters: {} }
    })).rejects.toMatchObject({ code: "FULL_CASE_EXPORT_REQUIRED" });

    const selectedDb = memoryDb({});
    const claim = await require("../archiveExport").claimJob({
      db: selectedDb, uid: "owner", caseId: "case-1", projectId: "case-1",
      input: { mode: "selected", selectedIds: [item().recoveryId] },
      ticketRun: { exportId: "export-1", artifactAllowance: 500 },
      nowMs: 1000, workerId: "worker-1"
    });
    expect(selectedDb.store.get("users/owner/projects/case-1/recoveryJobs/artifactArchiveExport")).toMatchObject({
      status: "running", selection: { mode: "selected", selectedIds: [item().recoveryId] },
      exportId: "export-1", artifactAllowance: 500
    });
  });

  test("reserved ticket run is attached atomically to the active export job", async () => {
    const uid = "owner", caseId = "case-1";
    const db = memoryDb({});
    const claim = await require("../archiveExport").claimJob({
      db, uid, caseId, projectId: caseId, input: { mode: "all" },
      ticketRun: { exportId: "export-1", artifactAllowance: 500 },
      nowMs: 1000, workerId: "worker-1"
    });
    expect(db.store.get(`users/${uid}/projects/${caseId}/recoveryJobs/artifactArchiveExport`)).toMatchObject({
      status: "running", selection: { mode: "all" },
      exportId: "export-1", artifactAllowance: 500, batchSize: BATCH_SIZE
    });
  });

  test("export progress totals are bounded by the reserved ticket allowance", () => {
    const source = require("fs").readFileSync(require("path").resolve(__dirname, "../archiveExport.js"), "utf8");
    expect(source).toContain("const exportTargetItems = Math.min(");
    expect(source).toContain("Number(job.artifactAllowance || 0)");
    expect(source).toContain("exportTargetBatches");
    expect(source).toContain("totalItems: exportTargetItems");
    expect(source).toContain("batchSize: BATCH_SIZE");
  });

  test("missing or already-reserved entitlement cannot start another export", async () => {
    const uid = "owner", caseId = "case-1";
    const db = memoryDb({
      [`users/${uid}/exportEntitlementCases/${caseId}`]: {
        type: "recovery_export", status: "reserved", caseId,
        projectId: caseId, entitlementId: "entitlement-1"
      }
    });
    await expect(require("../archiveExport").claimJob({
      db, uid, caseId, projectId: caseId, input: { mode: "all" }
    })).rejects.toMatchObject({ code: "ENTITLEMENT_REQUIRED" });
  });

  test("lease expiry and checksums are deterministic", () => {
    expect(leaseExpired({ leaseExpiresAt: { toMillis: () => 999 } }, 1000)).toBe(true);
    expect(leaseExpired({ leaseExpiresAt: { toMillis: () => 1001 } }, 1000)).toBe(false);
    expect(checksum("same")).toBe(checksum("same"));
    expect(checksum("same")).not.toBe(checksum("different"));
  });

  test("warning taxonomy separates notices, recoverable warnings, and artifact failures", () => {
    expect(warningTaxonomy([
      "POSSIBLE_DUPLICATE", "FRAGMENT_RECONSTRUCTED", "LOW_CONFIDENCE",
      "ARTIFACT_RECONSTRUCTION_FAILED"
    ])).toMatchObject({
      informational: 1, recoverable: 2, artifactFailures: 1, jobFailures: 0
    });
    expect(mergeWarningCounts({ LOW_CONFIDENCE: 2 }, {
      LOW_CONFIDENCE: 1, SOURCE_CONTENT_UNAVAILABLE: 3
    })).toEqual({ LOW_CONFIDENCE: 3, SOURCE_CONTENT_UNAVAILABLE: 3 });
  });

  test.each([499, 500, 501, 2968])("full-case total %i has no product ceiling", (total) => {
    expect(() => normalizeSelection({ mode: "all", total })).not.toThrow();
    expect(Math.ceil(total / BATCH_SIZE)).toBeGreaterThanOrEqual(10);
  });

  test.each([
    [49, true],
    [50, true],
    [51, false]
  ])("page containing %i records has terminal=%s", async (size, complete) => {
    const documents = Array.from({ length: size }, (_, index) => ({
      id: `recovery_${String(index).padStart(24, "0")}`,
      data: () => ({})
    }));
    const query = {
      orderBy() { return this; },
      limit() { return this; },
      startAfter() { return this; },
      async get() { return { docs: documents, size: documents.length }; }
    };
    const project = { collection: () => query };
    const page = await selectedBatch(project, { mode: "all" }, { cursor: null });
    expect(page.docs).toHaveLength(Math.min(size, BATCH_SIZE));
    expect(page.complete).toBe(complete);
    expect(page.cursor).toBe(documents[Math.min(size, BATCH_SIZE) - 1]?.id || null);
  });
});
