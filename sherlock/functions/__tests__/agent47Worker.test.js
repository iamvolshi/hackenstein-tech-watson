const {
  analyzeConversationStructure,
  extractTimelineAnchors,
  findCrossReferences,
  analyzeEvidenceStructures,
  analyzeEvidenceStructuresWithAssessments,
  analyzeSingleEvidence,
  detectContradictionsAcrossEvidence,
  detectSequenceGapsAcrossEvidence,
  groupRelatedEvidence,
  computeStructureConfidence,
  formatStructureAnalysis,
  buildDecisionReasonCodes,
  stableUnique,
  bounded,
  cleanFirestoreValue,
  WORKER_ID,
  SUPPORTED_TASK_TYPES
} = require("../agent47Worker");

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

describe("WORKER_ID", () => {
  test("uses the stable evidence-association identifier", () => {
    expect(WORKER_ID).toBe("evidence_association_specialist");
  });
});

describe("SUPPORTED_TASK_TYPES", () => {
  test("contains all required types including structure_scan", () => {
    expect(SUPPORTED_TASK_TYPES).toContain("conversation_structure_search");
    expect(SUPPORTED_TASK_TYPES).toContain("timeline_anchor_search");
    expect(SUPPORTED_TASK_TYPES).toContain("project_relationship_scan");
    expect(SUPPORTED_TASK_TYPES).toContain("session_relationship_scan");
    expect(SUPPORTED_TASK_TYPES).toContain("structure_scan");
    expect(SUPPORTED_TASK_TYPES).toContain("relationship_discovery");
    expect(SUPPORTED_TASK_TYPES.length).toBe(6);
  });
});

/* ------------------------------------------------------------------ */
/*  Helpers                                                             */
/* ------------------------------------------------------------------ */

describe("stableUnique", () => {
  test("deduplicates and sorts values", () => {
    expect(stableUnique([3, 1, 2, 1, 3])).toEqual([1, 2, 3]);
  });

  test("filters null and undefined", () => {
    expect(stableUnique([null, "a", undefined, "b", ""])).toEqual(["a", "b"]);
  });

  test("returns empty array for empty input", () => {
    expect(stableUnique([])).toEqual([]);
  });
});

describe("bounded", () => {
  test("clamps values below 0", () => {
    expect(bounded(-0.5)).toBe(0);
  });

  test("clamps values above 1", () => {
    expect(bounded(1.5)).toBe(1);
  });

  test("rounds to 2 decimal places", () => {
    expect(bounded(0.12345)).toBe(0.12);
  });

  test("preserves valid range values", () => {
    expect(bounded(0.5)).toBe(0.5);
  });
});

describe("cleanFirestoreValue", () => {
  test("removes undefined recursively", () => {
    const cleaned = cleanFirestoreValue({ a: undefined, b: [{ c: undefined, d: 1 }, undefined], e: { f: undefined } });
    expect(cleaned).toEqual({ b: [{ d: 1 }], e: {} });
  });

  test("preserves null, numbers, strings, and objects", () => {
    const obj = { a: null, b: 42, c: "hello", d: { e: [1, 2] } };
    expect(cleanFirestoreValue(obj)).toEqual(obj);
  });
});

describe("buildDecisionReasonCodes", () => {
  test("returns only string reason codes for structured evidence", () => {
    const reasonCodes = buildDecisionReasonCodes({
      assessments: [{ findings: [{ type: "SPEAKERS_IDENTIFIED" }, { type: "TIMELINE_ANCHORS_FOUND" }] }],
      contradictions: [{ type: "SPEAKER_CONTRADICTION" }],
      missingSequences: [{ from: "a", to: "b" }],
      groups: [{ groupId: "group_1", evidenceIds: ["a", "b"] }]
    }, "STRUCTURE_IDENTIFIED");

    expect(reasonCodes).toEqual(expect.arrayContaining([
      "SPEAKERS_IDENTIFIED",
      "TIMELINE_ANCHORS_FOUND",
      "CROSS_EVIDENCE_CONTRADICTION",
      "SEQUENCE_GAP_DETECTED",
      "EVIDENCE_GROUPS_FORMED"
    ]));
    expect(reasonCodes.every((code) => typeof code === "string")).toBe(true);
    expect(reasonCodes.some(Array.isArray)).toBe(false);
  });

  test("includes insufficient-structure reason without nested arrays", () => {
    const reasonCodes = buildDecisionReasonCodes({
      assessments: [],
      contradictions: [],
      missingSequences: [],
      groups: []
    }, "NO_STRUCTURE_FOUND");

    expect(reasonCodes).toEqual(["INSUFFICIENT_STRUCTURE"]);
    expect(reasonCodes.every((code) => typeof code === "string")).toBe(true);
    expect(reasonCodes.some(Array.isArray)).toBe(false);
  });
});

