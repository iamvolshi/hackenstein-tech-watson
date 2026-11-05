const {
  TYPE,
  GENERATION_SCHEMA_VERSION,
  STATUS_REQUESTED,
  STATUS_QUEUED,
  STATUS_GENERATING,
  STATUS_WRITING_EXPORT,
  STATUS_COMPLETE,
  STATUS_FAILED,
  ACTIVE_STATUSES,
  FAILURE_ENTITLEMENT_REQUIRED,
  FAILURE_NO_EVIDENCE,
  FAILURE_MODEL_NOT_CONFIGURED,
  createGenerationRequest,
  generationStatus,
  generationRef,
  reportRef,
  exportRef,
  legacyGenerationRef,
  legacyReportRef,
  legacyExportRef,
  markQueued,
  markWritingExport,
  claimGeneration,
  assembleEvidence,
  hasIndexedEvidence,
  buildWatsonPrompt,
  buildReportSections,
  failGeneration,
  completeGeneration,
  processGenerationRequest
} = require("../watsonReportGeneration");

let autoIdCounter = 0;

function makeRef(db, pathString) {
  const segments = pathString.split("/").filter(Boolean);
  let node = db._root || { parent: null, key: null, data: null, children: new Map() };
  if (!db._root) db._root = node;
  for (let i = 0; i < segments.length; i++) {
    let child = node.children.get(segments[i]);
    if (!child) { child = { parent: node, key: segments[i], data: null, children: new Map() }; node.children.set(segments[i], child); }
    node = child;
  }
  const ref = {
    id: node.key,
    path: pathString,
    _node: node,
    exists: () => node.data != null,
    get: async () => ({ exists: node.data != null, data: () => node.data }),
    set: async (data) => { node.data = data; },
    update: async (patch) => { node.data = { ...(node.data || {}), ...patch }; },
    collection(sub) {
      return {
        doc(subId) {
          if (subId == null) subId = `auto_${++autoIdCounter}`;
          return makeRef(db, `${pathString}/${sub}/${subId}`);
        }
      };
    }
  };
  db._refs = db._refs || new Map();
  db._refs.set(pathString, ref);
  return ref;
}

function makeDb() {
  const db = {
    _root: null,
    _refs: new Map(),
    collection(collectionPath) {
      return {
        doc(id) {
          if (id == null) id = `auto_${++autoIdCounter}`;
          return makeRef(db, `${collectionPath}/${id}`);
        }
      };
    },
    runTransaction(fn) {
      const transaction = {
        get: async (ref) => ({ exists: ref._node.data != null, data: () => ref._node.data }),
        create: async (ref, data) => { ref._node.data = data; },
        set: async (ref, data) => { ref._node.data = data; },
        update: async (ref, patch) => { ref._node.data = { ...(ref._node.data || {}), ...patch }; }
      };
      return fn(transaction);
    }
  };
  return db;
}

function paidEntitlement(db, caseId = "case_x") {
  makeRef(db, `users/user_a/watsonReports/${caseId}`)._node.data = {
    type: "watson_report", status: "paid", userId: "user_a", projectId: "proj_p", caseId
  };
}

function sampleEvidence() {
  return {
    caseId: "case_x",
    projectId: "proj_p",
    evidenceCounts: { artifacts: 2, sources: 1, timelineEvents: 3, recoveryArtifacts: 0 },
    sourceIds: ["src_a"],
    artifactIds: ["art_a", "art_b"],
    timelineEventIds: ["t1", "t2", "t3"],
    recoveryIds: [],
    artifactSummaries: [
      { artifactId: "art_a", fileName: "first.txt" },
      { artifactId: "art_b", fileName: "second.txt" }
    ],
    sourceSummaries: [{ sourceId: "src_a", fileName: "conv.log" }],
    timelineSummaries: [{ timelineEventId: "t1", timestamp: 1, label: "event" }],
    recoveryCount: 0
  };
}

function sampleReport() {
  return {
    summary: "The indexed evidence shows two artifacts.",
    sections: [
      { heading: "Recovery summary", body: "Recovered first.txt." },
      { heading: "Key observations", body: "Observed timestamps." }
    ]
  };
}

