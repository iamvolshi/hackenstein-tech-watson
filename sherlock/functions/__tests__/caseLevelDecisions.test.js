const {
  buildLestradeDecision,
  buildWigginsDecision,
  buildMycroftDecision,
  buildThreads,
  sliceWindows,
  analyzeCorpusArtifacts
} = require("../caseLevelDecisions");

const BIG_CASE = {
  artifactCount: 946,
  conversationCount: 117,
  messageCount: 17757,
  sourceCount: 6,
  failedSources: 0,
  warningCount: 0,
  recoveryTotal: 0,
  exactDuplicates: 0,
  revisionGroups: 0,
  summaryCount: 40,
  timelineEventCount: 1200,
  titleCount: 117,
  sampledChars: 500000,
  messageTextChars: 480000,
  textSamples: [
    "ARCHE engine kickoff meeting notes",
    "ARCHETRON Intelligence architecture review",
    "The ARCA engine build failed again",
    "SHERLOCK workspace setup and WATSON integration",
    "ERIE evidence reconstruction pipeline",
    "PEEP execution observation dashboard",
    "ARCHEMADA build system configuration",
    "ARCHE naming discussion and ARCA rename"
  ]
};

describe("buildLestradeDecision (case-level evidence decision)", () => {
  test("accepts a clean 946-artifact package", () => {
    const decision = buildLestradeDecision(BIG_CASE);
    expect(decision.decision).toBe("CASE_EVIDENCE_ACCEPTED");
    expect(decision.status).toBe("accepted");
    expect(decision.agent).toBe("smith");
    expect(decision.summary).toContain("946 artifacts");
    expect(decision.summary).toContain("6 sources");
    expect(decision.metadata.artifactCount).toBe(946);
    expect(decision.reasonCodes).toEqual(["INTEGRITY_CLEAN"]);
  });

  test("warns when parsing warnings or recovery items exist", () => {
    const decision = buildLestradeDecision({ ...BIG_CASE, warningCount: 3, recoveryTotal: 12 });
    expect(decision.decision).toBe("CASE_EVIDENCE_WARNING");
    expect(decision.status).toBe("warning");
    expect(decision.summary).toContain("3 parsing warning");
    expect(decision.summary).toContain("12 item(s) awaiting recovery");
    expect(decision.reasonCodes).toContain("PARSER_WARNINGS");
    expect(decision.reasonCodes).toContain("RECOVERY_DEFERRED");
  });

  test("fails when sources failed extraction", () => {
    const decision = buildLestradeDecision({ ...BIG_CASE, failedSources: 2 });
    expect(decision.decision).toBe("CASE_EVIDENCE_FAILED");
    expect(decision.status).toBe("failed");
    expect(decision.reasonCodes).toEqual(["SOURCE_EXTRACTION_FAILED"]);
  });
});