/* ------------------------------------------------------------------ */
/*  analyzeConversationStructure                                       */
/* ------------------------------------------------------------------ */

describe("analyzeConversationStructure", () => {
  const lordsContent = [
    "**Alice:** Hey team, anyone know what's happening with the Lords project?",
    "**Bob:** Darren mentioned it last week.",
    "> In reply to: Alice's question",
    "**Darren:** The Lords integration is moving to phase 2.",
    "```",
    "code block here",
    "```"
  ].join("\n");

  test("extracts speaker names from markdown-formatted conversations", () => {
    const result = analyzeConversationStructure(lordsContent);
    expect(result.speakerCount).toBe(3);
    expect(result.speakers).toContain("Alice");
    expect(result.speakers).toContain("Bob");
    expect(result.speakers).toContain("Darren");
  });

  test("detects thread and reply markers", () => {
    const result = analyzeConversationStructure(lordsContent);
    expect(result.threadCount).toBe(1);
    expect(result.replyMarkers).toBe(true);
    expect(result.replyCount).toBe(1);
  });

  test("detects code blocks", () => {
    const result = analyzeConversationStructure(lordsContent);
    expect(result.hasCodeBlocks).toBe(true);
    expect(result.codeBlockCount).toBe(1);
  });

  test("returns empty structure for null content", () => {
    const result = analyzeConversationStructure(null);
    expect(result.threadCount).toBe(0);
    expect(result.speakerCount).toBe(0);
    expect(result.replyMarkers).toBe(false);
    expect(result.hasCodeBlocks).toBe(false);
  });

  test("returns empty structure for empty content", () => {
    const result = analyzeConversationStructure("");
    expect(result.threadCount).toBe(0);
    expect(result.speakerCount).toBe(0);
  });

  test("limits speakers to 10", () => {
    const manySpeakers = Array.from({ length: 15 }, (_, i) => `**Speaker${i}:** line ${i}`).join("\n");
    const result = analyzeConversationStructure(manySpeakers);
    expect(result.speakers.length).toBeLessThanOrEqual(10);
  });
});

/* ------------------------------------------------------------------ */
/*  extractTimelineAnchors                                             */
/* ------------------------------------------------------------------ */

describe("extractTimelineAnchors", () => {
  const contentWithDates = [
    "# Meeting March 10",
    "## Update March 12",
    "### Migration April 5",
    "",
    "Event on 2026-03-10 and another on 2026-04-05",
    "Also 2026-03-12 appears.",
    "Timestamp: 14:30 and 09:15:00"
  ].join("\n");

  test("extracts ISO dates", () => {
    const result = extractTimelineAnchors(contentWithDates);
    expect(result.dates).toContain("2026-03-10");
    expect(result.dates).toContain("2026-03-12");
    expect(result.dates).toContain("2026-04-05");
    expect(result.dates.length).toBe(3);
  });

  test("extracts timestamps", () => {
    const result = extractTimelineAnchors(contentWithDates);
    expect(result.timestamps).toContain("14:30");
    expect(result.timestamps).toContain("09:15:00");
  });

  test("extracts section headings", () => {
    const result = extractTimelineAnchors(contentWithDates);
    expect(result.sections).toContain("Meeting March 10");
    expect(result.sections).toContain("Update March 12");
    expect(result.sections).toContain("Migration April 5");
  });

  test("returns empty arrays for null content", () => {
    const result = extractTimelineAnchors(null);
    expect(result.dates).toEqual([]);
    expect(result.timestamps).toEqual([]);
    expect(result.sections).toEqual([]);
  });

  test("deduplicates dates", () => {
    const content = "2026-03-10 and again 2026-03-10";
    const result = extractTimelineAnchors(content);
    expect(result.dates).toEqual(["2026-03-10"]);
  });
});

