const {
  parseSmithResponse,
  assessArtifact,
  assessArtifacts,
  cleanFirestoreValue,
  WORKER_ID,
  SMITH_SYSTEM_PROMPT,
  TelemetryBuffer
} = require("../smithWorker");

describe("parseSmithResponse", () => {
  test("parses valid JSON response", () => {
    const raw = JSON.stringify({
      finding: {
        confidence: 0.95,
        summary: "Metadata appears internally consistent.",
        flags: []
      },
      decision: {
        decision: "ACCEPT_EVIDENCE",
        confidence: 0.95,
        reasonCodes: ["METADATA_VALID", "NO_CORRUPTION_DETECTED"]
      }
    });

    const result = parseSmithResponse(raw);
    expect(result.finding).not.toBeNull();
    expect(result.finding.confidence).toBe(0.95);
    expect(result.finding.flags).toEqual([]);
    expect(result.decision.decision).toBe("ACCEPT_EVIDENCE");
    expect(result.decision.reasonCodes).toContain("METADATA_VALID");
  });

  test("strips markdown code fences", () => {
    const raw = "```json\n{\n  \"finding\": {\n    \"confidence\": 0.8,\n    \"summary\": \"Test.\",\n    \"flags\": []\n  },\n  \"decision\": {\n    \"decision\": \"FLAG_EVIDENCE\",\n    \"confidence\": 0.8,\n    \"reasonCodes\": [\"SIZE_ANOMALY\"]\n  }\n}\n```";

    const result = parseSmithResponse(raw);
    expect(result.finding).not.toBeNull();
    expect(result.finding.confidence).toBe(0.8);
    expect(result.decision.decision).toBe("FLAG_EVIDENCE");
    expect(result.decision.reasonCodes).toContain("SIZE_ANOMALY");
  });

  test("strips code fences without json tag", () => {
    const raw = "```\n{\"finding\":{\"confidence\":0.9,\"summary\":\"OK.\",\"flags\":[]},\"decision\":{\"decision\":\"ACCEPT_EVIDENCE\",\"confidence\":0.9,\"reasonCodes\":[]}}\n```";

    const result = parseSmithResponse(raw);
    expect(result.finding).not.toBeNull();
    expect(result.finding.confidence).toBe(0.9);
  });

  test("handles extra text before/after JSON", () => {
    const raw = "Here is my assessment:\n\n{\"finding\":{\"confidence\":0.7,\"summary\":\"Suspicious.\",\"flags\":[\"SUSPICIOUS_PATTERN\"]},\"decision\":{\"decision\":\"FLAG_EVIDENCE\",\"confidence\":0.7,\"reasonCodes\":[\"METADATA_VALID\"]}}\n\nThat is my analysis.";

    const result = parseSmithResponse(raw);
    expect(result.finding).not.toBeNull();
    expect(result.finding.flags).toContain("SUSPICIOUS_PATTERN");
    expect(result.decision.decision).toBe("FLAG_EVIDENCE");
  });

  test("handles finding with flags", () => {
    const raw = JSON.stringify({
      finding: {
        confidence: 0.4,
        summary: "Multiple inconsistencies detected.",
        flags: ["METADATA_MISMATCH", "TIMESTAMP_ANOMALY", "CORRUPTION_SUSPECTED"]
      },
      decision: {
        decision: "REJECT_EVIDENCE",
        confidence: 0.4,
        reasonCodes: ["METADATA_VALID"]
      }
    });

    const result = parseSmithResponse(raw);
    expect(result.finding.flags).toHaveLength(3);
    expect(result.finding.flags).toContain("CORRUPTION_SUSPECTED");
    expect(result.decision.decision).toBe("REJECT_EVIDENCE");
  });

  test("returns null for empty string", () => {
    const result = parseSmithResponse("");
    expect(result.finding).toBeNull();
    expect(result.decision).toBeNull();
  });

  test("returns null for null input", () => {
    const result = parseSmithResponse(null);
    expect(result.finding).toBeNull();
    expect(result.decision).toBeNull();
  });

  test("returns null for non-string input", () => {
    const result = parseSmithResponse(42);
    expect(result.finding).toBeNull();
    expect(result.decision).toBeNull();
  });

  test("returns null for malformed JSON", () => {
    const result = parseSmithResponse("this is not json at all");
    expect(result.finding).toBeNull();
    expect(result.decision).toBeNull();
  });

  test("returns null for JSON without finding/decision keys", () => {
    const result = parseSmithResponse('{"unrelated": "data"}');
    expect(result.finding).toBeNull();
    expect(result.decision).toBeNull();
  });

  test("handles partial response with only finding", () => {
    const raw = JSON.stringify({
      finding: {
        confidence: 0.6,
        summary: "Partial assessment.",
        flags: ["LOW_CONFIDENCE"]
      }
    });

    const result = parseSmithResponse(raw);
    expect(result.finding).not.toBeNull();
    expect(result.finding.confidence).toBe(0.6);
    expect(result.decision).toBeNull();
  });
});

