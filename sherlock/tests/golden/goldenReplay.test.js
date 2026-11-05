/**
 * Deterministic Investigation Replay Certification
 *
 * Runs the full production SHERLOCK pipeline twice with a complete
 * runtime reset between executions.  Compares every normalized output
 * section — artifacts, timeline, evidence graph, claims, findings,
 * citations, synthesis, export manifest — and reports any difference.
 *
 * Constitutional principle: every investigation must be reproducible.
 * Identical evidence must produce identical investigative results.
 */

"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

// ─── Resolve paths ──────────────────────────────────────────────
const ROOT = path.resolve(__dirname, "..", "..");
const GOLDEN_DIR = path.join(ROOT, "test-data", "golden-investigation");
const EVIDENCE_DIR = path.join(GOLDEN_DIR, "evidence");

// ─── Mock state ─────────────────────────────────────────────────
const mockGoldenState = { docs: {}, findings: [], claims: [], planId: "golden-plan-001" };
const mockMakeKey = (...parts) => parts.join("\x00").replace(/\x00+/g, "\x00");

function resetGoldenState() {
  mockGoldenState.docs = {};
  mockGoldenState.findings = [];
  mockGoldenState.claims = [];
}

// ─── Fixtures ───────────────────────────────────────────────────
const GOLDEN_INVESTIGATION_ID = "golden-inv-048";
const GOLDEN_PLAN_ID = "golden-plan-001";
const GOLDEN_UID = "golden-test-user";
const GOLDEN_PROJECT_ID = "golden-test-project";
const GOLDEN_CASE_ID = "golden-001";

// ─── Factory function (fully hoisted) ───────────────────────────
function mockBuildFsStub() {
  const filters = [];
  const stub = () => stub;
  stub.collection = jest.fn(() => stub);
  stub.doc = jest.fn((id) => {
    const parent = stub._parentKey
      ? mockMakeKey(stub._parentKey, stub._name || "")
      : (stub._name || "root");
    const key = mockMakeKey(parent, id || "_auto");
    if (!mockGoldenState.docs[key]) {
      mockGoldenState.docs[key] = {
        exists: false, _data: null,
        set: jest.fn().mockImplementation((val) => {
          mockGoldenState.docs[key]._data = JSON.parse(JSON.stringify(val));
          mockGoldenState.docs[key].exists = true;
        }),
        update: jest.fn().mockImplementation((val) => {
          mockGoldenState.docs[key]._data = { ...(mockGoldenState.docs[key]._data || {}), ...JSON.parse(JSON.stringify(val)) };
          mockGoldenState.docs[key].exists = true;
        }),
        get: jest.fn().mockImplementation(() => {
          const d = mockGoldenState.docs[key];
          return Promise.resolve(d && d.exists
            ? { exists: true, data: () => ({ ...d._data }), id: d._data?.id || id }
            : { exists: false, data: () => null });
        }),
        delete: jest.fn().mockResolvedValue(undefined),
      };
    }
    const d = mockGoldenState.docs[key];
    return {
      get: d.get, set: d.set, update: d.update, delete: d.delete, id,
      collection: jest.fn((sub) => {
        const child = mockBuildFsStub();
        child._name = sub;
        child._parentKey = key;
        return child;
      }),
    };
  });
  stub.where = jest.fn((field, op, val) => {
    filters.push({ field, op, val });
    const qStub = mockBuildFsStub();
    qStub._filters = filters;
    qStub._collectionName = stub._name;
    qStub.where = jest.fn((f, o, v) => { filters.push({ field: f, op: o, val: v }); return qStub; });
    qStub.orderBy = jest.fn(() => qStub);
    qStub.limit = jest.fn(() => qStub);
    qStub.get = jest.fn().mockImplementation(() => {
      const prefix = mockMakeKey(stub._parentKey || "", stub._name || "");
      const docs = Object.entries(mockGoldenState.docs)
        .filter(([k]) => {
          if (!k.startsWith(prefix)) return false;
          const rest = k.slice(prefix.length);
          return rest.startsWith("\x00") && rest.indexOf("\x00", 1) === -1;
        })
        .map(([, v]) => ({ exists: v.exists, data: () => ({ ...v._data }), id: v._data?.id || "doc" }));
      return Promise.resolve({ docs, size: docs.length, empty: docs.length === 0, forEach: (fn) => docs.forEach(fn) });
    });
    return qStub;
  });
  stub.orderBy = jest.fn(() => { const s = mockBuildFsStub(); s._name = stub._name; s._parentKey = stub._parentKey; return s; });
  stub.limit = jest.fn(() => { const s = mockBuildFsStub(); s._name = stub._name; s._parentKey = stub._parentKey; return s; });
  stub.get = jest.fn().mockImplementation(() => {
    const prefix = mockMakeKey(stub._parentKey || "", stub._name || "");
    const docs = Object.entries(mockGoldenState.docs)
      .filter(([k]) => {
        if (!k.startsWith(prefix)) return false;
        const rest = k.slice(prefix.length);
        return rest.startsWith("\x00") && rest.indexOf("\x00", 1) === -1;
      })
      .map(([, v]) => ({ exists: v.exists, data: () => ({ ...v._data }), id: v._data?.id || "doc" }));
    return Promise.resolve({ docs, size: docs.length, empty: docs.length === 0, forEach: (fn) => docs.forEach(fn) });
  });
  stub.runTransaction = jest.fn((fn) => {
    const tx = {
      get: async (ref) => ref.get(),
      update: async (ref, data) => ref.update(data),
      set: async (ref, data) => ref.set(data),
    };
    return fn(tx);
  });
  stub.batch = jest.fn(() => ({
    set: jest.fn(), update: jest.fn(), delete: jest.fn(), commit: jest.fn().mockResolvedValue(undefined),
  }));
  stub.getAll = jest.fn(async (...refs) => Promise.all(refs.map((r) => r.get())));
  return stub;
}

