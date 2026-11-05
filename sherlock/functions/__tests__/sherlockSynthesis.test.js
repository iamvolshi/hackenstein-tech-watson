/**
 * Tests for SHERLOCK Synthesis — Investigation Conclusion Logic
 *
 * Tests the programmatic aggregation layer that is independent of
 * Firestore and model execution.
 */

const {
  groupFindingsByAgent,
  computeAverageConfidence,
  detectContradictions,
  detectEvidenceContradictions,
  determineOverallConfidence,
  computeEvidenceQuality,
  rankFindingsByConfidence,
  buildSpecialistSummaries,
  cleanFirestoreValue,
  parseSynthesisResponse,
  generateFallbackConclusion,
  generateFallbackSummary
} = require("../sherlockSynthesis");

/* ------------------------------------------------------------------ */
/*  Sample test data                                                   */
/* ------------------------------------------------------------------ */

function sampleSmithFindings() {
  return [
    { agent: "smith", type: "integrity", confidence: 0.85, summary: "Evidence integrity confirmed with high confidence", flags: [], evidenceIds: ["ev_1"] },
    { agent: "smith", type: "integrity", confidence: 0.65, summary: "Timestamps appear consistent", flags: [], evidenceIds: ["ev_2"] }
  ];
}

function sample47Findings() {
  return [
    { agent: "47", type: "structure", confidence: 0.9, summary: "Conversation structure identified", structures: ["CONVERSATION_THREAD"], relationships: ["TEMPORAL_SEQUENCE"], anchors: [], evidenceIds: ["ev_1"] },
    { agent: "47", type: "structure", confidence: 0.7, summary: "Timeline anchor point located", structures: [], relationships: [], anchors: ["TIMELINE_ANCHOR"], evidenceIds: ["ev_2"] }
  ];
}

function sampleWatsonFindings() {
  return [
    { agent: "watson", type: "reconstruction", confidence: 0.8, summary: "Timeline reconstruction complete", sequences: ["CHRONOLOGICAL_CHAIN"], milestones: ["PROJECT_START"], mergedItems: [], evidenceIds: ["ev_1", "ev_2"] }
  ];
}

function sampleContradictoryFindings() {
  return [
    { agent: "smith", type: "integrity", confidence: 0.9, summary: "Evidence integrity confirmed", flags: [], evidenceIds: ["ev_1"] },
    { agent: "watson", type: "reconstruction", confidence: 0.85, summary: "No evidence found to support reconstruction", sequences: [], milestones: [], mergedItems: [], evidenceIds: ["ev_1"] }
  ];
}

/* ------------------------------------------------------------------ */
/*  groupFindingsByAgent                                               */
/* ------------------------------------------------------------------ */

