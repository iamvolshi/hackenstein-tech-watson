const {
  WORKER_ID,
  SUPPORTED_TASK_TYPES,
  TelemetryBuffer,
  normalizeMergedGroups,
  buildDecisionReasonCodes
} = require("../watsonWorker");

describe("WORKER_ID", () => {
  test("is watson", () => {
    expect(WORKER_ID).toBe("watson");
  });
});

describe("SUPPORTED_TASK_TYPES", () => {
  test("contains 5 required reconstruction types", () => {
    expect(SUPPORTED_TASK_TYPES).toContain("conversation_reconstruction");
    expect(SUPPORTED_TASK_TYPES).toContain("timeline_reconstruction");
    expect(SUPPORTED_TASK_TYPES).toContain("project_reconstruction");
    expect(SUPPORTED_TASK_TYPES).toContain("milestone_reconstruction");
    expect(SUPPORTED_TASK_TYPES).toContain("reconstruction");
    expect(SUPPORTED_TASK_TYPES.length).toBe(5);
  });
});

describe("TelemetryBuffer", () => {
  let buffer;

  beforeEach(() => {
    buffer = new TelemetryBuffer("inv_test", "task_001");
  });

  test("stores entries from emit calls", () => {
    buffer.emit("ASSIGNMENT_RECEIVED");
    buffer.emit("READING_STRUCTURAL_FINDINGS");
    buffer.emit("DETERMINISTIC_RECONSTRUCTION_STARTED");

    expect(buffer.entries).toHaveLength(3);
    expect(buffer.entries[0].code).toBe("ASSIGNMENT_RECEIVED");
    expect(buffer.entries[0].detail).toBeNull();
    expect(buffer.entries[1].code).toBe("READING_STRUCTURAL_FINDINGS");
    expect(buffer.entries[1].detail).toBeNull();
    expect(buffer.entries[2].code).toBe("DETERMINISTIC_RECONSTRUCTION_STARTED");
    expect(buffer.entries[2].detail).toBeNull();
  });

  test("includes detail in emit when provided", () => {
    buffer.emit("WRITING_FINDINGS", "confidence=0.92");
    expect(buffer.entries[0].detail).toBe("confidence=0.92");
  });

  test("includes ISO timestamps on entries", () => {
    buffer.emit("TEST");
    expect(buffer.entries[0].ts).toBeDefined();
    expect(() => new Date(buffer.entries[0].ts)).not.toThrow();
  });

  test("flush() does nothing with no entries", async () => {
    await expect(buffer.flush()).resolves.toBeUndefined();
  });

  test("stores investigationId and taskId", () => {
    expect(buffer.investigationId).toBe("inv_test");
    expect(buffer.taskId).toBe("task_001");
  });

  test("multiple emits have sequential timestamps", () => {
    buffer.emit("FIRST");
    const firstTs = buffer.entries[0].ts;
    buffer.emit("SECOND");
    const secondTs = buffer.entries[1].ts;
    expect(new Date(secondTs).getTime()).toBeGreaterThanOrEqual(new Date(firstTs).getTime());
  });
});

describe("Firestore-safe payload helpers", () => {
  test("normalizes merged evidence groups without direct nested arrays", () => {
    const groups = normalizeMergedGroups([["evidence_b", "evidence_a", "evidence_a"], ["evidence_c"]]);

    expect(groups).toEqual([
      { groupId: "merged_group_1", evidenceIds: ["evidence_a", "evidence_b"] },
      { groupId: "merged_group_2", evidenceIds: ["evidence_c"] }
    ]);
    expect(groups.some(Array.isArray)).toBe(false);
    expect(groups.every((group) => Array.isArray(group.evidenceIds))).toBe(true);
  });

  test("builds reconstruction reason codes without nested arrays", () => {
    const reasonCodes = buildDecisionReasonCodes({
      findings: [{ type: "EVIDENCE_QUALITY_ASSESSED" }],
      chronologicalOrder: [{ evidenceId: "a" }],
      milestones: [{ type: "PROJECT_START" }],
      mergedGroups: [["a", "b"]],
      crossAgentContradictions: [{ type: "STRUCTURAL_ISSUE_WITH_CLEAN_INTEGRITY" }]
    }, "RECONSTRUCTION_COMPLETE");

    expect(reasonCodes).toEqual(expect.arrayContaining([
      "EVIDENCE_QUALITY_ASSESSED",
      "CROSS_AGENT_CONTRADICTION",
      "CHRONOLOGICAL_ORDER",
      "MILESTONE_DETECTED",
      "EVIDENCE_MERGED"
    ]));
    expect(reasonCodes.every((code) => typeof code === "string")).toBe(true);
    expect(reasonCodes.some(Array.isArray)).toBe(false);
  });

  test("includes insufficient-evidence reason without nested arrays", () => {
    const reasonCodes = buildDecisionReasonCodes({
      findings: [],
      chronologicalOrder: [],
      milestones: [],
      mergedGroups: [],
      crossAgentContradictions: []
    }, "INSUFFICIENT_DATA");

    expect(reasonCodes).toEqual(["INSUFFICIENT_EVIDENCE"]);
    expect(reasonCodes.every((code) => typeof code === "string")).toBe(true);
    expect(reasonCodes.some(Array.isArray)).toBe(false);
  });
});