// ─── Mock external modules ──────────────────────────────────────
jest.mock("firebase-admin/firestore", () => {
  const fsStub = mockBuildFsStub();
  return {
    getFirestore: jest.fn(() => fsStub),
    FieldValue: { serverTimestamp: () => ({ _isServerTimestamp: true }) },
    Timestamp: {
      now: () => ({ toDate: () => new Date("2026-06-01T00:00:00Z"), toMillis: () => 1767225600000 }),
      fromDate: (d) => ({ toDate: () => d, toMillis: () => d.getTime() }),
    },
  };
});

jest.mock("firebase-functions", () => ({
  logger: { info: jest.fn(), warn: jest.fn(), error: jest.fn() },
}));

jest.mock("../../functions/modelRouter", () => ({
  resolve: jest.fn(() => ({
    strategy: "use_cache_or_fallback",
    provider: "test",
    model: "test-model",
    capability: "balanced",
    maxTokens: 1024,
  })),
}));

jest.mock("../../functions/modelExecutor", () => ({
  generate: jest.fn(() => Promise.resolve(JSON.stringify({
    conclusion: "The investigation confirms that all Sprint 12 deliverables were completed and delivered.",
    summary: "Analysis of evidence items demonstrates that Alex Chen fulfilled all obligations.",
    keyFindings: [
      "Email thread confirms delivery notification and acknowledgment",
      "Completion report lists all deliverables as verified",
      "Meeting notes document the agreed scope and timeline",
    ],
    contradictions: [],
    evidenceQuality: "Strong",
    recommendations: [
      "Approve the Sprint 12 milestone payment",
      "Document the deployment guide availability for future reference",
    ],
    sectionConfidence: {
      evidence: { classification: "Confirmed", rationale: "Multiple corroborating sources" },
      timeline: { classification: "Supported", rationale: "Evidence supports the timeline" },
    },
  }))),
}));

jest.mock("../../functions/intelligenceEngine", () => ({
  getDomainConfidence: jest.fn(() => Promise.resolve({
    domains: {
      evidence: { score: 0.93, evidenceCount: 6, contradictionCount: 0 },
      timeline: { score: 0.90, evidenceCount: 4, contradictionCount: 0 },
      overall: { score: 0.91, evidenceCount: 6, contradictionCount: 0 },
    },
  })),
  initializeDomainConfidence: jest.fn(() => ({
    overall: { score: 0, evidenceCount: 0, contradictionCount: 0 },
  })),
}));

jest.mock("../../functions/evidenceWeighting", () => ({
  getEvidenceWeights: jest.fn(() => Promise.resolve({})),
  computeAggregateEvidenceQuality: jest.fn(() => Promise.resolve({
    average: 0.91, count: 6,
    distribution: { strong: 5, moderate: 1, weak: 0 },
  })),
}));