describe("WATSON Report generation contract", () => {
  test("contract constants are fixed", () => {
    expect(TYPE).toBe("watson_report_generation");
    expect(GENERATION_SCHEMA_VERSION).toBe(1);
    expect(STATUS_REQUESTED).toBe("requested");
    expect(STATUS_QUEUED).toBe("queued");
    expect(STATUS_GENERATING).toBe("generating");
    expect(STATUS_WRITING_EXPORT).toBe("writing_export");
    expect(STATUS_COMPLETE).toBe("complete");
    expect(STATUS_FAILED).toBe("failed");
    expect([...ACTIVE_STATUSES]).toEqual(["requested", "queued", "generating", "writing_export"]);
  });

  test("per-run identity paths: generation/report/export share the generationId", () => {
    const db = makeDb();
    expect(generationRef(db, "user_a", "gen_1").path).toBe("users/user_a/watsonReportGenerations/gen_1");
    expect(reportRef(db, "user_a", "case_x", "gen_1").path).toBe("users/user_a/watsonReports/case_x/reports/gen_1");
    expect(exportRef(db, "user_a", "gen_1").path).toBe("users/user_a/watsonExports/gen_1");
    expect(legacyGenerationRef(db, "user_a", "case_x").path).toBe("users/user_a/watsonReportGenerations/case_x");
    expect(legacyReportRef(db, "user_a", "case_x").path).toBe("users/user_a/watsonReports/case_x/reports/current");
    expect(legacyExportRef(db, "user_a", "case_x").path).toBe("users/user_a/watsonExports/case_x");
  });

  test("requires a case", async () => {
    const db = makeDb();
    await expect(createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "" }))
      .rejects.toThrow("case");
  });

  test("requires a paid entitlement", async () => {
    const db = makeDb();
    await expect(createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" }))
      .rejects.toThrow("entitlement");
  });

  test("creates a requested generation under a unique generationId and points the entitlement at it", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const result = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(result.existing).toBe(false);
    expect(result.status).toBe("requested");
    expect(result.generationId).toBeTruthy();
    expect(result.generationId).not.toBe("case_x");
    expect(result.record.generationId).toBe(result.generationId);
    expect(result.record).toMatchObject({
      type: "watson_report_generation",
      status: "requested",
      userId: "user_a",
      projectId: "proj_p",
      caseId: "case_x",
      source: "frontend",
      schemaVersion: 1
    });
    expect(result.record.entitlementPath).toBe("users/user_a/watsonReports/case_x");
    const record = db._refs.get(`users/user_a/watsonReportGenerations/${result.generationId}`)._node.data;
    expect(record).toBeTruthy();
    const entitlement = db._refs.get("users/user_a/watsonReports/case_x")._node.data;
    expect(entitlement.latestGenerationId).toBe(result.generationId);
  });

  test("same-run duplicate submission is idempotent when the latest run is active", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const first = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    makeRef(db, `users/user_a/watsonReportGenerations/${first.generationId}`)._node.data = { ...first.record, status: "generating" };
    const second = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(second.existing).toBe(true);
    expect(second.generationId).toBe(first.generationId);
    expect(second.status).toBe("generating");
    expect(db._refs.get(`users/user_a/watsonReportGenerations/${first.generationId}`)._node.data.status).toBe("generating");
  });

  test("intentional new run is NOT blocked by the old complete state and gets a new generationId", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const first = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    makeRef(db, `users/user_a/watsonReportGenerations/${first.generationId}`)._node.data = {
      ...first.record, status: "complete", completedAt: "t1", reportPath: `users/user_a/watsonReports/case_x/reports/${first.generationId}`
    };
    const second = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(second.existing).toBe(false);
    expect(second.generationId).not.toBe(first.generationId);
    // Report #1's generation record is untouched.
    expect(db._refs.get(`users/user_a/watsonReportGenerations/${first.generationId}`)._node.data.status).toBe("complete");
    const entitlement = db._refs.get("users/user_a/watsonReports/case_x")._node.data;
    expect(entitlement.latestGenerationId).toBe(second.generationId);
  });

  test("active run prevents accidental concurrent creation even across retries", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const first = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    makeRef(db, `users/user_a/watsonReportGenerations/${first.generationId}`)._node.data = { ...first.record, status: "writing_export" };
    const dup = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(dup.existing).toBe(true);
    expect(dup.generationId).toBe(first.generationId);
  });

  test("legacy case-keyed generation doc blocks an active legacy run but never blocks a new run after complete", async () => {
    const db = makeDb();
    paidEntitlement(db);
    makeRef(db, "users/user_a/watsonReportGenerations/case_x")._node.data = { status: "generating" };
    const active = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(active.existing).toBe(true);
    expect(active.generationId).toBe("case_x");

    db._refs.get("users/user_a/watsonReportGenerations/case_x")._node.data = { status: "complete", completedAt: "t0" };
    const fresh = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(fresh.existing).toBe(false);
    expect(fresh.generationId).not.toBe("case_x");
    // Legacy singleton doc is preserved, not overwritten by the new run.
    expect(db._refs.get("users/user_a/watsonReportGenerations/case_x")._node.data.status).toBe("complete");
  });

  test("generationStatus reports requested/generating as active (legacy-compatible)", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/case_x")._node.data = { status: "requested" };
    await expect(generationStatus({ db, uid: "user_a", caseId: "case_x" })).resolves.toEqual(expect.objectContaining({
      type: "watson_report_generation",
      caseId: "case_x",
      status: "requested",
      generating: true,
      complete: false,
      failed: false
    }));
  });

  test("generationStatus reports none when absent", async () => {
    const db = makeDb();
    await expect(generationStatus({ db, uid: "user_a", caseId: "case_x" })).resolves.toEqual(expect.objectContaining({
      status: "none",
      generating: false,
      complete: false,
      failed: false
    }));
  });

  test("hasIndexedEvidence is true only when evidence exists", () => {
    expect(hasIndexedEvidence(null)).toBe(false);
    expect(hasIndexedEvidence({ evidenceCounts: { artifacts: 0, sources: 0, timelineEvents: 0, recoveryArtifacts: 0 } })).toBe(false);
    expect(hasIndexedEvidence({ evidenceCounts: { artifacts: 3, sources: 0, timelineEvents: 0, recoveryArtifacts: 0 } })).toBe(true);
    expect(hasIndexedEvidence({ evidenceCounts: { artifacts: 0, sources: 0, timelineEvents: 5, recoveryArtifacts: 0 } })).toBe(true);
  });

  test("buildWatsonPrompt includes evidence and grounding rules", () => {
    const prompt = buildWatsonPrompt({
      caseId: "case_x",
      projectId: "proj_p",
      evidence: {
        evidenceCounts: { artifacts: 1, sources: 0, timelineEvents: 0, recoveryArtifacts: 0 },
        artifactSummaries: [{ artifactId: "a1", fileName: "f.txt", evidenceClass: "Primary", provider: "file_upload", contentPreview: "hello" }],
        sourceSummaries: [],
        timelineSummaries: []
      }
    });
    expect(prompt).toContain("WATSON Premium Report");
    expect(prompt).toContain("Do not invent facts");
    expect(prompt).toContain("artifact a1");
    expect(prompt).toContain("Evidence-supported findings");
  });

  test("buildReportSections parses the structured report", () => {
    const text = [
      "## WATSON Premium Report",
      "WATSON deep report for case_x.",
      "## Case",
      "case_x",
      "## Evidence reviewed",
      "The indexed evidence shows 3 artifacts.",
      "## Key observations",
      "Observed artifact timestamps.",
      "## Evidence-supported findings",
      "No supported conclusion can be made from the indexed evidence alone."
    ].join("\n");
    const sections = buildReportSections(text);
    const headings = sections.map((s) => s.heading);
    expect(headings).toContain("Evidence reviewed");
    const review = sections.find((s) => s.heading === "Evidence reviewed");
    expect(review.body).toContain("3 artifacts");
  });

  test("claimGeneration only claims a requested generation once", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "requested", attemptCount: 0 };
    const lease = new Date(Date.now() + 120000);
    const first = await claimGeneration({ db, uid: "user_a", generationId: "gen_1", owner: "worker", leaseExpiresAt: lease });
    expect(first.claimed).toBe(true);
    const second = await claimGeneration({ db, uid: "user_a", generationId: "gen_1", owner: "worker2", leaseExpiresAt: lease });
    expect(second.claimed).toBe(false);
    expect(["in_progress", "generating"]).toContain(second.reason);
  });

  test("claimGeneration skips non-requested records", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "complete" };
    const lease = new Date(Date.now() + 120000);
    const result = await claimGeneration({ db, uid: "user_a", generationId: "gen_1", owner: "worker", leaseExpiresAt: lease });
    expect(result.claimed).toBe(false);
    expect(result.reason).toBe("complete");
  });

  test("failGeneration writes a safe failed state on the run's own record", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "generating" };
    const result = await failGeneration({ db, uid: "user_a", generationId: "gen_1", code: FAILURE_MODEL_NOT_CONFIGURED, message: "no key" });
    expect(result).toEqual({ failed: true, code: FAILURE_MODEL_NOT_CONFIGURED });
    const record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.status).toBe("failed");
    expect(record.failureCode).toBe(FAILURE_MODEL_NOT_CONFIGURED);
    expect(record.failedAt).toBeDefined();
    expect(record.updatedAt).toBeDefined();
  });

  test("markQueued transitions only a requested generation to queued", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "requested" };
    const result = await markQueued({ db, uid: "user_a", generationId: "gen_1" });
    expect(result.queued).toBe(true);
    const record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.status).toBe("queued");
    expect(record.queuedAt).toBeDefined();
    expect(record.updatedAt).toBeDefined();

    const again = await markQueued({ db, uid: "user_a", generationId: "gen_1" });
    expect(again.queued).toBe(false);
    expect(again.reason).toBe("queued");
  });

  test("claimGeneration accepts queued and writes startedAt on first claim", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "queued", attemptCount: 0 };
    const first = await claimGeneration({ db, uid: "user_a", generationId: "gen_1", owner: "worker", leaseExpiresAt: new Date(Date.now() - 60000) });
    expect(first.claimed).toBe(true);
    let record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.status).toBe("generating");
    expect(record.startedAt).toBeDefined();
    expect(record.attemptCount).toBe(1);

    const reclaim = await claimGeneration({ db, uid: "user_a", generationId: "gen_1", owner: "worker2", leaseExpiresAt: new Date(Date.now() + 60000) });
    expect(reclaim.claimed).toBe(true);
    record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.startedAt).toBeDefined();
  });

  test("markWritingExport transitions generating to writing_export on the run's own record", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "generating" };
    const result = await markWritingExport({ db, uid: "user_a", generationId: "gen_1" });
    expect(result.writingExport).toBe(true);
    const record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.status).toBe("writing_export");
    expect(record.updatedAt).toBeDefined();
  });

  test("completeGeneration writes report #1 at reports/{generationId}, export at watsonExports/{generationId}, updates pointer", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const gen = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    const result = await completeGeneration({
      db, uid: "user_a", projectId: "proj_p", caseId: "case_x",
      generationId: gen.generationId, evidence: sampleEvidence(), report: sampleReport(), generationRecord: {}
    });
    expect(result.reportPath).toBe(`users/user_a/watsonReports/case_x/reports/${gen.generationId}`);
    const reportDoc = db._refs.get(`users/user_a/watsonReports/case_x/reports/${gen.generationId}`)._node.data;
    expect(reportDoc.status).toBe("complete");
    expect(reportDoc.generationId).toBe(gen.generationId);
    expect(reportDoc.caseId).toBe("case_x");
    expect(reportDoc.completedAt).toBeDefined();
    expect(reportDoc.evidenceCounts.artifacts).toBe(2);
    expect(reportDoc.citations).toEqual([
      { artifactId: "art_a", fileName: "first.txt" },
      { artifactId: "art_b", fileName: "second.txt" }
    ]);
    const exportDoc = db._refs.get(`users/user_a/watsonExports/${gen.generationId}`)._node.data;
    expect(exportDoc.status).toBe("ready");
    expect(exportDoc.generationId).toBe(gen.generationId);
    expect(exportDoc.reportPath).toBe(result.reportPath);
    const genDoc = db._refs.get(`users/user_a/watsonReportGenerations/${gen.generationId}`)._node.data;
    expect(genDoc.status).toBe("complete");
    expect(genDoc.reportPath).toBe(result.reportPath);
    expect(genDoc.completedAt).toBeDefined();
    const entitlement = db._refs.get("users/user_a/watsonReports/case_x")._node.data;
    expect(entitlement.latestReportId).toBe(gen.generationId);
  });

  test("Report #1 survives Report #2: independent docs, paths, timestamps, citations", async () => {
    const db = makeDb();
    paidEntitlement(db);
    const gen1 = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    await completeGeneration({
      db, uid: "user_a", projectId: "proj_p", caseId: "case_x",
      generationId: gen1.generationId, evidence: sampleEvidence(), report: sampleReport(), generationRecord: {}
    });
    const gen2 = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    expect(gen2.generationId).not.toBe(gen1.generationId);
    await completeGeneration({
      db, uid: "user_a", projectId: "proj_p", caseId: "case_x",
      generationId: gen2.generationId,
      evidence: sampleEvidence(),
      report: { summary: "Second report content.", sections: [{ heading: "Key observations", body: "Run #2." }] },
      generationRecord: {}
    });

    const report1 = db._refs.get(`users/user_a/watsonReports/case_x/reports/${gen1.generationId}`)._node.data;
    const report2 = db._refs.get(`users/user_a/watsonReports/case_x/reports/${gen2.generationId}`)._node.data;
    expect(report1).toBeTruthy();
    expect(report2).toBeTruthy();
    expect(report1.generationId).toBe(gen1.generationId);
    expect(report2.generationId).toBe(gen2.generationId);
    // Report #1's content, citations, and timestamps are unchanged by run #2.
    expect(report1.summary).toBe("The indexed evidence shows two artifacts.");
    expect(report1.citations).toEqual([
      { artifactId: "art_a", fileName: "first.txt" },
      { artifactId: "art_b", fileName: "second.txt" }
    ]);
    expect(report2.summary).toBe("Second report content.");

    const export1 = db._refs.get(`users/user_a/watsonExports/${gen1.generationId}`)._node.data;
    const export2 = db._refs.get(`users/user_a/watsonExports/${gen2.generationId}`)._node.data;
    expect(export1.reportPath).toBe(`users/user_a/watsonReports/case_x/reports/${gen1.generationId}`);
    expect(export2.reportPath).toBe(`users/user_a/watsonReports/case_x/reports/${gen2.generationId}`);
    expect(export1.generationId).toBe(gen1.generationId);
    expect(export2.generationId).toBe(gen2.generationId);

    const genDoc1 = db._refs.get(`users/user_a/watsonReportGenerations/${gen1.generationId}`)._node.data;
    expect(genDoc1.status).toBe("complete");
    expect(genDoc1.reportPath).toBe(`users/user_a/watsonReports/case_x/reports/${gen1.generationId}`);
    const entitlement = db._refs.get("users/user_a/watsonReports/case_x")._node.data;
    expect(entitlement.latestReportId).toBe(gen2.generationId);
  });

  test("new run never touches legacy singleton report/export/generation docs", async () => {
    const db = makeDb();
    paidEntitlement(db);
    // Legacy completed state from the pre-append-only era.
    makeRef(db, "users/user_a/watsonReportGenerations/case_x")._node.data = { status: "complete", completedAt: "legacy" };
    makeRef(db, "users/user_a/watsonReports/case_x/reports/current")._node.data = {
      type: "watson_premium_report", status: "complete", caseId: "case_x", summary: "Original legacy report."
    };
    makeRef(db, "users/user_a/watsonExports/case_x")._node.data = {
      type: "watson_report", status: "ready", caseId: "case_x",
      reportPath: "users/user_a/watsonReports/case_x/reports/current"
    };
    const gen = await createGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x" });
    await completeGeneration({
      db, uid: "user_a", projectId: "proj_p", caseId: "case_x",
      generationId: gen.generationId, evidence: sampleEvidence(), report: sampleReport(), generationRecord: {}
    });
    expect(db._refs.get("users/user_a/watsonReports/case_x/reports/current")._node.data.summary).toBe("Original legacy report.");
    expect(db._refs.get("users/user_a/watsonExports/case_x")._node.data.reportPath).toBe("users/user_a/watsonReports/case_x/reports/current");
    expect(db._refs.get("users/user_a/watsonReportGenerations/case_x")._node.data.status).toBe("complete");
    expect(db._refs.get("users/user_a/watsonReportGenerations/case_x")._node.data.completedAt).toBe("legacy");
  });

  test("processGenerationRequest fails safely when entitlement is missing", async () => {
    const db = makeDb();
    makeRef(db, "users/user_a/watsonReportGenerations/gen_1")._node.data = { status: "requested", projectId: "proj_p", caseId: "case_x" };
    const result = await processGenerationRequest({ db, uid: "user_a", projectId: "proj_p", caseId: "case_x", generationId: "gen_1" });
    expect(result).toEqual({ failed: true, code: FAILURE_ENTITLEMENT_REQUIRED });
    const record = db._refs.get("users/user_a/watsonReportGenerations/gen_1")._node.data;
    expect(record.status).toBe("failed");
    expect(record.failureCode).toBe(FAILURE_ENTITLEMENT_REQUIRED);
  });
});