describe("buildChronologicalChains", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("orders evidence by uploadedAt ascending", () => {
    const docs = [
      { evidenceId: "b", uploadedAt: "2026-03-12T00:00:00Z" },
      { evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" },
      { evidenceId: "c", uploadedAt: "2026-04-01T00:00:00Z" }
    ];
    const result = mod.buildChronologicalChains(docs);
    expect(result.map((c) => c.evidenceId)).toEqual(["a", "b", "c"]);
  });

  test("uses lastModified when uploadedAt is absent", () => {
    const docs = [
      { evidenceId: "b", lastModified: "2026-03-12T00:00:00Z" },
      { evidenceId: "a", lastModified: "2026-03-10T00:00:00Z" }
    ];
    const result = mod.buildChronologicalChains(docs);
    expect(result.map((c) => c.evidenceId)).toEqual(["a", "b"]);
  });

  test("prefers uploadedAt over lastModified", () => {
    const docs = [
      { evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z", lastModified: "2026-04-01T00:00:00Z" }
    ];
    const result = mod.buildChronologicalChains(docs);
    expect(result[0].label).toContain("uploaded");
  });

  test("filters out evidence without timestamps", () => {
    const docs = [
      { evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" },
      { evidenceId: "b" }
    ];
    const result = mod.buildChronologicalChains(docs);
    expect(result).toHaveLength(1);
  });

  test("filters out malformed timestamps", () => {
    const docs = [
      { evidenceId: "a", uploadedAt: "not-a-date" }
    ];
    const result = mod.buildChronologicalChains(docs);
    expect(result).toHaveLength(0);
  });

  test("returns empty array for empty input", () => {
    expect(mod.buildChronologicalChains([])).toEqual([]);
  });
});

describe("detectGaps", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  function chain(id, dayOffset) {
    const d = new Date("2026-03-10T00:00:00Z");
    d.setDate(d.getDate() + dayOffset);
    return { evidenceId: id, refTime: d.getTime() };
  }

  test("returns gaps for chains with >24h gaps", () => {
    const chains = [chain("a", 0), chain("b", 3), chain("c", 4)];
    const gaps = mod.detectGaps(chains);
    expect(gaps).toHaveLength(1);
    expect(gaps[0].from).toBe("a");
    expect(gaps[0].to).toBe("b");
    expect(gaps[0].hours).toBe(72);
  });

  test("returns empty array for chains with no gaps", () => {
    const chains = [chain("a", 0), chain("b", 0.5), chain("c", 1)];
    expect(mod.detectGaps(chains)).toEqual([]);
  });

  test("returns empty array for single-item chains", () => {
    expect(mod.detectGaps([chain("a", 0)])).toEqual([]);
  });

  test("returns empty array for empty input", () => {
    expect(mod.detectGaps([])).toEqual([]);
  });

  test("detects multiple gaps", () => {
    const chains = [chain("a", 0), chain("b", 5), chain("c", 10)];
    const gaps = mod.detectGaps(chains);
    expect(gaps).toHaveLength(2);
  });
});

describe("mergeRelatedEvidence", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  const textDocs = [
    { evidenceId: "a", mimeType: "text/plain", fileName: "log-001.txt" },
    { evidenceId: "b", mimeType: "text/plain", fileName: "log-002.txt" },
    { evidenceId: "c", mimeType: "application/pdf", fileName: "report.pdf" }
  ];

  test("groups by same MIME type top-level category", () => {
    const groups = mod.mergeRelatedEvidence(textDocs);
    const textGroup = groups.find((g) => g.includes("a") && g.includes("b"));
    expect(textGroup).toBeDefined();
  });

  test("groups by similar filename after stripping numeric suffixes", () => {
    const docs = [
      { evidenceId: "a", fileName: "conversation-lords-001.txt" },
      { evidenceId: "b", fileName: "conversation-lords-002.txt" }
    ];
    const groups = mod.mergeRelatedEvidence(docs);
    expect(groups).toHaveLength(1);
    expect(groups[0]).toContain("a");
    expect(groups[0]).toContain("b");
  });

  test("does not duplicate items across groups", () => {
    const docs = [
      { evidenceId: "a", mimeType: "text/plain", fileName: "log-001.txt" },
      { evidenceId: "b", mimeType: "text/plain", fileName: "log-002.txt" },
      { evidenceId: "c", mimeType: "text/plain", fileName: "log-003.txt" }
    ];
    const groups = mod.mergeRelatedEvidence(docs);
    const allIds = groups.flat();
    expect(new Set(allIds).size).toBe(allIds.length);
  });

  test("does not group unrelated items", () => {
    const docs = [
      { evidenceId: "a", mimeType: "text/plain", fileName: "notes.txt" },
      { evidenceId: "b", mimeType: "image/png", fileName: "screenshot.png" },
      { evidenceId: "c", mimeType: "audio/mpeg", fileName: "recording.mp3" }
    ];
    const groups = mod.mergeRelatedEvidence(docs);
    expect(groups).toHaveLength(0);
  });

  test("returns empty array for single item", () => {
    expect(mod.mergeRelatedEvidence([{ evidenceId: "a", mimeType: "text/plain", fileName: "single.txt" }])).toEqual([]);
  });
});