/* ------------------------------------------------------------------ */
/*  findCrossReferences                                                */
/* ------------------------------------------------------------------ */

describe("findCrossReferences", () => {
  const contentWithRefs = [
    "File at C:\\Projects\\Lords\\gateway_spec_v2.pdf",
    "Also check file:///network/share/migration-plan-v3.xlsx",
    "URLs: https://bugs.example.com/lords-234 and https://legacy.example.com/lords",
    "Short file.txt is mentioned",
    "Also reference.log"
  ].join("\n");

  test("extracts file references with paths", () => {
    const result = findCrossReferences(contentWithRefs);
    expect(result.fileRefs).toContain("C:\\Projects\\Lords\\gateway_spec_v2.pdf");
  });

  test("extracts file:// URIs", () => {
    const result = findCrossReferences(contentWithRefs);
    expect(result.fileRefs).toContain("file:///network/share/migration-plan-v3.xlsx");
  });

  test("extracts URLs", () => {
    const result = findCrossReferences(contentWithRefs);
    expect(result.urls).toContain("https://bugs.example.com/lords-234");
    expect(result.urls).toContain("https://legacy.example.com/lords");
  });

  test("returns empty arrays for null content", () => {
    const result = findCrossReferences(null);
    expect(result.fileRefs).toEqual([]);
    expect(result.urls).toEqual([]);
  });

  test("filters short references", () => {
    const result = findCrossReferences("file.txt short");
    expect(result.fileRefs).not.toContain("file.txt");
  });

  test("limits file refs to 20 and urls to 10", () => {
    const manyRefs = "C:\\a\\b\\ref" + Array.from({ length: 25 }, (_, i) => `-${i}.txt`).join("\n") +
      "\n" + Array.from({ length: 15 }, (_, i) => `https://example.com/page${i}`).join("\n");
    const result = findCrossReferences(manyRefs);
    expect(result.fileRefs.length).toBeLessThanOrEqual(20);
    expect(result.urls.length).toBeLessThanOrEqual(10);
  });
});

/* ------------------------------------------------------------------ */
/*  analyzeSingleEvidence                                              */
/* ------------------------------------------------------------------ */