describe("groupFindingsByAgent", () => {
  test("groups findings by agent", () => {
    const findings = [...sampleSmithFindings(), ...sample47Findings()];
    const groups = groupFindingsByAgent(findings);
    expect(groups.smith).toHaveLength(2);
    expect(groups.evidence_association_specialist).toHaveLength(2);
    expect(groups.watson).toHaveLength(0);
  });

  test("returns empty arrays for agents with no findings", () => {
    const groups = groupFindingsByAgent([]);
    expect(groups.smith).toEqual([]);
    expect(groups.evidence_association_specialist).toEqual([]);
    expect(groups.watson).toEqual([]);
  });

  test("handles unknown agents gracefully", () => {
    const findings = [{ agent: "unknown_agent", confidence: 0.5, summary: "test" }];
    const groups = groupFindingsByAgent(findings);
    expect(groups.unknown_agent).toBeDefined();
    expect(groups.unknown_agent).toHaveLength(1);
    expect(groups.smith).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  computeAverageConfidence                                           */
/* ------------------------------------------------------------------ */

describe("computeAverageConfidence", () => {
  test("computes average of numeric confidences", () => {
    expect(computeAverageConfidence(sampleSmithFindings())).toBe(0.75);
  });

  test("returns null for empty array", () => {
    expect(computeAverageConfidence([])).toBeNull();
  });

  test("returns null when no findings have confidence", () => {
    expect(computeAverageConfidence([{ agent: "smith", summary: "no conf" }])).toBeNull();
  });

  test("filters out null confidences", () => {
    const findings = [
      { agent: "smith", confidence: 0.8, summary: "a" },
      { agent: "smith", confidence: null, summary: "b" },
      { agent: "smith", confidence: 0.6, summary: "c" }
    ];
    expect(computeAverageConfidence(findings)).toBe(0.7);
  });

  test("rounds to two decimal places", () => {
    const findings = [
      { agent: "smith", confidence: 1 / 3, summary: "a" },
      { agent: "smith", confidence: 1 / 3, summary: "b" },
      { agent: "smith", confidence: 1 / 3, summary: "c" }
    ];
    expect(computeAverageConfidence(findings)).toBe(0.33);
  });
});

/* ------------------------------------------------------------------ */
/*  detectContradictions                                               */
/* ------------------------------------------------------------------ */

describe("detectContradictions", () => {
  test("returns empty when no contradictions", () => {
    const groups = {
      smith: sampleSmithFindings(),
      evidence_association_specialist: sample47Findings(),
      watson: sampleWatsonFindings()
    };
    expect(detectContradictions(groups)).toEqual([]);
  });

  test("detects contradiction when agents disagree", () => {
    const groups = groupFindingsByAgent(sampleContradictoryFindings());
    const contradictions = detectContradictions(groups);
    expect(contradictions.length).toBeGreaterThanOrEqual(1);
    expect(contradictions[0].agents).toContain("smith");
    expect(contradictions[0].impact).toContain("reduces");
  });

  test("returns empty for single agent", () => {
    const groups = { smith: sampleSmithFindings() };
    expect(detectContradictions(groups)).toEqual([]);
  });

  test("returns empty for empty groups", () => {
    expect(detectContradictions({})).toEqual([]);
  });
});

describe("detectEvidenceContradictions", () => {
  test("preserves opposing source-backed temporal claims when model synthesis is unavailable", () => {
    const contradictions = detectEvidenceContradictions([{
      extractedContent: [
        "Alice: The Phoenix deployment completed before the pricing decision.",
        "Bob: The Phoenix deployment did not complete until after the pricing decision."
      ].join("\n")
    }]);
    expect(contradictions).toHaveLength(1);
    expect(contradictions[0]).toContain("opposing temporal claims");
    expect(contradictions[0]).toContain("Phoenix");
  });

  test("does not label unrelated temporal statements as contradictions", () => {
    expect(detectEvidenceContradictions([{
      contentPreview: "The archive arrived before lunch. The deployment completed after pricing."
    }])).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  determineOverallConfidence                                         */
/* ------------------------------------------------------------------ */

describe("determineOverallConfidence", () => {
  test("high confidence when all agents agree with high scores", () => {
    const groups = {
      smith: sampleSmithFindings(),
      evidence_association_specialist: sample47Findings(),
      watson: sampleWatsonFindings()
    };
    const result = determineOverallConfidence(groups, []);
    expect(result.level).toBe("high");
    expect(result.score).toBeGreaterThanOrEqual(0.7);
  });

  test("medium confidence when scores moderate", () => {
    const groups = {
      smith: [{ agent: "smith", confidence: 0.5, summary: "ok" }],
      evidence_association_specialist: [{ agent: "47", confidence: 0.5, summary: "ok" }]
    };
    const result = determineOverallConfidence(groups, []);
    expect(result.level).toBe("medium");
  });

  test("low confidence when scores low", () => {
    const groups = {
      smith: [{ agent: "smith", confidence: 0.2, summary: "low" }]
    };
    const result = determineOverallConfidence(groups, []);
    expect(result.level).toBe("low");
  });

  test("contradictions reduce confidence level", () => {
    const groups = {
      smith: [{ agent: "smith", confidence: 0.8, summary: "good" }],
      watson: [{ agent: "watson", confidence: 0.8, summary: "good" }]
    };
    const withoutContradiction = determineOverallConfidence(groups, []);
    expect(withoutContradiction.level).toBe("high");

    const contradiction = [{ description: "disagreement", agents: ["smith", "watson"], impact: "reduces" }];
    const withContradiction = determineOverallConfidence(groups, contradiction);
    expect(withContradiction.score).toBeLessThan(withoutContradiction.score);
  });

  test("returns low when no findings have confidence", () => {
    const groups = { smith: [{ agent: "smith", summary: "no conf" }] };
    const result = determineOverallConfidence(groups, []);
    expect(result.level).toBe("low");
    expect(result.score).toBeNull();
  });
});

/* ------------------------------------------------------------------ */
/*  computeEvidenceQuality                                             */
/* ------------------------------------------------------------------ */

describe("computeEvidenceQuality", () => {
  test("returns Strong when most evidence has content", () => {
    const evidence = [
      { evidenceId: "e1", contentPreview: "some content" },
      { evidenceId: "e2", contentPreview: "more content" },
      { evidenceId: "e3", extractedContent: "extracted" }
    ];
    expect(computeEvidenceQuality(evidence)).toBe("Strong");
  });

  test("returns Weak when most evidence lacks content", () => {
    const evidence = [
      { evidenceId: "e1" },
      { evidenceId: "e2" },
      { evidenceId: "e3", contentPreview: "only one has content" }
    ];
    expect(computeEvidenceQuality(evidence)).toBe("Weak");
  });

  test("returns Inconclusive for empty evidence", () => {
    expect(computeEvidenceQuality([])).toBe("Inconclusive");
  });

  test("returns Weak for evidence with no preview or extracted content", () => {
    const evidence = [{ evidenceId: "e1", mimeType: "text/plain" }];
    expect(computeEvidenceQuality(evidence)).toBe("Weak");
  });
});

/* ------------------------------------------------------------------ */
/*  rankFindingsByConfidence                                           */
/* ------------------------------------------------------------------ */

describe("rankFindingsByConfidence", () => {
  test("sorts findings descending by confidence", () => {
    const findings = [
      { agent: "smith", confidence: 0.5, summary: "low" },
      { agent: "smith", confidence: 0.9, summary: "high" },
      { agent: "smith", confidence: 0.7, summary: "medium" }
    ];
    const ranked = rankFindingsByConfidence(findings);
    expect(ranked[0].summary).toBe("high");
    expect(ranked[1].summary).toBe("medium");
    expect(ranked[2].summary).toBe("low");
  });

  test("filters out findings with null confidence", () => {
    const findings = [
      { agent: "smith", confidence: 0.8, summary: "good" },
      { agent: "smith", confidence: null, summary: "no conf" }
    ];
    expect(rankFindingsByConfidence(findings)).toHaveLength(1);
  });

  test("returns empty array for empty input", () => {
    expect(rankFindingsByConfidence([])).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  buildSpecialistSummaries                                           */
/* ------------------------------------------------------------------ */

describe("buildSpecialistSummaries", () => {
  test("builds summary for each agent with findings", () => {
    const groups = {
      smith: sampleSmithFindings(),
      evidence_association_specialist: [],
      watson: sampleWatsonFindings()
    };
    const summaries = buildSpecialistSummaries(groups);
    expect(summaries.smith.findingCount).toBe(2);
    expect(summaries.smith.averageConfidence).toBe(0.75);
    expect(summaries.smith.topSummary).toBe("Evidence integrity confirmed with high confidence");
    expect(summaries.evidence_association_specialist.findingCount).toBe(0);
    expect(summaries.evidence_association_specialist.averageConfidence).toBeNull();
    expect(summaries.watson.findingCount).toBe(1);
  });

  test("does not leave undefined top summaries for Firestore writes", () => {
    const summaries = buildSpecialistSummaries({
      evidence_association_specialist: [{ agent: "47", confidence: 0.5 }],
      smith: [],
      watson: []
    });

    expect(summaries.evidence_association_specialist.topSummary).toBeNull();
    expect(JSON.stringify(summaries)).not.toContain("undefined");
  });
});

describe("cleanFirestoreValue", () => {
  test("removes undefined recursively before synthesis writes", () => {
    const cleaned = cleanFirestoreValue({
      a: undefined,
      b: [{ c: undefined, d: 1 }, undefined],
      e: { f: undefined, g: null }
    });

    expect(cleaned).toEqual({ b: [{ d: 1 }], e: { g: null } });
    expect(JSON.stringify(cleaned)).not.toContain("undefined");
  });
});

/* ------------------------------------------------------------------ */
/*  parseSynthesisResponse                                             */
/* ------------------------------------------------------------------ */

describe("parseSynthesisResponse", () => {
  test("parses valid JSON response", () => {
    const raw = JSON.stringify({
      conclusion: "The investigation is complete.",
      summary: "Key findings summary",
      keyFindings: ["Finding 1"],
      contradictions: [],
      evidenceQuality: "Strong",
      recommendations: ["Follow up on finding 1"]
    });
    const parsed = parseSynthesisResponse(raw);
    expect(parsed.conclusion).toBe("The investigation is complete.");
    expect(parsed.keyFindings).toHaveLength(1);
    expect(parsed.evidenceQuality).toBe("Strong");
  });

  test("strips markdown code fences", () => {
    const raw = '```json\n{"conclusion": "test"}\n```';
    const parsed = parseSynthesisResponse(raw);
    expect(parsed.conclusion).toBe("test");
  });

  test("returns null for invalid JSON", () => {
    expect(parseSynthesisResponse("not json")).toBeNull();
  });

  test("returns null for empty input", () => {
    expect(parseSynthesisResponse("")).toBeNull();
  });

  test("returns null for non-string input", () => {
    expect(parseSynthesisResponse(null)).toBeNull();
    expect(parseSynthesisResponse(undefined)).toBeNull();
    expect(parseSynthesisResponse(123)).toBeNull();
  });

  test("extracts JSON from text with leading/trailing content", () => {
    const raw = 'Here is the result:\n{"conclusion": "nested json"}\nDone.';
    const parsed = parseSynthesisResponse(raw);
    expect(parsed.conclusion).toBe("nested json");
  });

  test("handles nested object", () => {
    const raw = JSON.stringify({
      conclusion: "Deep analysis",
      contradictions: ["Agent smith and watson disagree on timestamp reliability"],
      recommendations: ["Re-run integrity scan on key evidence"]
    });
    const parsed = parseSynthesisResponse(raw);
    expect(parsed.conclusion).toBe("Deep analysis");
    expect(parsed.contradictions).toHaveLength(1);
    expect(parsed.recommendations).toHaveLength(1);
  });
});

/* ------------------------------------------------------------------ */
/*  generateFallbackConclusion                                         */
/* ------------------------------------------------------------------ */

describe("generateFallbackConclusion", () => {
  const plan = { intent: "locate_conversation" };

  test("generates high confidence conclusion", () => {
    const groups = { smith: sampleSmithFindings(), evidence_association_specialist: sample47Findings() };
    const result = generateFallbackConclusion(plan, groups, { level: "high" });
    expect(result).toContain("high confidence");
    expect(result).toContain("locate_conversation");
    expect(result).toContain("Lestrade");
    expect(result).toContain("Wiggins");
  });

  test("generates medium confidence conclusion", () => {
    const groups = { smith: [{ agent: "smith", summary: "test" }] };
    const result = generateFallbackConclusion(plan, groups, { level: "medium" });
    expect(result).toContain("moderate confidence");
  });

  test("generates low confidence conclusion", () => {
    const result = generateFallbackConclusion(plan, {}, { level: "low" });
    expect(result).toContain("low confidence");
  });

  test("handles null plan gracefully", () => {
    const groups = { smith: sampleSmithFindings() };
    const result = generateFallbackConclusion(null, groups, { level: "high" });
    expect(result).toContain("high confidence");
  });
});

/* ------------------------------------------------------------------ */
/*  generateFallbackSummary                                            */
/* ------------------------------------------------------------------ */

describe("generateFallbackSummary", () => {
  test("includes finding count and agents", () => {
    const groups = { smith: sampleSmithFindings(), evidence_association_specialist: sample47Findings() };
    const result = generateFallbackSummary({ intent: "find_evidence" }, groups, { level: "high" });
    expect(result).toContain("find_evidence");
    expect(result).toContain("4 finding");
    expect(result).toContain("high confidence");
    expect(result).toContain("Lestrade");
    expect(result).toContain("Wiggins");
  });

  test("handles empty groups", () => {
    const result = generateFallbackSummary({ intent: "test" }, {}, { level: "low" });
    expect(result).toContain("no specialists");
  });
});
