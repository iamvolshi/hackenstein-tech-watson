jest.mock("firebase-functions", () => ({ logger: { info: jest.fn(), error: jest.fn() } }));
jest.mock("firebase-functions/v2/firestore", () => ({
  onDocumentWritten: jest.fn(() => jest.fn())
}));
jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: {
    arrayUnion: jest.fn(),
    increment: jest.fn(),
    serverTimestamp: jest.fn(() => "SERVER_TIMESTAMP")
  }
}));

const { readProjectArtifacts } = require("../artifactReader");
const {
  normalizeChronosArtifacts,
  selectChronosRecords,
  buildCandidateClusters,
  artifactProvenance,
  aggregateArtifactTotals
} = require("../chronosMapper");

function artifact(index, overrides = {}) {
  const createdAt = new Date(Date.UTC(2026, 0, 1, 12, index, 0)).toISOString();
  return {
    id: `source.zip_conversation_${index}`,
    data: {
      type: "conversation",
      sourceId: "source.zip",
      caseId: "case-1",
      conversationIndex: index,
      conversationId: `conversation-${index}`,
      checksum: `checksum-${index}`,
      sourceFileName: "ChatGPT_chat.zip",
      sourceStoragePath: "users/u/projects/p/sources/source.zip/file.zip",
      provider: "chatgpt",
      title: `Conversation ${index}`,
      createdAt,
      updatedAt: createdAt,
      messageCount: index + 1,
      ...overrides
    }
  };
}

describe("artifact reader filters", () => {
  function projectBaseWithDocs(docs) {
    const query = {
      where: jest.fn(() => query),
      get: jest.fn(async () => ({ docs }))
    };
    return { projectBase: { collection: jest.fn(() => query) }, query };
  }

  test("filters artifacts by sourceId", async () => {
    const { projectBase, query } = projectBaseWithDocs([
      { id: "a1", data: () => ({ sourceId: "source.zip" }) }
    ]);
    const records = await readProjectArtifacts(projectBase, { sourceId: "source.zip" });
    expect(projectBase.collection).toHaveBeenCalledWith("artifacts");
    expect(query.where).toHaveBeenCalledWith("sourceId", "==", "source.zip");
    expect(records).toEqual([{ id: "a1", data: { sourceId: "source.zip" } }]);
  });

  test("filters artifacts by caseId", async () => {
    const { projectBase, query } = projectBaseWithDocs([]);
    await readProjectArtifacts(projectBase, { caseId: "case-1" });
    expect(query.where).toHaveBeenCalledWith("caseId", "==", "case-1");
  });

  test("supports combined source and case filters", async () => {
    const { projectBase, query } = projectBaseWithDocs([]);
    await readProjectArtifacts(projectBase, { sourceId: "source.zip", caseId: "case-1" });
    expect(query.where.mock.calls).toEqual([
      ["sourceId", "==", "source.zip"],
      ["caseId", "==", "case-1"]
    ]);
  });
});

describe("artifact-native Chronos", () => {
  test("1 scanResult plus 117 artifacts produces artifact-native totals for Watson", () => {
    const artifactRecords = Array.from({ length: 117 }, (_, i) => artifact(i));
    const legacy = [{ id: "source.zip", data: { createdAt: "2026-01-01T00:00:00.000Z" } }];
    const selected = selectChronosRecords(artifactRecords, legacy);
    const normalized = normalizeChronosArtifacts(selected.records);
    const candidates = buildCandidateClusters(normalized);
    const brief = aggregateArtifactTotals(normalized, candidates);

    expect(selected.readPath).toBe("artifacts");
    expect(normalized).toHaveLength(117);
    expect(brief.totalArtifacts).toBe(117);
    expect(brief.totalConversations).toBe(117);
    expect(brief.totalSessions).toBe(1);
  });

  test("uses scanResults only when no artifact documents exist", () => {
    const legacy = [{ id: "source.zip", data: { createdAt: "2026-01-01T00:00:00.000Z" } }];
    const selected = selectChronosRecords([], legacy);
    expect(selected).toMatchObject({
      records: legacy,
      readPath: "scanResults_legacy",
      compatibilitySourceIds: ["source.zip"]
    });
    expect(normalizeChronosArtifacts(selected.records)).toHaveLength(1);
  });

  test("prefers artifacts and does not reuse a same-source scan result", () => {
    const canonical = [artifact(1)];
    const legacy = [{ id: "source.zip", data: { sourceId: "source.zip", createdAt: "2020-01-01" } }];
    const selected = selectChronosRecords(canonical, legacy);

    expect(selected.records).toEqual(canonical);
    expect(selected.readPath).toBe("artifacts");
    expect(selected.compatibilitySourceIds).toEqual([]);
  });

  test("preserves only legacy-only sources in a mixed repository", () => {
    const canonical = [artifact(1)];
    const legacy = [
      { id: "source.zip", data: { sourceId: "source.zip" } },
      { id: "historical.txt", data: { sourceId: "historical.txt", processedAt: "2020-01-01" } }
    ];
    const selected = selectChronosRecords(canonical, legacy);

    expect(selected.records).toHaveLength(2);
    expect(selected.records[0]).toBe(canonical[0]);
    expect(selected.records[1].id).toBe("historical.txt");
    expect(selected.readPath).toBe("artifacts_with_scanResults_compatibility");
    expect(selected.compatibilitySourceIds).toEqual(["historical.txt"]);
  });

  test("preserves artifact and source provenance", () => {
    const normalized = normalizeChronosArtifacts([artifact(7)])[0];
    expect(artifactProvenance(normalized)).toEqual({
      artifactId: "source.zip_conversation_7",
      sourceId: "source.zip",
      caseId: "case-1",
      conversationIndex: 7,
      checksum: "checksum-7",
      sourceMetadata: {
        sourceFileName: "ChatGPT_chat.zip",
        sourceStoragePath: "users/u/projects/p/sources/source.zip/file.zip",
        provider: "chatgpt",
        conversationId: "conversation-7",
        title: "Conversation 7"
      },
      startTime: "2026-01-01T12:07:00.000Z",
      endTime: "2026-01-01T12:07:00.000Z"
    });
  });

  test("aggregates messages and artifact time range", () => {
    const normalized = normalizeChronosArtifacts([
      artifact(0, { messageCount: 4 }),
      artifact(10, { messageCount: 9 })
    ]);
    const totals = aggregateArtifactTotals(normalized, buildCandidateClusters(normalized));
    expect(totals.totalMessages).toBe(13);
    expect(totals.timeRange).toEqual({
      earliest: "2026-01-01T12:00:00.000Z",
      latest: "2026-01-01T12:10:00.000Z"
    });
  });

  test("counts untimestamped artifacts while excluding them from sessions and time range", () => {
    const normalized = normalizeChronosArtifacts([
      artifact(0, { messageCount: 4 }),
      artifact(1, { createdAt: null, updatedAt: null, messageCount: 6 })
    ]);
    const candidates = buildCandidateClusters(normalized);
    const totals = aggregateArtifactTotals(normalized, candidates);
    expect(totals.totalArtifacts).toBe(2);
    expect(totals.totalConversations).toBe(2);
    expect(totals.totalMessages).toBe(10);
    expect(totals.totalSessions).toBe(1);
    expect(totals.timeRange).toEqual({
      earliest: "2026-01-01T12:00:00.000Z",
      latest: "2026-01-01T12:00:00.000Z"
    });
  });
});