describe("analyzeForReconstruction", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("includes chronological order with labels", () => {
    const docs = [
      { evidenceId: "a", fileName: "first.txt", uploadedAt: "2026-03-10T00:00:00Z" },
      { evidenceId: "b", fileName: "second.txt", uploadedAt: "2026-03-12T00:00:00Z" }
    ];
    const result = mod.analyzeForReconstruction(docs, []);
    expect(result.chronologicalOrder).toHaveLength(2);
    expect(result.chronologicalOrder[0].evidenceId).toBe("a");
    expect(result.chronologicalOrder[1].evidenceId).toBe("b");
  });

  test("reports finding agents from findingDocs", () => {
    const docs = [{ evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" }];
    const findings = [{ agent: "smith" }, { agent: "47" }];
    const result = mod.analyzeForReconstruction(docs, findings);
    expect(result.findingAgents).toContain("smith");
    expect(result.findingAgents).toContain("47");
  });

  test("reports total evidence and finding counts", () => {
    const result = mod.analyzeForReconstruction(
      [{ evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" }, { evidenceId: "b", uploadedAt: "2026-03-11T00:00:00Z" }],
      [{ agent: "smith" }]
    );
    expect(result.totalEvidence).toBe(2);
    expect(result.totalFindings).toBe(1);
  });

  test("handles empty evidence gracefully", () => {
    const result = mod.analyzeForReconstruction([], []);
    expect(result.totalEvidence).toBe(0);
    expect(result.chronologicalOrder).toEqual([]);
    expect(result.temporalGaps).toEqual([]);
    expect(result.mergedGroups).toEqual([]);
  });
});

describe("formatReconstructionAnalysis", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("includes header DETERMINISTIC RECONSTRUCTION ANALYSIS", () => {
    const result = mod.formatReconstructionAnalysis({
      totalEvidence: 0, totalFindings: 0, findingAgents: [], chronologicalOrder: [], temporalGaps: [], mergedGroups: []
    });
    expect(result).toContain("DETERMINISTIC RECONSTRUCTION ANALYSIS");
  });

  test("shows chronological order when present", () => {
    const result = mod.formatReconstructionAnalysis({
      totalEvidence: 2,
      totalFindings: 0,
      findingAgents: [],
      chronologicalOrder: [{ evidenceId: "a", fileName: "f1.txt", label: "uploaded 2026-03-10" }],
      temporalGaps: [],
      mergedGroups: []
    });
    expect(result).toContain("a");
    expect(result).toContain("f1.txt");
    expect(result).toContain("2026-03-10");
  });

  test("shows temporal gaps when present", () => {
    const result = mod.formatReconstructionAnalysis({
      totalEvidence: 2,
      totalFindings: 0,
      findingAgents: [],
      chronologicalOrder: [],
      temporalGaps: [{ from: "a", to: "b", hours: 72 }],
      mergedGroups: []
    });
    expect(result).toContain("72 hours");
    expect(result).toContain("a \u2192 b");
  });

  test("shows merged groups when present", () => {
    const result = mod.formatReconstructionAnalysis({
      totalEvidence: 2,
      totalFindings: 0,
      findingAgents: [],
      chronologicalOrder: [],
      temporalGaps: [],
      mergedGroups: [["a", "b"]]
    });
    expect(result).toContain("a, b");
  });

  test("returns empty string for null input", () => {
    expect(mod.formatReconstructionAnalysis(null)).toBe("");
  });

  test("shows finding agents when provided", () => {
    const result = mod.formatReconstructionAnalysis({
      totalEvidence: 1, totalFindings: 2, findingAgents: ["smith", "47"], chronologicalOrder: [], temporalGaps: [], mergedGroups: []
    });
    expect(result).toContain("smith");
    expect(result).toContain("47");
  });
});

describe("buildMilestones", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("identifies PROJECT_START from earliest evidence", () => {
    const docs = [
      { evidenceId: "a", uploadedAt: "2026-03-10T00:00:00Z" },
      { evidenceId: "b", uploadedAt: "2026-03-12T00:00:00Z" }
    ];
    const m = mod.buildMilestones(docs, []);
    const start = m.find((x) => x.type === "PROJECT_START");
    expect(start).toBeDefined();
    expect(start.evidenceIds).toContain("a");
  });

  test("detects COMPLETION_SIGNAL milestones from content", () => {
    const docs = [
      { evidenceId: "e1", extractedContent: "The project was completed successfully." }
    ];
    const m = mod.buildMilestones(docs, []);
    expect(m.some((x) => x.type === "COMPLETION_SIGNAL")).toBe(true);
  });

  test("detects DECISION_POINT milestones from content", () => {
    const docs = [
      { evidenceId: "e1", extractedContent: "The team decided to proceed with phase 2." }
    ];
    const m = mod.buildMilestones(docs, []);
    expect(m.some((x) => x.type === "DECISION_POINT")).toBe(true);
  });

  test("detects PHASE_TRANSITION milestones from content", () => {
    const docs = [
      { evidenceId: "e1", extractedContent: "Moving to next phase after review." }
    ];
    const m = mod.buildMilestones(docs, []);
    expect(m.some((x) => x.type === "PHASE_TRANSITION")).toBe(true);
  });

  test("deduplicates milestones with same type and evidence", () => {
    const docs = [
      { evidenceId: "e1", extractedContent: "completed. done. finished." }
    ];
    const m = mod.buildMilestones(docs, []);
    const completions = m.filter((x) => x.type === "COMPLETION_SIGNAL");
    expect(completions.length).toBe(1);
  });

  test("handles empty evidence gracefully", () => {
    expect(mod.buildMilestones([], [])).toEqual([]);
  });
});

describe("detectCrossAgentContradictions", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("detects structural issues with clean integrity", () => {
    const st = [{ hasContradictions: true, contradictions: [{ type: "SPEAKER_CONTRADICTION" }], groups: [] }];
    const it = [{ decision: "ACCEPT_EVIDENCE", findings: [{ type: "HASH_MATCH" }] }];
    const c = mod.detectCrossAgentContradictions(st, it);
    expect(c.some((x) => x.type === "STRUCTURAL_ISSUE_WITH_CLEAN_INTEGRITY")).toBe(true);
  });

  test("detects integrity issues with clean structure", () => {
    const st = [{ hasContradictions: false, contradictions: [], groups: [] }];
    const it = [{ decision: "REJECT_EVIDENCE" }];
    const c = mod.detectCrossAgentContradictions(st, it);
    expect(c.some((x) => x.type === "INTEGRITY_ISSUE_WITH_CLEAN_STRUCTURE")).toBe(true);
  });

  test("detects grouped evidence with rejected items", () => {
    const st = [{ groups: [["a", "b"]] }];
    const it = [{ decision: "REJECT_EVIDENCE" }];
    const c = mod.detectCrossAgentContradictions(st, it);
    expect(c.some((x) => x.type === "GROUPED_EVIDENCE_HAS_REJECTED_ITEMS")).toBe(true);
  });

  test("returns empty array when no contradictions", () => {
    const c = mod.detectCrossAgentContradictions([], []);
    expect(c).toEqual([]);
  });

  test("handles null/undefined inputs", () => {
    expect(mod.detectCrossAgentContradictions(null, null)).toEqual([]);
  });
});