describe("analyzeSingleEvidence", () => {
  test("extracts speakers, threads, dates from content", () => {
    const doc = {
      evidenceId: "ev_1",
      sourceId: "src_1",
      fileName: "conversation.txt",
      extractedContent: [
        "**Alice:** Hey team, anyone know what's happening?",
        "**Bob:** I heard it was moved to 2026-03-15.",
        "> In reply to: Alice's question",
        "**Alice:** Thanks Bob!"
      ].join("\n")
    };
    const result = analyzeSingleEvidence(doc);
    expect(result.evidenceId).toBe("ev_1");
    expect(result.sourceId).toBe("src_1");
    expect(result.conversation.speakers).toContain("Alice");
    expect(result.conversation.speakers).toContain("Bob");
    expect(result.conversation.threadCount).toBe(1);
    expect(result.timeline.dates).toContain("2026-03-15");
    expect(result.confidence).toBeGreaterThan(0);
  });

  test("uses extractedContent when available", () => {
    const doc = { evidenceId: "e1", fileName: "f1.txt", extractedContent: "**Alice:** Hello", contentPreview: "wrong" };
    const result = analyzeSingleEvidence(doc);
    expect(result.conversation.speakers).toContain("Alice");
  });

  test("falls back to contentPreview when extractedContent is absent", () => {
    const doc = { evidenceId: "e2", fileName: "f2.txt", extractedContent: null, contentPreview: "**Bob:** Reply" };
    const result = analyzeSingleEvidence(doc);
    expect(result.conversation.speakers).toContain("Bob");
  });

  test("uses empty string fallback when both are absent", () => {
    const doc = { evidenceId: "e3", fileName: "f3.txt" };
    const result = analyzeSingleEvidence(doc);
    expect(result.charCount).toBe(0);
    expect(result.confidence).toBe(0.05);
  });

  test("preserves evidence ID provenance", () => {
    const doc = { evidenceId: "custom-id-42", sourceId: "source-1", extractedContent: "**Alice:** Hi" };
    const result = analyzeSingleEvidence(doc);
    expect(result.evidenceId).toBe("custom-id-42");
    expect(result.sourceId).toBe("source-1");
  });

  test("produces no final-answer prose in output", () => {
    const doc = { evidenceId: "e1", extractedContent: "**Alice:** test" };
    const result = analyzeSingleEvidence(doc);
    const serialized = JSON.stringify(result);
    expect(serialized).not.toContain("conclusion");
    expect(serialized).not.toContain("narrative");
    expect(serialized).not.toContain("therefore");
    expect(serialized).not.toContain("the investigation");
    expect(serialized).not.toContain("i believe");
    expect(serialized).not.toContain("this suggests");
  });

  test("identical input produces identical sorted structured output", () => {
    const doc = { evidenceId: "e1", extractedContent: "**Alice:** Hello\n**Bob:** Hi\n> reply" };
    expect(analyzeSingleEvidence(doc)).toEqual(analyzeSingleEvidence(JSON.parse(JSON.stringify(doc))));
  });
});

/* ------------------------------------------------------------------ */
/*  detectContradictionsAcrossEvidence                                  */
/* ------------------------------------------------------------------ */

