const mockFieldValue = { serverTimestamp: () => "SERVER_TIMESTAMP" };
jest.mock("firebase-admin/firestore", () => ({ FieldValue: mockFieldValue }));
jest.mock("firebase-admin", () => {
  const batchSet = jest.fn();
  const batchCommit = jest.fn();
  const upd = jest.fn();
  const set = jest.fn();
  const ch = { collection: jest.fn(), doc: jest.fn(), update: upd, set };
  ch.collection.mockReturnValue(ch);
  ch.doc.mockReturnValue(ch);
  globalThis.__mockBatchSet = batchSet;
  globalThis.__mockBatchCommit = batchCommit;
  globalThis.__mockBatch = { set: batchSet, commit: batchCommit };
  globalThis.__mockUpdate = upd;
  globalThis.__mockSet = set;
  globalThis.__mockChainable = ch;
  const firestoreFn = () => ({
    collection: jest.fn(() => ch),
    batch: () => ({ set: batchSet, commit: batchCommit }),
    FieldValue: mockFieldValue
  });
  firestoreFn.FieldValue = mockFieldValue;
  return {
    initializeApp: jest.fn(),
    firestore: firestoreFn,
    storage: () => ({ bucket: jest.fn() })
  };
});

jest.mock("firebase-functions/v2/firestore", () => ({
  onDocumentWritten: jest.fn(() => jest.fn())
}));
jest.mock("firebase-functions/logger", () => ({ error: jest.fn(), info: jest.fn(), warn: jest.fn() }));
jest.mock("unzipper", () => ({}));
jest.mock("fs", () => ({ ...jest.requireActual("fs"), unlinkSync: jest.fn() }));

const {
  stableStringify,
  checksumArtifact,
  truncatePreview,
  buildConversationArtifact,
  writeArtifactRecords,
  writeSourceArtifact
} = require("../worker.js");

const mockBatchSet = () => globalThis.__mockBatchSet;
const mockBatchCommit = () => globalThis.__mockBatchCommit;
const mockBatch = () => globalThis.__mockBatch;
const mockUpdate = () => globalThis.__mockUpdate;
const mockSet = () => globalThis.__mockSet;
const mockChainable = () => globalThis.__mockChainable;

describe("artifact isolation — pure functions", () => {

  test("stableStringify produces deterministic output", () => {
    const a = { z: 1, a: { y: 2, x: 3 }, b: 4 };
    const b = { b: 4, a: { x: 3, y: 2 }, z: 1 };
    expect(stableStringify(a)).toBe(stableStringify(b));
  });

  test("checksumArtifact: same input => same hash", () => {
    const inputs = { title: "Test", messageCount: 5, messageTexts: "hello" };
    const h1 = checksumArtifact(inputs);
    const h2 = checksumArtifact({ ...inputs, messageTexts: "hello" });
    expect(h1).toBe(h2);
    expect(h1).toEqual(expect.any(String));
  });

  test("checksumArtifact: different input => different hash", () => {
    const h1 = checksumArtifact({ title: "A", messageCount: 1, messageTexts: "x" });
    const h2 = checksumArtifact({ title: "B", messageCount: 1, messageTexts: "x" });
    expect(h1).not.toBe(h2);
  });

  test("truncatePreview short strings unchanged", () => {
    const short = "Hello world";
    expect(truncatePreview(short, 500)).toBe(short);
  });

  test("truncatePreview truncates long strings", () => {
    const long = "a".repeat(1000);
    const result = truncatePreview(long, 500);
    expect(result.length).toBe(503);
    expect(result).toBe("a".repeat(500) + "...");
  });

  test("buildConversationArtifact returns full provenance", () => {
    const conv = {
      title: "My Chat",
      create_time: Math.floor(Date.now() / 1000) - 3600,
      update_time: Math.floor(Date.now() / 1000),
      id: "conv-uuid-123"
    };
    const messages = [
      { role: "user", content: "Hello" },
      { role: "assistant", content: "Hi there" }
    ];
    const ctx = {
      uid: "testuser",
      projectId: "testproj",
      sourceId: "1700000000-chat.zip",
      caseId: "case123",
      sourceFileName: "chat.zip",
      sourceStoragePath: "users/testuser/projects/testproj/chat.zip"
    };

    const result = buildConversationArtifact({
      conv,
      index: 0,
      messages,
      ...ctx
    });

    expect(result).toMatchObject({
      sourceId: "1700000000-chat.zip",
      uid: "testuser",
      projectId: "testproj",
      caseId: "case123",
      type: "conversation",
      provider: "chatgpt",
      conversationIndex: 0,
      conversationId: "conv-uuid-123",
      title: "My Chat",
      messageCount: 2,
      archivePosition: "conversations.json",
      sourceFileName: "chat.zip",
      sourceStoragePath: "users/testuser/projects/testproj/chat.zip"
    });
    expect(result.createdAt).toEqual(expect.any(String));
    expect(result.updatedAt).toEqual(expect.any(String));
    expect(result.charCount).toBeGreaterThan(0);
    expect(result.preview).toEqual(expect.any(String));
    expect(result.extractedContent).toBe("user: Hello\n\nassistant: Hi there");
    expect(result.checksum).toEqual(expect.any(String));
  });

  test("buildConversationArtifact handles missing fields gracefully", () => {
    const conv = { title: null };
    const messages = [];
    const ctx = { uid: "u", projectId: "p", sourceId: "s.zip" };
    const result = buildConversationArtifact({ conv, index: 5, messages, ...ctx });
    expect(result.title).toBe("Untitled");
    expect(result.conversationId).toBeNull();
    expect(result.createdAt).toBeNull();
    expect(result.updatedAt).toBeNull();
    expect(result.caseId).toBeNull();
    expect(result.sourceFileName).toBeNull();
    expect(result.sourceStoragePath).toBeNull();
  });
});