describe("assessEvidenceQuality", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  test("returns Strong when >=80% have content and >=50% have timestamps", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "content", uploadedAt: "2026-01-01" },
      { evidenceId: "b", extractedContent: "content", uploadedAt: "2026-01-02" },
      { evidenceId: "c", extractedContent: "content", uploadedAt: "2026-01-03" },
      { evidenceId: "d", extractedContent: "content", lastModified: "2026-01-04" },
      { evidenceId: "e", extractedContent: "content" }
    ];
    expect(mod.assessEvidenceQuality(docs)).toBe("Strong");
  });

  test("returns Moderate when >=50% have content", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "content" },
      { evidenceId: "b", extractedContent: "content" },
      { evidenceId: "c" }
    ];
    expect(mod.assessEvidenceQuality(docs)).toBe("Moderate");
  });

  test("returns Weak when some have content (ratio < 0.5)", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "content" },
      { evidenceId: "b" },
      { evidenceId: "c" }
    ];
    expect(mod.assessEvidenceQuality(docs)).toBe("Weak");
  });

  test("returns Inconclusive when no content", () => {
    expect(mod.assessEvidenceQuality([{ evidenceId: "a" }])).toBe("Inconclusive");
  });

  test("returns Inconclusive for empty input", () => {
    expect(mod.assessEvidenceQuality([])).toBe("Inconclusive");
  });
});