describe("buildWigginsDecision (case-level structure analysis)", () => {
  test("identifies recurring evidence threads from the corpus sample", () => {
    const decision = buildWigginsDecision(BIG_CASE);
    expect(decision.decision).toBe("CASE_STRUCTURE_IDENTIFIED");
    expect(decision.status).toBe("complete");
    expect(decision.summary).toContain("recurring evidence threads");
    expect(decision.rationale).toContain("retrieval, reporting, and follow-up");
    expect(decision.metadata.threads.length).toBeGreaterThanOrEqual(3);
    const terms = decision.metadata.threads.map((t) => t.term);
    expect(terms.some((t) => t.includes("ARCHE"))).toBe(true);
    expect(decision.metadata.artifactCount).toBe(946);
    expect(decision.reasonCodes).toContain("RECURRING_THREADS_DETECTED");
  });

  test("collapses project/entity family variants into one thread", () => {
    const threads = buildThreads([
      "ARCHE engine work started",
      "ARCHETRON build progress",
      "The ARCA engine needs fixes",
      "ARCA engine again tonight"
    ]);
    const family = threads.find((t) => t.family);
    expect(family).toBeDefined();
    expect(family.term).toContain("ARCHE");
    expect(family.term).toContain("ARCHETRON");
    expect(family.term).toContain("Arca");
    expect(family.count).toBeGreaterThanOrEqual(4);
  });

  test("never mutates verbs or temporal words into aliases", () => {
    const threads = buildThreads(["started started started", "working working working", "when when when"]);
    expect(threads).toEqual([]);
  });

  test("writes a precise diagnostic decision when message text is unavailable", () => {
    const decision = buildWigginsDecision({
      ...BIG_CASE,
      artifactCount: 946,
      messageCount: 0,
      titleCount: 0,
      sampledChars: 0,
      messageTextChars: 0,
      textSamples: []
    });
    expect(decision.decision).toBe("CASE_STRUCTURE_INCOMPLETE");
    expect(decision.status).toBe("needs_attention");
    expect(decision.summary).toContain("946 artifacts");
    expect(decision.summary).toContain("message bodies were unavailable");
    const diagnostics = decision.metadata.diagnostics;
    expect(diagnostics.messageTextAvailable).toBe(false);
    expect(diagnostics.artifactTextAvailable).toBe(false);
    expect(diagnostics.conversationTitlesAvailable).toBe(false);
    expect(diagnostics.itemsInspected).toBe(946);
    expect(diagnostics.reason).toContain("no message or artifact text");
    expect(decision.reasonCodes).toContain("MESSAGE_TEXT_UNAVAILABLE");
  });

  test("writes a threshold diagnostic when text exists but threads are too weak", () => {
    const decision = buildWigginsDecision({
      ...BIG_CASE,
      artifactCount: 5,
      messageCount: 20,
      sampledChars: 400,
      messageTextChars: 400,
      textSamples: ["Just a single note about one topic", "Another note about one topic"]
    });
    expect(decision.decision).toBe("CASE_STRUCTURE_INCOMPLETE");
    expect(decision.summary).toContain("Top candidates");
    expect(decision.metadata.diagnostics.reason).toContain("threshold");
    expect(decision.reasonCodes).toContain("THREAD_THRESHOLD_NOT_MET");
  });

  test("does not claim case-level structure from a single artifact", () => {
    const decision = buildWigginsDecision({
      ...BIG_CASE,
      artifactCount: 1,
      conversationCount: 1,
      messageCount: 3,
      sampledChars: 200,
      messageTextChars: 200,
      textSamples: ["One artifact with a single title"]
    });
    expect(decision.decision).toBe("CASE_STRUCTURE_INCOMPLETE");
  });
});

describe("analyzeCorpusArtifacts (corpus text pass)", () => {
  test("reads message bodies from conversation artifact transcripts", async () => {
    const artifacts = [
      { id: "c1", type: "conversation", title: "ARCHE kickoff", messageCount: 150, extractedContent: "user: started ARCHE\nassistant: ARCHETRON plan\nuser: ARCA engine\n".repeat(30) },
      { id: "c2", type: "conversation", title: "WATSON setup", messageCount: 80, extractedContent: "watson integration notes\n".repeat(40) }
    ];
    const corpus = await analyzeCorpusArtifacts(artifacts, { resolveText: async (a) => a.extractedContent });
    expect(corpus.conversationCount).toBe(2);
    expect(corpus.messageCount).toBe(230);
    expect(corpus.sampledChars).toBeGreaterThan(0);
    expect(corpus.titleSamples).toEqual(["ARCHE kickoff", "WATSON setup"]);
  });

  test("reads individual message artifact bodies", async () => {
    const artifacts = [
      { id: "m1", type: "message", messageCount: 1, extractedContent: "erle pipeline message one" },
      { id: "m2", type: "message", messageCount: 1, extractedContent: "erle pipeline message two" }
    ];
    const corpus = await analyzeCorpusArtifacts(artifacts, { resolveText: async (a) => a.extractedContent });
    expect(corpus.messageCount).toBe(2);
    expect(corpus.bodySamples.length).toBe(2);
    expect(corpus.sampledChars).toBeGreaterThan(0);
  });

  test("falls back to preview when extracted content is absent", async () => {
    const artifacts = [{ id: "m1", type: "message", preview: "peep dashboard preview text" }];
    const corpus = await analyzeCorpusArtifacts(artifacts, { resolveText: async () => "" });
    expect(corpus.sampledChars).toBeGreaterThan(0);
  });
});

describe("sliceWindows", () => {
  test("spreads windows across a long transcript", () => {
    const windows = sliceWindows("x".repeat(10000), 1000, 4);
    expect(windows.length).toBe(4);
    expect(windows[0]).toBe("x".repeat(1000));
    expect(windows[3]).toBe("x".repeat(1000));
  });
});