describe("detectContradictionsAcrossEvidence", () => {
  test("returns empty array for single evidence item", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 1 }, timeline: { dates: ["2026-03-10"] } }
    ];
    expect(detectContradictionsAcrossEvidence(assessments)).toEqual([]);
  });

  test("detects speaker thread mismatch when same speakers appear but thread presence differs", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice", "Bob"], threadCount: 2 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: ["Alice", "Bob"], threadCount: 0 }, timeline: { dates: [] } }
    ];
    const contradictions = detectContradictionsAcrossEvidence(assessments);
    expect(contradictions.length).toBeGreaterThanOrEqual(1);
    expect(contradictions[0].type).toBe("SPEAKER_THREAD_MISMATCH");
    expect(contradictions[0].evidenceIds).toContain("a");
    expect(contradictions[0].evidenceIds).toContain("b");
  });

  test("detects disjoint date ranges across evidence with speaker activity", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 1 }, timeline: { dates: ["2026-03-10"] } },
      { evidenceId: "b", conversation: { speakers: ["Bob"], threadCount: 1 }, timeline: { dates: ["2026-06-15"] } }
    ];
    const contradictions = detectContradictionsAcrossEvidence(assessments);
    expect(contradictions.length).toBeGreaterThanOrEqual(1);
    expect(contradictions[0].type).toBe("DATE_RANGE_DISJOINT");
  });

  test("returns empty for evidence with no speakers or dates", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: [] } }
    ];
    expect(detectContradictionsAcrossEvidence(assessments)).toEqual([]);
  });

  test("handles missing fields gracefully", () => {
    const assessments = [{ evidenceId: "a" }, { evidenceId: "b" }];
    expect(detectContradictionsAcrossEvidence(assessments)).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  detectSequenceGapsAcrossEvidence                                    */
/* ------------------------------------------------------------------ */

describe("detectSequenceGapsAcrossEvidence", () => {
  test("detects thread continuity break between evidence items", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 0, replyCount: 2 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: ["Bob"], threadCount: 1, replyCount: 0 }, timeline: { dates: [] } }
    ];
    const gaps = detectSequenceGapsAcrossEvidence(assessments);
    expect(gaps.length).toBeGreaterThanOrEqual(1);
    expect(gaps[0].type).toBe("THREAD_CONTINUITY_BREAK");
  });

  test("detects temporal gap between dated evidence items", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 0 }, timeline: { dates: ["2026-01-01"] } },
      { evidenceId: "b", conversation: { speakers: ["Bob"], threadCount: 0 }, timeline: { dates: ["2026-06-01"] } }
    ];
    const gaps = detectSequenceGapsAcrossEvidence(assessments);
    expect(gaps.length).toBeGreaterThanOrEqual(1);
    expect(gaps.some((g) => g.type === "TEMPORAL_GAP")).toBe(true);
  });

  test("ignores gaps less than 1 day", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: ["2026-01-01"] } },
      { evidenceId: "b", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: ["2026-01-01"] } }
    ];
    const gaps = detectSequenceGapsAcrossEvidence(assessments);
    expect(gaps.filter((g) => g.type === "TEMPORAL_GAP")).toEqual([]);
  });

  test("ignores gaps > 365 days (out of scope)", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: ["2026-01-01"] } },
      { evidenceId: "b", conversation: { speakers: [], threadCount: 0 }, timeline: { dates: ["2030-01-01"] } }
    ];
    const gaps = detectSequenceGapsAcrossEvidence(assessments);
    expect(gaps.filter((g) => g.type === "TEMPORAL_GAP")).toEqual([]);
  });

  test("returns empty for single evidence item", () => {
    expect(detectSequenceGapsAcrossEvidence([{ evidenceId: "a", conversation: { speakers: [] }, timeline: { dates: [] } }])).toEqual([]);
  });

  test("returns empty for empty input", () => {
    expect(detectSequenceGapsAcrossEvidence([])).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  groupRelatedEvidence                                                */
/* ------------------------------------------------------------------ */

describe("groupRelatedEvidence", () => {
  test("groups evidence by shared speakers", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice", "Bob"], threadCount: 1 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: ["Alice", "Bob"], threadCount: 0 }, timeline: { dates: [] } },
      { evidenceId: "c", conversation: { speakers: ["Charlie"], threadCount: 0 }, timeline: { dates: [] } }
    ];
    const groups = groupRelatedEvidence(assessments);
    expect(groups.length).toBe(1);
    expect(groups[0].evidenceIds).toContain("a");
    expect(groups[0].evidenceIds).toContain("b");
    expect(groups[0].sharedSpeakers).toContain("Alice");
    expect(groups[0].sharedSpeakers).toContain("Bob");
  });

  test("does not group unrelated evidence", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 0 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: ["Bob"], threadCount: 0 }, timeline: { dates: [] } }
    ];
    expect(groupRelatedEvidence(assessments)).toEqual([]);
  });

  test("does not duplicate items across groups", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 1 }, timeline: { dates: [] } },
      { evidenceId: "b", conversation: { speakers: ["Alice"], threadCount: 1 }, timeline: { dates: [] } },
      { evidenceId: "c", conversation: { speakers: ["Alice"], threadCount: 1 }, timeline: { dates: [] } }
    ];
    const groups = groupRelatedEvidence(assessments);
    const allIds = groups.flatMap((g) => g.evidenceIds);
    expect(new Set(allIds).size).toBe(allIds.length);
  });

  test("returns empty array for single item", () => {
    expect(groupRelatedEvidence([{ evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 0 }, timeline: { dates: [] } }])).toEqual([]);
  });

  test("returns empty array for empty input", () => {
    expect(groupRelatedEvidence([])).toEqual([]);
  });

  test("handles missing fields gracefully", () => {
    expect(groupRelatedEvidence([{ evidenceId: "a" }, { evidenceId: "b", conversation: { speakers: ["Alice"] } }])).toBeDefined();
  });
});

/* ------------------------------------------------------------------ */
/*  computeStructureConfidence                                          */
/* ------------------------------------------------------------------ */