describe("computeReconstructionConfidence", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  function makeEmptyAnalysis() {
    return { chronologicalOrder: [], temporalGaps: [], mergedGroups: [], milestones: [], crossAgentContradictions: [] };
  }

  test("returns 0 for empty evidence", () => {
    expect(mod.computeReconstructionConfidence([], makeEmptyAnalysis())).toBe(0);
  });

  test("increases with more content-rich evidence", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "hello world", uploadedAt: "2026-01-01" },
      { evidenceId: "b", extractedContent: "hello world", uploadedAt: "2026-01-02" },
      { evidenceId: "c", extractedContent: "hello world", uploadedAt: "2026-01-03" }
    ];
    const analysis = { ...makeEmptyAnalysis(), chronologicalOrder: [{ evidenceId: "a" }, { evidenceId: "b" }, { evidenceId: "c" }] };
    expect(mod.computeReconstructionConfidence(docs, analysis)).toBeGreaterThan(0.5);
  });

  test("penalizes for temporal gaps", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "x", uploadedAt: "2026-01-01" },
      { evidenceId: "b", extractedContent: "x", uploadedAt: "2026-01-10" }
    ];
    const withGap = { ...makeEmptyAnalysis(), chronologicalOrder: [{ evidenceId: "a" }, { evidenceId: "b" }], temporalGaps: [{ from: "a", to: "b", hours: 216 }] };
    const withoutGap = { ...makeEmptyAnalysis(), chronologicalOrder: [{ evidenceId: "a" }, { evidenceId: "b" }], temporalGaps: [] };
    expect(mod.computeReconstructionConfidence(docs, withGap)).toBeLessThan(mod.computeReconstructionConfidence(docs, withoutGap));
  });

  test("boosts with milestones", () => {
    const docs = [{ evidenceId: "a", extractedContent: "x", uploadedAt: "2026-01-01" }];
    const withMs = { ...makeEmptyAnalysis(), milestones: [{ type: "PROJECT_START" }] };
    const withoutMs = makeEmptyAnalysis();
    expect(mod.computeReconstructionConfidence(docs, withMs)).toBeGreaterThan(mod.computeReconstructionConfidence(docs, withoutMs));
  });

  test("penalizes for cross-agent contradictions", () => {
    const docs = [{ evidenceId: "a", extractedContent: "x", uploadedAt: "2026-01-01" }];
    const withCc = { ...makeEmptyAnalysis(), crossAgentContradictions: [{ type: "STRUCTURAL_ISSUE_WITH_CLEAN_INTEGRITY" }] };
    const withoutCc = makeEmptyAnalysis();
    expect(mod.computeReconstructionConfidence(docs, withCc)).toBeLessThan(mod.computeReconstructionConfidence(docs, withoutCc));
  });

  test("result is bounded 0-1", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "x", uploadedAt: "2026-01-01" },
      { evidenceId: "b", extractedContent: "x", uploadedAt: "2026-01-02" },
      { evidenceId: "c", extractedContent: "x", uploadedAt: "2026-01-03" },
      { evidenceId: "d", extractedContent: "x", uploadedAt: "2026-01-04" },
      { evidenceId: "e", extractedContent: "x", uploadedAt: "2026-01-05" }
    ];
    const analysis = { ...makeEmptyAnalysis(), chronologicalOrder: docs.map((d) => ({ evidenceId: d.evidenceId })), milestones: [{ type: "PROJECT_START" }, { type: "COMPLETION_SIGNAL" }], mergedGroups: [["a", "b"]] };
    const c = mod.computeReconstructionConfidence(docs, analysis);
    expect(c).toBeGreaterThanOrEqual(0);
    expect(c).toBeLessThanOrEqual(1);
  });
});

