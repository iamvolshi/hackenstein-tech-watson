const {
  RECOVERY_TYPES,
  inferRecoveryType,
  isDocumentLike,
  parseConversationMessages,
  extractRecoverableItems,
  groupRecoveryItems,
  summarizeRecoveryItems
} = require("../ingestion/recoveryModel");

function conversation(overrides = {}) {
  return {
    id: "artifact-conversation-1",
    sourceId: "source-1",
    projectId: "case-1",
    type: "conversation",
    title: "SHERLOCK build",
    conversationId: "conversation-1",
    createdAt: "2026-07-17T12:00:00.000Z",
    ...overrides
  };
}

describe("artifact recovery model", () => {
  test.each([
    ["handoff", "# Project Handoff\n\nCurrent status\n\nNext steps\n- Deploy"],
    ["architecture_note", "# Architecture\n\nCanonical data model and schema decisions."],
    ["milestone_report", "# Milestone Report\n\nProduction Validation\n\nVerification"],
    ["plan", "# Build Plan\n\nObjective\n\nSuccess Criteria"],
    ["application", "# Application\n\nCandidate cover letter and resume."],
    ["prompt", "# Prompt\n\nYou are an investigator.\n\nReturn format: JSON"],
    ["decision", "# Decision\n\nDecision: accepted.\n\nRationale: evidence."],
    ["code_or_configuration", "```js\nexport function run() { return true; }\n```"]
  ])("classifies %s deterministically", (expected, text) => {
    expect(inferRecoveryType(text).type).toBe(expected);
  });

  test("keeps the complete public category vocabulary stable", () => {
    expect(RECOVERY_TYPES).toEqual([
      "document", "handoff", "architecture_note", "milestone_report", "plan",
      "application", "prompt", "decision", "code_or_configuration", "unclassified"
    ]);
  });

  test("ignores ordinary chat and recognizes structured material", () => {
    expect(isDocumentLike("Thanks, that sounds good.")).toBe(false);
    expect(isDocumentLike("# Recovery Plan\n\n- Inspect sources\n- Preserve provenance\n- Validate output")).toBe(true);
  });

  test("preserves conversation role boundaries and zero-based ranges", () => {
    const messages = parseConversationMessages([
      "user: hello",
      "",
      "assistant: # Handoff",
      "",
      "Current status",
      "",
      "- Stable baseline",
      "- Next steps"
    ].join("\n"));
    expect(messages).toHaveLength(2);
    expect(messages[1]).toMatchObject({ index: 1, role: "assistant" });
  });

  test("extracts source-backed spans without turning small talk into artifacts", () => {
    const content = [
      "user: hello",
      "",
      "assistant: # SHERLOCK Handoff",
      "",
      "Current status: stable.",
      "",
      "Next steps:",
      "- Build inventory",
      "- Preserve provenance",
      "",
      "user: Thanks."
    ].join("\n");
    const items = extractRecoverableItems(conversation(), content);
    expect(items).toHaveLength(1);
    expect(items[0]).toMatchObject({
      artifactType: "handoff",
      sourceArtifactId: "artifact-conversation-1",
      sourceConversationId: "conversation-1",
      sourceMessageRange: { start: 1, end: 1 },
      origin: "assistant_generated",
      canonicalPath: "artifacts/artifact-conversation-1"
    });
    expect(items[0].recoveryId).toMatch(/^recovery_[a-f0-9]{24}$/);
  });

  test("reconstructs an explicitly continued document across adjacent messages", () => {
    const content = [
      "assistant: # Architecture",
      "",
      "Canonical model and schema.",
      "",
      "assistant: Continued",
      "",
      "## Security",
      "",
      "Owner-scoped reads and backend writes."
    ].join("\n");
    const items = extractRecoverableItems(conversation(), content);
    expect(items).toHaveLength(1);
    expect(items[0].sourceMessageRange).toEqual({ start: 0, end: 1 });
    expect(items[0].contentPreview).toContain("Owner-scoped reads");
  });

  test("retains textless native files in the recovery inventory for binary export", () => {
    const items = extractRecoverableItems({
      id: "artifact-video-1",
      sourceId: "source-1",
      projectId: "case-1",
      type: "video",
      title: "Demo recording.mp4",
      originalFileName: "Demo recording.mp4",
      storagePath: "uploads/source-1/archive.zip",
      archivePosition: "media/Demo recording.mp4",
      createdAt: "2026-07-17T12:00:00.000Z"
    }, "");
    expect(items).toHaveLength(1);
    expect(items[0]).toMatchObject({
      sourceArtifactId: "artifact-video-1",
      sourceId: "source-1",
      title: "Demo recording.mp4"
    });
  });

  test("distinguishes exact duplicates from retained revisions", () => {
    const base = {
      sourceId: "source-1",
      sourceArtifactId: "a",
      sourceConversationId: null,
      sourceConversationTitle: "Plan",
      sourceMessageRange: { start: 0, end: 0 },
      canonicalPath: "artifacts/a",
      title: "Recovery Plan",
      artifactType: "plan",
      classification: { method: "deterministic_rules_v1", confidence: 0.9, signals: [], modelAssisted: false },
      origin: "user_created",
      originConfidence: 0.72,
      projectId: "p",
      estimatedCreatedAt: "2026-01-01T00:00:00.000Z",
      confidence: 0.72,
      charCount: 100,
      exactDuplicateOf: null,
      duplicateGroupId: null,
      revisionGroupId: null,
      revisionIndex: 1
    };
    const items = groupRecoveryItems([
      { ...base, recoveryId: "r1", contentHash: "h1", comparisonHash: "same", contentPreview: "# Recovery Plan\nBuild inventory and export." },
      { ...base, recoveryId: "r2", contentHash: "h2", comparisonHash: "same", contentPreview: "# Recovery Plan\nBuild inventory and export." },
      { ...base, recoveryId: "r3", contentHash: "h3", comparisonHash: "changed", contentPreview: "# Recovery Plan\nBuild inventory, review results, and export safely.", estimatedCreatedAt: "2026-01-02T00:00:00.000Z" }
    ]);
    const duplicate = items.find((item) => item.recoveryId === "r2");
    const revision = items.find((item) => item.recoveryId === "r3");
    expect(duplicate.exactDuplicateOf).toBe("r1");
    expect(revision.exactDuplicateOf).toBeNull();
    expect(revision.revisionGroupId).toBe(items[0].revisionGroupId);
    expect(revision.revisionIndex).toBe(2);
  });

  test("summaries are bounded category counts rather than content copies", () => {
    const summary = summarizeRecoveryItems([
      { artifactType: "handoff", exactDuplicateOf: null, revisionGroupId: "g1" },
      { artifactType: "handoff", exactDuplicateOf: "r1", revisionGroupId: null },
      { artifactType: "prompt", exactDuplicateOf: null, revisionGroupId: "g2" }
    ]);
    expect(summary).toMatchObject({
      total: 3,
      exactDuplicates: 1,
      revisionGroups: 2,
      byType: { handoff: 2, prompt: 1 }
    });
    expect(JSON.stringify(summary)).not.toContain("contentPreview");
  });

  test("does not report a singleton as a revision group", () => {
    const [item] = groupRecoveryItems([{
      recoveryId: "single",
      title: "Unique document",
      artifactType: "document",
      contentPreview: "A unique document with enough stable comparison terms.",
      comparisonHash: "unique",
      estimatedCreatedAt: "2026-01-01T00:00:00.000Z",
      exactDuplicateOf: null,
      duplicateGroupId: null,
      revisionGroupId: null,
      revisionIndex: 1
    }]);
    expect(item.revisionGroupId).toBeNull();
    expect(summarizeRecoveryItems([item]).revisionGroups).toBe(0);
  });
});