jest.mock("../../functions/informationGapDetector", () => ({
  getInformationGaps: jest.fn(() => Promise.resolve([])),
  getGapSummary: jest.fn(() => Promise.resolve({
    total: 0, bySeverity: { high: 0, medium: 0, low: 0 }, byType: {},
  })),
}));

jest.mock("../../functions/specialistRecommendations", () => ({
  getActiveRecommendations: jest.fn(() => Promise.resolve([])),
}));

jest.mock("../../functions/investigationGraph", () => ({
  getNode: jest.fn(() => Promise.resolve(null)),
  addNode: jest.fn(() => Promise.resolve({})),
  addEdge: jest.fn(() => Promise.resolve({})),
}));

jest.mock("../../functions/telemetryMirror", () => ({
  mirrorTelemetry: jest.fn(),
  ensureContext: jest.fn(),
  ensureInvestigationDoc: jest.fn(),
  assertInvestigationOwner: jest.fn(() => Promise.resolve({
    userId: GOLDEN_UID, projectId: GOLDEN_PROJECT_ID,
  })),
  getInvestigationContext: jest.fn(() => Promise.resolve({
    userId: GOLDEN_UID, projectId: GOLDEN_PROJECT_ID,
  })),
}));

// ─── Import production modules ──────────────────────────────────
const { classifyFile } = require("../../functions/ingestion/fileClassifier");
const { computeContentChecksum } = require("../../functions/ingestion/artifactIdentity");
const claimEngine = require("../../functions/claimEngine");
const sherlockSynthesis = require("../../functions/sherlockSynthesis");

// ─── Helpers ────────────────────────────────────────────────────

function readEvidenceFiles() {
  const files = [];
  for (const entry of fs.readdirSync(EVIDENCE_DIR, { withFileTypes: true })) {
    if (entry.isFile()) {
      const fullPath = path.join(EVIDENCE_DIR, entry.name);
      const buffer = fs.readFileSync(fullPath);
      files.push({
        fileName: entry.name,
        extension: path.extname(entry.name).toLowerCase(),
        mimeType: guessMime(entry.name),
        sizeBytes: buffer.length,
        buffer,
        content: entry.name.endsWith(".png") ? null : buffer.toString("utf-8"),
      });
    }
  }
  return files.sort((a, b) => a.fileName.localeCompare(b.fileName));
}

function guessMime(fileName) {
  const ext = path.extname(fileName).toLowerCase();
  const map = {
    ".txt": "text/plain", ".png": "image/png", ".jpg": "image/jpeg",
    ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".eml": "message/rfc822", ".html": "text/html", ".json": "application/json",
  };
  return map[ext] || "application/octet-stream";
}

// ─── Normalization ──────────────────────────────────────────────

const REPLAY_VOLATILE = new Set([
  // Temporal
  "createdAt", "updatedAt", "ts", "timestamp", "lastModified",
  // Identity
  "id", "_id", "docId", "synthesisId", "investigationId", "planId",
  "claimId", "revision", "revisionCount", "currentRevision",
  "uid", "userId", "ownerId", "projectId", "caseId",
  // Runtime
  "runtime", "duration", "sequence", "eventId", "telemetryId",
  "version", "checksum", "hash",
  // Mock artifacts
  "_isServerTimestamp", "_baseline_version",
  // Cache / buffers
  "cacheKey", "cacheTtl", "bufferRef",
]);

const REPLAY_SECTIONS = [
  "artifacts", "timeline", "evidenceGraph", "claims",
  "findings", "citations", "synthesis", "exportManifest",
];

function normalize(obj) {
  return JSON.parse(JSON.stringify(stripKeys(obj, REPLAY_VOLATILE)));
}

function stripKeys(obj, keys) {
  if (Array.isArray(obj)) return obj.map((v) => stripKeys(v, keys));
  if (obj && typeof obj === "object" && !Buffer.isBuffer(obj)) {
    const cleaned = {};
    for (const [k, v] of Object.entries(obj)) {
      if (keys.has(k)) continue;
      if (k === "_isServerTimestamp") continue;
      cleaned[k] = stripKeys(v, keys);
    }
    return Object.keys(cleaned).length ? cleaned : undefined;
  }
  return obj;
}