describe("assessReconstruction (full deterministic pipeline)", () => {
  let mod;
  beforeAll(() => { mod = require("../watsonWorker"); });

  const evDocs = [
    { evidenceId: "a", fileName: "first.txt", mimeType: "text/plain", uploadedAt: "2026-03-10T00:00:00Z", extractedContent: "The project was completed. Decision made." },
    { evidenceId: "b", fileName: "second.txt", mimeType: "text/plain", uploadedAt: "2026-03-15T00:00:00Z", extractedContent: "Phase 2 started." }
  ];

  test("returns all expected top-level keys", () => {
    const r = mod.assessReconstruction(evDocs, [], []);
    expect(r).toHaveProperty("chronologicalOrder");
    expect(r).toHaveProperty("temporalGaps");
    expect(r).toHaveProperty("mergedGroups");
    expect(r).toHaveProperty("milestones");
    expect(r).toHaveProperty("crossAgentContradictions");
    expect(r).toHaveProperty("evidenceQuality");
    expect(r).toHaveProperty("confidence");
    expect(r).toHaveProperty("findings");
    expect(r).toHaveProperty("totalEvidence");
    expect(r).toHaveProperty("milestoneCount");
    expect(r).toHaveProperty("contradictionCount");
    expect(r).toHaveProperty("gapCount");
    expect(r).toHaveProperty("groupCount");
  });

  test("produces chronological ordering", () => {
    const r = mod.assessReconstruction(evDocs, [], []);
    expect(r.chronologicalOrder).toHaveLength(2);
    expect(r.chronologicalOrder[0].evidenceId).toBe("a");
    expect(r.chronologicalOrder[1].evidenceId).toBe("b");
  });

  test("detects milestones from evidence content", () => {
    const r = mod.assessReconstruction(evDocs, [], []);
    expect(r.milestones.length).toBeGreaterThanOrEqual(2);
    expect(r.milestones.some((m) => m.type === "COMPLETION_SIGNAL")).toBe(true);
    expect(r.milestones.some((m) => m.type === "DECISION_POINT")).toBe(true);
  });

  test("detects cross-agent contradictions when applicable", () => {
    const stFindings = [{ hasContradictions: true, contradictions: [{ type: "SPEAKER_CONTRADICTION" }], groups: [] }];
    const intFindings = [{ decision: "ACCEPT_EVIDENCE", findings: [{ type: "HASH_MATCH" }] }];
    const r = mod.assessReconstruction(evDocs, stFindings, intFindings);
    expect(r.contradictionCount).toBeGreaterThanOrEqual(1);
  });

  test("no-narrative output (no final-answer prose)", () => {
    const r = mod.assessReconstruction(evDocs, [], []);
    const text = JSON.stringify(r);
    expect(text).not.toMatch(/(?<!reconstruction )complete(?!d)/i);
  });

  test("handles empty evidence gracefully", () => {
    const r = mod.assessReconstruction([], [], []);
    expect(r.totalEvidence).toBe(0);
    expect(r.confidence).toBe(0);
    expect(r.chronologicalOrder).toEqual([]);
    expect(r.findings.length).toBeGreaterThanOrEqual(1);
  });
});