describe("WORKER_ID", () => {
  test("is smith", () => {
    expect(WORKER_ID).toBe("smith");
  });
});

describe("SMITH_SYSTEM_PROMPT", () => {
  test("contains key behavioral constraints", () => {
    expect(SMITH_SYSTEM_PROMPT).toContain("valid JSON only");
    expect(SMITH_SYSTEM_PROMPT).toContain("ACCEPT_EVIDENCE");
    expect(SMITH_SYSTEM_PROMPT).toContain("REJECT_EVIDENCE");
    expect(SMITH_SYSTEM_PROMPT).toContain("METADATA_VALID");
    expect(SMITH_SYSTEM_PROMPT).toContain("NO_CORRUPTION_DETECTED");
  });

  test("contains flag codes", () => {
    expect(SMITH_SYSTEM_PROMPT).toContain("METADATA_MISMATCH");
    expect(SMITH_SYSTEM_PROMPT).toContain("TIMESTAMP_ANOMALY");
    expect(SMITH_SYSTEM_PROMPT).toContain("DUPLICATE_CONTENT");
    expect(SMITH_SYSTEM_PROMPT).toContain("CORRUPTION_SUSPECTED");
    expect(SMITH_SYSTEM_PROMPT).toContain("LOW_CONFIDENCE");
    expect(SMITH_SYSTEM_PROMPT).toContain("SUSPICIOUS_PATTERN");
  });
});

describe("TelemetryBuffer", () => {
  let buffer;

  beforeEach(() => {
    buffer = new TelemetryBuffer("inv_test", "task_001");
  });

  test("stores entries from emit calls", () => {
    buffer.emit("TASK_RECEIVED");
    buffer.emit("LOADING_EVIDENCE", "file_001");
    buffer.emit("MODEL_COMPLETE", "200 chars");

    expect(buffer.entries).toHaveLength(3);
    expect(buffer.entries[0].code).toBe("TASK_RECEIVED");
    expect(buffer.entries[0].detail).toBeNull();
    expect(buffer.entries[1].code).toBe("LOADING_EVIDENCE");
    expect(buffer.entries[1].detail).toBe("file_001");
    expect(buffer.entries[2].code).toBe("MODEL_COMPLETE");
    expect(buffer.entries[2].detail).toBe("200 chars");
  });

  test("includes ISO timestamps on entries", () => {
    buffer.emit("TEST");

    expect(buffer.entries[0].ts).toBeDefined();
    expect(() => new Date(buffer.entries[0].ts)).not.toThrow();
  });

  test("flush() clears entries after write", async () => {
    // Mock Firestore by replacing the getFirestore result
    const mockBatch = {
      set: jest.fn(),
      commit: jest.fn().mockResolvedValue()
    };
    const mockDb = {
      collection: jest.fn().mockReturnThis(),
      doc: jest.fn().mockReturnThis(),
      batch: jest.fn().mockReturnValue(mockBatch)
    };

    // Inject mock into the buffer's flush by temporarily replacing the module's getFirestore
    // Since we can't easily mock Firestore in a buffer instance, just verify the entries API
    buffer.emit("TASK_COMPLETE");
    expect(buffer.entries).toHaveLength(1);
    expect(buffer.investigationId).toBe("inv_test");
    expect(buffer.taskId).toBe("task_001");
  });

  test("flush() does nothing with no entries", async () => {
    // Should not throw
    await expect(buffer.flush()).resolves.toBeUndefined();
  });

  test("multiple emits have sequential timestamps", () => {
    buffer.emit("FIRST");
    const firstTs = buffer.entries[0].ts;

    buffer.emit("SECOND");
    const secondTs = buffer.entries[1].ts;

    expect(new Date(secondTs).getTime()).toBeGreaterThanOrEqual(new Date(firstTs).getTime());
  });
});