describe("computeStructureConfidence", () => {
  test("averages assessment confidences", () => {
    const assessments = [{ confidence: 0.8 }, { confidence: 0.6 }];
    expect(computeStructureConfidence(assessments)).toBe(0.7);
  });

  test("returns 0 for empty array", () => {
    expect(computeStructureConfidence([])).toBe(0);
  });

  test("handles missing confidence fields", () => {
    const assessments = [{ confidence: 0.8 }, {}];
    expect(computeStructureConfidence(assessments)).toBe(0.4);
  });

  test("bounds result to 0-1", () => {
    const assessments = [{ confidence: 2.0 }, { confidence: -1.0 }];
    const result = computeStructureConfidence(assessments);
    expect(result).toBeGreaterThanOrEqual(0);
    expect(result).toBeLessThanOrEqual(1);
  });
});

/* ------------------------------------------------------------------ */
/*  analyzeEvidenceStructures (main deterministic entry point)          */
/* ------------------------------------------------------------------ */

describe("analyzeEvidenceStructures", () => {
  test("returns composite analysis with assessments, contradictions, gaps, groups", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "**Alice:** Hello\n**Bob:** Hi there", fileName: "chat1.txt" },
      { evidenceId: "b", extractedContent: "**Alice:** How are you?\n> In reply to: earlier", fileName: "chat2.txt" }
    ];
    const result = analyzeEvidenceStructures(docs);
    expect(result.assessments).toBeDefined();
    expect(result.contradictions).toBeDefined();
    expect(result.missingSequences).toBeDefined();
    expect(result.groups).toBeDefined();
    expect(result.confidence).toBeDefined();
    expect(result.evidenceCount).toBe(2);
  });

  test("preserves evidence IDs throughout analysis", () => {
    const docs = [
      { evidenceId: "ev-custom-1", extractedContent: "**Alice:** Hello" },
      { evidenceId: "ev-custom-2", extractedContent: "**Bob:** Hi" }
    ];
    const result = analyzeEvidenceStructures(docs);
    const ids = result.assessments.map((a) => a.evidenceId);
    expect(ids).toContain("ev-custom-1");
    expect(ids).toContain("ev-custom-2");
  });

  test("identical input produces identical sorted output", () => {
    const input = [
      { evidenceId: "b", extractedContent: "**Bob:** Second" },
      { evidenceId: "a", extractedContent: "**Alice:** First" }
    ];
    expect(analyzeEvidenceStructures(input)).toEqual(analyzeEvidenceStructures(JSON.parse(JSON.stringify(input))));
  });

  test("sorts assessments by evidenceId", () => {
    const docs = [
      { evidenceId: "z", extractedContent: "**Z:** last" },
      { evidenceId: "a", extractedContent: "**A:** first" }
    ];
    const result = analyzeEvidenceStructures(docs);
    expect(result.assessments[0].evidenceId).toBe("a");
    expect(result.assessments[1].evidenceId).toBe("z");
  });

  test("handles empty evidence array", () => {
    const result = analyzeEvidenceStructures([]);
    expect(result.assessments).toEqual([]);
    expect(result.confidence).toBe(0);
    expect(result.evidenceCount).toBe(0);
  });

  test("handles null input", () => {
    const result = analyzeEvidenceStructures(null);
    expect(result.assessments).toEqual([]);
    expect(result.confidence).toBe(0);
  });

  test("does not emit final-answer prose in output", () => {
    const docs = [
      { evidenceId: "a", extractedContent: "**Alice:** Hello" },
      { evidenceId: "b", extractedContent: "**Bob:** Hi" }
    ];
    const serialized = JSON.stringify(analyzeEvidenceStructures(docs)).toLowerCase();
    for (const word of ["conclusion", "narrative", "therefore", "i believe", "this suggests", "in summary", "the investigation"]) {
      expect(serialized).not.toContain(word);
    }
  });
});

/* ------------------------------------------------------------------ */
/*  analyzeEvidenceStructuresWithAssessments                            */
/* ------------------------------------------------------------------ */