function deepDiff(actual, expected, path_ = "") {
  const diffs = [];
  if (actual === expected) return diffs;
  if (actual == null || expected == null) {
    diffs.push({ path: path_, reason: "null mismatch", actual, expected });
    return diffs;
  }
  if (typeof actual !== typeof expected) {
    diffs.push({ path: path_, reason: "type mismatch", at: typeof actual, ex: typeof expected });
    return diffs;
  }
  if (typeof actual !== "object") {
    if (actual !== expected) diffs.push({ path: path_, reason: "value", actual, expected });
    return diffs;
  }
  if (Array.isArray(actual) && Array.isArray(expected)) {
    if (actual.length !== expected.length)
      diffs.push({ path: `${path_}.length`, reason: "length", actual: actual.length, expected: expected.length });
    const maxLen = Math.max(actual.length, expected.length);
    for (let i = 0; i < maxLen; i++) {
      if (i >= actual.length) diffs.push({ path: `${path_}[${i}]`, reason: "missing", expected: expected[i] });
      else if (i >= expected.length) diffs.push({ path: `${path_}[${i}]`, reason: "extra", actual: actual[i] });
      else diffs.push(...deepDiff(actual[i], expected[i], `${path_}[${i}]`));
    }
    return diffs;
  }
  const allKeys = new Set([...Object.keys(actual), ...Object.keys(expected)]);
  for (const k of allKeys) {
    if (!(k in actual)) diffs.push({ path: `${path_}.${k}`, reason: "missing key", expected: expected[k] });
    else if (!(k in expected)) diffs.push({ path: `${path_}.${k}`, reason: "extra key", actual: actual[k] });
    else diffs.push(...deepDiff(actual[k], expected[k], `${path_}.${k}`));
  }
  return diffs;
}

// ─── Seed ───────────────────────────────────────────────────────

async function seedInvestigation(evidenceFiles) {
  const { getFirestore } = require("firebase-admin/firestore");
  const db = getFirestore();

  await db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID).set({
    investigationId: GOLDEN_INVESTIGATION_ID,
    caseId: GOLDEN_CASE_ID,
    userId: GOLDEN_UID,
    projectId: GOLDEN_PROJECT_ID,
    status: "active",
    progressivePhase: "queued",
    title: "Golden Investigation — Project Delivery Verification",
  });

  for (const f of evidenceFiles) {
    await db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID)
      .collection("evidence").doc(f.fileName).set({
        fileName: f.fileName,
        mimeType: f.mimeType,
        extension: f.extension,
        sizeBytes: f.sizeBytes,
        evidenceClass: f.fileName === "photo.png" ? "visual" : "document",
        extractedContent: f.content,
      });
  }

  await db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID)
    .collection("plans").doc(mockGoldenState.planId).set({
      planId: mockGoldenState.planId,
      investigationId: GOLDEN_INVESTIGATION_ID,
      status: "approved",
      intent: "Verify Sprint 12 delivery completion",
    });

  const findings = [
    { id: "finding-smith-1", agent: "smith", summary: "All deliverables verified against SOW requirements", confidence: 0.92, evidenceIds: ["email.txt", "report-digest.txt", "meeting-notes.txt"] },
    { id: "finding-smith-2", agent: "smith", summary: "Deployment guide timestamp confirms delivery before review", confidence: 0.95, evidenceIds: ["report-digest.txt"] },
    { id: "finding-smith-3", agent: "smith", summary: "Evidence integrity confirmed, no corruption detected", confidence: 0.88, evidenceIds: evidenceFiles.map((f) => f.fileName).sort() },
    { id: "finding-wiggins-1", agent: "evidence_association_specialist", summary: "Email thread establishes communication chain between contractor and reviewer", confidence: 0.90, evidenceIds: ["email.txt"] },
    { id: "finding-wiggins-2", agent: "evidence_association_specialist", summary: "Meeting notes document agreed scope and timeline for Sprint 12", confidence: 0.93, evidenceIds: ["meeting-notes.txt"] },
    { id: "finding-wiggins-3", agent: "evidence_association_specialist", summary: "Invoice and completion report align on milestone delivery date", confidence: 0.87, evidenceIds: ["invoice-reference.txt", "report-digest.txt"] },
    { id: "finding-watson-1", agent: "watson", summary: "Timeline reconstruction shows delivery was completed before review date", confidence: 0.89, evidenceIds: ["report-digest.txt", "email.txt"] },
    { id: "finding-watson-2", agent: "watson", summary: "SOW requirements were fully addressed in deliverables", confidence: 0.91, evidenceIds: ["meeting-notes.txt", "report-digest.txt"] },
  ];

  for (const f of findings) {
    mockGoldenState.findings.push(f);
    await db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID)
      .collection("findings").doc(f.id).set(f);
  }

  await db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID)
    .collection("decisions").doc("decision-1").set({
      agent: "smith", decision: "ACCEPT_EVIDENCE", confidence: 0.95,
    });
}