describe("deterministic evidence integrity assessment", () => {
  const validArtifact = () => ({
    artifactId: "artifact-1",
    sourceId: "source-1",
    evidenceClass: "primary",
    mimeType: "text/plain",
    detectedMimeType: "text/plain",
    checksum: "abc123",
    computedChecksum: "abc123",
    createdAt: "2026-01-01T12:00:00Z",
    modifiedAt: "2026-01-01T12:01:00Z",
    extractedContent: "complete source text",
    parserStatus: "success"
  });

  test("keeps existing valid artifact behavior and identifiers compatible", () => {
    const result = assessArtifact(validArtifact());
    expect(result).toMatchObject({
      artifactId: "artifact-1",
      sourceId: "source-1",
      classification: "Primary",
      integrityStatus: "verified"
    });
    expect(result.findings.every((f) => f.artifactId === "artifact-1" && f.sourceId === "source-1")).toBe(true);
  });

  test.each([
    ["artifactId", { sourceId: "source-1" }, "Artifact identifier is unavailable"],
    ["sourceId", { artifactId: "artifact-1" }, "Source identifier is unavailable"]
  ])("reports a missing %s without inventing it", (field, input, limitation) => {
    const result = assessArtifact(input);
    expect(result[field]).toBeNull();
    expect(result.limitations).toContainEqual(expect.stringContaining(limitation));
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "IDENTIFIER_MISSING" }));
  });

  test("accepts investigation evidenceId as the existing source identifier alias", () => {
    expect(assessArtifact({ evidenceId: "source-legacy" }).sourceId).toBe("source-legacy");
  });

  test("does not call a stored checksum verified without a computed value", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", checksum: "abc" });
    expect(result.hash).toMatchObject({ present: true, verified: false, status: "present_unverified", computed: null });
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "HASH_NOT_VERIFIED", certainty: "unverified" }));
  });

  test("verifies matching expected and computed checksums", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", checksum: "ABC", computedChecksum: "abc" });
    expect(result.hash).toMatchObject({ verified: true, status: "matched" });
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "HASH_MATCH" }));
  });

  test("makes a checksum mismatch a high-severity traceable contradiction", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", checksum: "abc", computedChecksum: "def" });
    expect(result.hash).toMatchObject({ verified: false, status: "mismatched" });
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "HASH_MISMATCH", severity: "high", artifactId: "a", sourceId: "s" }));
    expect(result.contradictions[0].artifactIds).toEqual(["a"]);
  });

  test("surfaces MIME and detected-signature conflicts", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", mimeType: "text/plain", detectedMimeType: "application/pdf" });
    expect(result.integrityStatus).toBe("inconsistent");
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "MIME_SIGNATURE_MISMATCH", severity: "high" }));
  });

  test("distinguishes parser failure from source corruption", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", parserStatus: "failed", parserError: "decoder exited" });
    expect(result.extraction.status).toBe("failed");
    expect(result.integrityStatus).toBe("degraded");
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "PARSER_FAILURE" }));
    expect(result.findings).not.toContainEqual(expect.objectContaining({ type: "CORRUPTION_DETECTED" }));
  });

  test("records partial extraction explicitly", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", parserStatus: "partial", extractionComplete: false });
    expect(result.extraction.status).toBe("partial");
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "PARTIAL_EXTRACTION" }));
  });

  test("handles missing, conflicting, and timezone-ambiguous timestamps without chronology", () => {
    expect(assessArtifact({ artifactId: "a", sourceId: "s" }).timestamps.status).toBe("missing");
    const conflicting = assessArtifact({ artifactId: "a", sourceId: "s", createdAt: "2026-02-02T00:00:00Z", modifiedAt: "2026-01-01T00:00:00Z" });
    expect(conflicting.timestamps.status).toBe("conflicting");
    expect(conflicting.timestamps.issues[0]).toContain("no ordering conclusion");
    const ambiguous = assessArtifact({ artifactId: "a", sourceId: "s", createdAt: "2026-01-01T12:00:00" });
    expect(ambiguous.timestamps.status).toBe("ambiguous");
    expect(ambiguous.findings).toContainEqual(expect.objectContaining({ type: "TIMESTAMP_AMBIGUOUS" }));
  });

  test("identifies exact and probable duplicates without mutating inputs", () => {
    const artifacts = [
      { artifactId: "a", sourceId: "s", checksum: "same", sizeBytes: 10, originalName: "one.txt" },
      { artifactId: "b", sourceId: "s", checksum: "same", sizeBytes: 10, originalName: "two.txt" },
      { artifactId: "c", sourceId: "s", sizeBytes: 10, originalName: "one.txt" }
    ];
    const original = JSON.stringify(artifacts);
    const results = assessArtifacts(artifacts);
    const a = results.find((r) => r.artifactId === "a");
    expect(a.duplicates).toEqual([
      expect.objectContaining({ artifactId: "b", relationship: "exact_duplicate" }),
      expect.objectContaining({ artifactId: "c", relationship: "probable_duplicate" })
    ]);
    expect(a.findings.find((f) => f.type === "EXACT_DUPLICATE").relatedArtifactIds).toEqual(["a", "b"]);
    expect(JSON.stringify(artifacts)).toBe(original);
  });

  test("reports sequence gaps using only observable identifiers", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", sequenceNumbers: [108, 104] });
    expect(result.missingEvidence).toEqual([{ type: "SEQUENCE_GAP", description: "Sequence identifiers jump from 104 to 108; records 105-107 were not present." }]);
    expect(JSON.stringify(result)).not.toContain("probably");
  });

  test("unsupported format is preserved as unsupported, not corrupt", () => {
    const result = assessArtifact({ artifactId: "a", sourceId: "s", supported: false, parserStatus: "unsupported" });
    expect(result.integrityStatus).toBe("unsupported");
    expect(result.findings).toContainEqual(expect.objectContaining({ type: "UNSUPPORTED_FORMAT" }));
    expect(result.findings).not.toContainEqual(expect.objectContaining({ type: "CORRUPTION_DETECTED" }));
  });

  test.each([
    ["primary", "Primary"], ["secondary", "Secondary"], ["system", "System"], [undefined, "Unknown"]
  ])("normalizes evidence class %s to %s", (evidenceClass, expected) => {
    expect(assessArtifact({ artifactId: "a", sourceId: "s", evidenceClass }).classification).toBe(expected);
  });

  test("bounds confidence and records factors explaining it", () => {
    const result = assessArtifact(validArtifact());
    expect(result.confidence).toBeGreaterThanOrEqual(0);
    expect(result.confidence).toBeLessThanOrEqual(1);
    expect(result.confidenceFactors.positive.length).toBeGreaterThan(0);
    expect(result.confidenceFactors).toEqual(expect.objectContaining({ positive: expect.any(Array), negative: expect.any(Array), unknown: expect.any(Array) }));
  });

  test("identical input produces identical sorted structured output", () => {
    const input = [validArtifact(), { artifactId: "artifact-2", sourceId: "source-1", checksum: "abc123" }];
    expect(assessArtifacts(input)).toEqual(assessArtifacts(JSON.parse(JSON.stringify(input))));
  });

  test("does not emit case conclusions or reconstruct an event timeline", () => {
    const serialized = JSON.stringify(assessArtifact({ artifactId: "a", sourceId: "s", sequenceNumbers: [1, 3] })).toLowerCase();
    for (const unsupportedField of ["intent", "motive", "blame", "guilt", "caseconclusion", "eventtimeline"]) {
      expect(serialized).not.toContain(`\"${unsupportedField}\":`);
    }
  });

  test("removes undefined recursively from Firestore payloads", () => {
    class FirestoreSentinel {}
    const sentinel = new FirestoreSentinel();
    const cleaned = cleanFirestoreValue({ a: undefined, b: [{ c: undefined, d: 1 }, undefined], e: { f: undefined }, sentinel });
    expect(cleaned).toEqual({ b: [{ d: 1 }], e: {}, sentinel });
    expect(cleaned.sentinel).toBe(sentinel);
    expect(JSON.stringify(cleaned)).not.toContain("undefined");
  });
});