describe("analyzeEvidenceStructuresWithAssessments", () => {
  test("builds analysis from pre-computed assessments", () => {
    const assessments = [
      { evidenceId: "a", conversation: { speakers: ["Alice"], threadCount: 1, replyCount: 0, hasCodeBlocks: false, codeBlockCount: 0, speakerCount: 1, replyMarkers: false }, timeline: { dates: [], timestamps: [], sections: [] }, crossReferences: { fileRefs: [], urls: [] }, confidence: 0.5, findings: [{ type: "SPEAKERS_IDENTIFIED", evidenceId: "a" }] }
    ];
    const result = analyzeEvidenceStructuresWithAssessments(assessments);
    expect(result.assessments).toHaveLength(1);
    expect(result.confidence).toBeDefined();
  });

  test("handles empty assessments", () => {
    const result = analyzeEvidenceStructuresWithAssessments([]);
    expect(result.assessments).toEqual([]);
    expect(result.confidence).toBe(0);
  });

  test("handles null input", () => {
    const result = analyzeEvidenceStructuresWithAssessments(null);
    expect(result.assessments).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/*  formatStructureAnalysis (backward compat)                          */
/* ------------------------------------------------------------------ */

describe("formatStructureAnalysis", () => {
  test("includes header DETERMINISTIC STRUCTURE ANALYSIS", () => {
    const result = formatStructureAnalysis([{ evidenceId: "e1", fileName: "f.txt", charCount: 10, conversation: { speakerCount: 0, speakers: [], threadCount: 0, replyCount: 0, codeBlockCount: 0 }, timeline: { dates: [], sections: [] }, crossReferences: { fileRefs: [], urls: [] } }]);
    expect(result).toContain("DETERMINISTIC STRUCTURE ANALYSIS");
  });

  test("includes evidence ID and filename", () => {
    const result = formatStructureAnalysis([{ evidenceId: "e1", fileName: "test.txt", charCount: 100, conversation: { speakerCount: 0, speakers: [], threadCount: 0, replyCount: 0, codeBlockCount: 0 }, timeline: { dates: [], sections: [] }, crossReferences: { fileRefs: [], urls: [] } }]);
    expect(result).toContain("e1");
    expect(result).toContain("test.txt");
  });

  test("includes speakers when present", () => {
    const result = formatStructureAnalysis([{ evidenceId: "e1", fileName: "f.txt", charCount: 50, conversation: { speakerCount: 2, speakers: ["Alice", "Bob"], threadCount: 0, replyCount: 0, codeBlockCount: 0 }, timeline: { dates: [], sections: [] }, crossReferences: { fileRefs: [], urls: [] } }]);
    expect(result).toContain("Alice");
    expect(result).toContain("Bob");
  });

  test("includes dates and sections when present", () => {
    const result = formatStructureAnalysis([{ evidenceId: "e1", fileName: "f.txt", charCount: 50, conversation: { speakerCount: 0, speakers: [], threadCount: 0, replyCount: 0, codeBlockCount: 0 }, timeline: { dates: ["2026-03-10"], sections: ["Meeting"] }, crossReferences: { fileRefs: [], urls: [] } }]);
    expect(result).toContain("2026-03-10");
    expect(result).toContain("Meeting");
  });

  test("includes file refs and urls when present", () => {
    const result = formatStructureAnalysis([{ evidenceId: "e1", fileName: "f.txt", charCount: 50, conversation: { speakerCount: 0, speakers: [], threadCount: 0, replyCount: 0, codeBlockCount: 0 }, timeline: { dates: [], sections: [] }, crossReferences: { fileRefs: ["C:\\file.pdf"], urls: ["https://example.com"] } }]);
    expect(result).toContain("C:\\file.pdf");
    expect(result).toContain("https://example.com");
  });

  test("returns empty string for null analysis", () => {
    expect(formatStructureAnalysis(null)).toBe("");
  });

  test("returns empty string for empty array", () => {
    expect(formatStructureAnalysis([])).toBe("");
  });
});