describe("artifact isolation — Firestore writes", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("writeArtifactRecords uses deterministic IDs with merge", async () => {
    const ch = mockChainable();

    const artifacts = [
      { conversationIndex: 0, title: "Chat 1" },
      { conversationIndex: 1, title: "Chat 2" }
    ];

    await writeArtifactRecords({
      uid: "user1",
      projectId: "proj1",
      sourceId: "src.zip",
      artifacts
    });

    const artifactDocCalls = ch.doc.mock.calls.filter(
      ([id]) => id && id.startsWith("src.zip_")
    );
    expect(artifactDocCalls[0][0]).toBe("src.zip_conversation_0");
    expect(artifactDocCalls[1][0]).toBe("src.zip_conversation_1");
    expect(mockBatchSet()).toHaveBeenCalledTimes(2);
    expect(mockBatchSet()).toHaveBeenCalledWith(
      ch,
      expect.objectContaining({
        conversationIndex: 0,
        importedAt: "SERVER_TIMESTAMP",
        updatedAt: "SERVER_TIMESTAMP"
      }),
      { merge: true }
    );
    expect(mockBatchCommit()).toHaveBeenCalledTimes(1);
  });

  test("writeArtifactRecords commits activity-sized recovery chunks", async () => {
    const artifacts = Array.from({ length: 501 }, (_, i) => ({
      conversationIndex: i,
      title: `Chat ${i}`
    }));

    await writeArtifactRecords({
      uid: "u",
      projectId: "p",
      sourceId: "s",
      artifacts
    });

    expect(mockBatchSet()).toHaveBeenCalledTimes(501);
    expect(mockBatchCommit()).toHaveBeenCalledTimes(14);
  });

  test("writeSourceArtifact makes ordinary text canonical", async () => {
    await writeSourceArtifact({
      uid: "user1",
      projectId: "case1",
      sourceId: "source1",
      sourceData: {
        caseId: "case1",
        fileName: "notes.txt",
        mimeType: "text/plain",
        storagePath: "users/user1/projects/case1/sources/source1/notes.txt"
      },
      jobData: { fileInfo: { size: 42 } },
      storagePath: "users/user1/projects/case1/sources/source1/notes.txt",
      extractedContent: "Canonical recovered evidence"
    });

    expect(mockSet()).toHaveBeenCalledWith(
      expect.objectContaining({
        sourceId: "source1",
        uid: "user1",
        projectId: "case1",
        caseId: "case1",
        type: "source_document",
        title: "notes.txt",
        extractedContent: "Canonical recovered evidence"
      }),
      { merge: true }
    );
  });

  test("production ingestion has no active scanResults writer", () => {
    const workerSource = require("fs").readFileSync(require.resolve("../worker.js"), "utf8");
    expect(workerSource).not.toMatch(/collection\(["']scanResults["']\)/);
    expect(workerSource).not.toMatch(/ownerType:\s*["']scanResults["']/);
  });
});