describe("buildMycroftDecision (case readiness and routing)", () => {
  test("routes a fully analyzed case to review", () => {
    const lestrade = buildLestradeDecision(BIG_CASE);
    const wiggins = buildWigginsDecision(BIG_CASE);
    const decision = buildMycroftDecision(BIG_CASE, lestrade, wiggins);
    expect(decision.decision).toBe("CASE_READY_FOR_REVIEW");
    expect(decision.status).toBe("ready_for_review");
    expect(decision.agent).toBe("theco");
    expect(decision.action).toContain("Evidence review, Reports, and Ask Sherlock");
    expect(decision.reasonCodes).toContain("INGESTION_COMPLETE");
  });

  test("asks for more evidence when nothing is indexed", () => {
    const empty = { ...BIG_CASE, artifactCount: 0, conversationCount: 0, messageCount: 0, textSamples: [], sampledChars: 0, messageTextChars: 0 };
    const decision = buildMycroftDecision(empty, buildLestradeDecision(empty), buildWigginsDecision(empty));
    expect(decision.decision).toBe("CASE_NEEDS_MORE_EVIDENCE");
    expect(decision.action).toContain("Add evidence");
  });

  test("needs attention with a repair action when Wiggins had no message text", () => {
    const noTextCase = { ...BIG_CASE, textSamples: [], sampledChars: 0, messageTextChars: 0, messageCount: 0 };
    const lestrade = buildLestradeDecision(noTextCase);
    const wiggins = buildWigginsDecision(noTextCase);
    const decision = buildMycroftDecision(noTextCase, lestrade, wiggins);
    expect(decision.decision).toBe("CASE_NEEDS_ATTENTION");
    expect(decision.action).toContain("Repair Wiggins message-text access");
  });

  test("ready with warnings when Wiggins produced only partial structure", () => {
    const weakCase = { ...BIG_CASE, artifactCount: 5, messageCount: 20, sampledChars: 400, messageTextChars: 400, textSamples: ["one topic note", "one topic again"] };
    const lestrade = buildLestradeDecision(weakCase);
    const wiggins = buildWigginsDecision(weakCase);
    const decision = buildMycroftDecision(weakCase, lestrade, wiggins);
    expect(decision.decision).toBe("CASE_READY_WITH_WARNINGS");
    expect(decision.action).toContain("Review Wiggins gaps");
  });
});

describe("buildThreads", () => {
  test("finds recurring non-stopword terms deterministically", () => {
    const threads = buildThreads(["ARCHE engine work", "ARCHE build", "ARCHE engine again"]);
    expect(threads[0].term).toContain("ARCHE");
    expect(threads[0].count).toBeGreaterThanOrEqual(3);
  });

  test("ignores stopwords and short tokens", () => {
    const threads = buildThreads(["the the the", "ok ok ok", "a b c"]);
    expect(threads).toEqual([]);
  });
});

describe("applyCognitionGate (Mycroft readiness boundary)", () => {
  const { applyCognitionGate, DECISION_CODES } = require("../caseLevelDecisions");
  const readyDecision = { agent: "theco", decision: "CASE_READY_FOR_REVIEW", status: "ready_for_review", summary: "ready", rationale: "x" };

  test("READY cognition keeps the ready decision", () => {
    const out = applyCognitionGate(readyDecision, { caseCognition: "READY" });
    expect(out.decision).toBe(DECISION_CODES.MYCROFT_READY);
  });

  test("BUILDING/WAITING cognition downgrades to a truthful processing decision", () => {
    for (const state of ["BUILDING", "WAITING"]) {
      const out = applyCognitionGate(readyDecision, { caseCognition: state });
      expect(out.decision).toBe(DECISION_CODES.MYCROFT_ATTENTION);
      expect(out.reasonCodes).toContain("COGNITION_NOT_READY");
      expect(out.status).toBe("processing");
      expect(out.summary).toMatch(/still processing/);
    }
  });

  test("FAILED cognition downgrades with a failure message, never ready", () => {
    const out = applyCognitionGate(readyDecision, { caseCognition: "FAILED" });
    expect(out.decision).toBe(DECISION_CODES.MYCROFT_ATTENTION);
    expect(out.summary).toMatch(/failed to complete/);
    expect(out.decision).not.toBe(DECISION_CODES.MYCROFT_READY);
  });

  test("non-ready codes pass through unchanged", () => {
    const attention = { decision: "CASE_NEEDS_MORE_EVIDENCE", status: "needs_evidence" };
    expect(applyCognitionGate(attention, { caseCognition: "BUILDING" })).toBe(attention);
  });

  test("no cognition info leaves the decision unchanged", () => {
    expect(applyCognitionGate(readyDecision, null).decision).toBe(DECISION_CODES.MYCROFT_READY);
  });
});