// ─── Output capture ─────────────────────────────────────────────

async function captureSection(name, extractFn) {
  try {
    const data = await extractFn();
    return { name, data, ok: true };
  } catch (err) {
    return { name, data: null, ok: false, error: err.message };
  }
}

async function captureAllOutputs() {
  const { getFirestore } = require("firebase-admin/firestore");
  const db = getFirestore();
  const invRef = db.collection("investigations").doc(GOLDEN_INVESTIGATION_ID);

  const results = await Promise.all([

    captureSection("artifacts", async () => {
      const files = readEvidenceFiles();
      return files.map((f) => ({
        fileName: f.fileName,
        extension: f.extension,
        mimeType: f.mimeType,
        sizeBytes: f.sizeBytes,
        checksum: computeContentChecksum(f),
        classification: classifyFile({ fileName: f.fileName, extension: f.extension, mimeType: f.mimeType }),
      }));
    }),

    captureSection("timeline", async () => {
      const snap = await invRef.collection("timeline").orderBy("timestamp", "asc").get();
      return snap.docs.map((d) => d.data());
    }),

    captureSection("evidenceGraph", async () => {
      const snap = await invRef.collection("graph").get();
      return snap.docs.map((d) => d.data());
    }),

    captureSection("claims", async () => {
      return claimEngine.getClaims(GOLDEN_INVESTIGATION_ID);
    }),

    captureSection("findings", async () => {
      const snap = await invRef.collection("findings").get();
      return snap.docs.map((d) => d.data());
    }),

    captureSection("citations", async () => {
      const snap = await invRef.collection("citations").get();
      return snap.docs.map((d) => d.data());
    }),

    captureSection("synthesis", async () => {
      return sherlockSynthesis.synthesize(GOLDEN_INVESTIGATION_ID, mockGoldenState.planId);
    }),

    captureSection("exportManifest", async () => {
      const snap = await invRef.collection("exports").get();
      return snap.docs.map((d) => d.data());
    }),

  ]);

  const outputs = {};
  for (const r of results) {
    outputs[r.name] = r;
  }
  return outputs;
}

// ─── Runtime reset ──────────────────────────────────────────────

function resetRuntime() {
  resetGoldenState();
  jest.clearAllMocks();
  mockGoldenState.claims = [];
}

// ─── Tests ──────────────────────────────────────────────────────

describe("Replay Certification", () => {
  let output1 = null;
  let output2 = null;
  let allDiffs = [];
  let resetStateDocs = null;

  beforeAll(async () => {
    // ── Run 1 ──
    let files = readEvidenceFiles();
    await seedInvestigation(files);
    await claimEngine.generateClaimsFromFindings(GOLDEN_INVESTIGATION_ID, mockGoldenState.findings);
    output1 = await captureAllOutputs();

    // ── Reset ──
    resetRuntime();
    resetStateDocs = { docCount: Object.keys(mockGoldenState.docs).length, findingsCount: mockGoldenState.findings.length };

    // ── Run 2 ──
    files = readEvidenceFiles();
    await seedInvestigation(files);
    await claimEngine.generateClaimsFromFindings(GOLDEN_INVESTIGATION_ID, mockGoldenState.findings);
    output2 = await captureAllOutputs();

    // ── Compare each section ──
    for (const section of REPLAY_SECTIONS) {
      const cap1 = output1[section];
      const cap2 = output2[section];
      if (!cap1.ok || !cap2.ok) {
        allDiffs.push({ section, reason: "capture failure", error: cap1.error || cap2.error });
        continue;
      }
      const n1 = normalize(cap1.data);
      const n2 = normalize(cap2.data);
      const diffs = deepDiff(n1, n2, section);
      allDiffs.push(...diffs);
    }
  });

  test("replay run 1 complete", () => {
    expect(output1).not.toBeNull();
    for (const section of REPLAY_SECTIONS) {
      expect(output1[section].ok).toBe(true);
    }
  });

  test("runtime reset", () => {
    expect(resetStateDocs.docCount).toBe(0);
    expect(resetStateDocs.findingsCount).toBe(0);
  });

  test("replay run 2 complete", () => {
    expect(output2).not.toBeNull();
    for (const section of REPLAY_SECTIONS) {
      expect(output2[section].ok).toBe(true);
    }
  });

  test("artifact inventory identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("artifacts"));
    const sectionDiffs = diffs.filter((d) => d.path !== "artifacts" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Artifact replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  test("timeline identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("timeline"));
    const sectionDiffs = diffs.filter((d) => d.path !== "timeline" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Timeline replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  test("evidence graph identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("evidenceGraph"));
    const sectionDiffs = diffs.filter((d) => d.path !== "evidenceGraph" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Evidence graph replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  test("claims identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("claims"));
    const sectionDiffs = diffs.filter((d) => d.path !== "claims" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Claims replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  test("synthesis identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("synthesis"));
    const sectionDiffs = diffs.filter((d) => d.path !== "synthesis" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Synthesis replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  test("export manifest identical", () => {
    const diffs = allDiffs.filter((d) => d.path && d.path.startsWith("exportManifest"));
    const sectionDiffs = diffs.filter((d) => d.path !== "exportManifest" || d.path.split(".").length > 1);
    if (sectionDiffs.length > 0) {
      console.log("\n  Export manifest replay differences:");
      for (const d of sectionDiffs.slice(0, 10)) {
        console.log(`    ${d.path}: ${d.reason}`);
      }
    }
    expect(sectionDiffs).toHaveLength(0);
  });

  // ─── No-duplicate tests ──────────────────────────────────────

  test("replay does not duplicate claims", () => {
    const c1 = output1.claims.ok ? normalize(output1.claims.data) : [];
    const c2 = output2.claims.ok ? normalize(output2.claims.data) : [];
    expect(Array.isArray(c1)).toBe(true);
    expect(c1.length).toBe(c2.length);
    const statements1 = new Set(c1.map((c) => c.statement));
    const statements2 = new Set(c2.map((c) => c.statement));
    expect(statements1.size).toBe(c1.length);
    expect(statements2.size).toBe(statements1.size);
  });

  test("replay does not duplicate artifacts", () => {
    const a1 = output1.artifacts.ok ? normalize(output1.artifacts.data) : [];
    const a2 = output2.artifacts.ok ? normalize(output2.artifacts.data) : [];
    expect(Array.isArray(a1)).toBe(true);
    expect(a1.length).toBe(a2.length);
    const fileNames1 = new Set(a1.map((a) => a.fileName));
    expect(fileNames1.size).toBe(a1.length);
  });

  test("replay does not duplicate graph edges", () => {
    const g1 = output1.evidenceGraph.ok ? normalize(output1.evidenceGraph.data) : [];
    const g2 = output2.evidenceGraph.ok ? normalize(output2.evidenceGraph.data) : [];
    expect(Array.isArray(g1)).toBe(true);
    expect(g1.length).toBe(g2.length);
  });

  test("replay does not duplicate timeline events", () => {
    const t1 = output1.timeline.ok ? normalize(output1.timeline.data) : [];
    const t2 = output2.timeline.ok ? normalize(output2.timeline.data) : [];
    expect(Array.isArray(t1)).toBe(true);
    expect(t1.length).toBe(t2.length);
  });

  // ─── Zero differences ────────────────────────────────────────

  test("zero replay differences detected", () => {
    if (allDiffs.length > 0) {
      console.log("\nREPLAY CERTIFICATION FAILED");
      for (const d of allDiffs.slice(0, 20)) {
        console.log(`\n  ${d.path}`);
        console.log(`    Expected: ${JSON.stringify(d.expected)}`);
        console.log(`    Actual:   ${JSON.stringify(d.actual)}`);
      }
      console.log(`\n  ${allDiffs.length} replay difference(s) detected.`);
    }
    expect(allDiffs).toHaveLength(0);
  });

  test("deterministic report generation", () => {
    // Both runs produce a synthesis conclusion
    const syn1 = output1.synthesis.ok ? normalize(output1.synthesis.data) : null;
    const syn2 = output2.synthesis.ok ? normalize(output2.synthesis.data) : null;
    expect(syn1).not.toBeNull();
    expect(syn2).not.toBeNull();
    expect(syn1.conclusion).toBe(syn2.conclusion);
    expect(syn1.summary).toBe(syn2.summary);
    expect(syn1.confidence).toBe(syn2.confidence);
  });
});
