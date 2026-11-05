const mockFieldValue = { serverTimestamp: () => "SERVER_TIMESTAMP" };
jest.mock("firebase-admin/firestore", () => ({ FieldValue: mockFieldValue }));
jest.mock("firebase-admin", () => {
  const mockSet = jest.fn().mockResolvedValue();
  const chainable = { doc: jest.fn(), collection: jest.fn(), set: mockSet };
  chainable.doc.mockReturnValue(chainable);
  chainable.collection.mockReturnValue(chainable);
  globalThis.__mockEventSet = mockSet;
  globalThis.__mockEventChain = chainable;
  const firestoreFn = () => ({
    collection: jest.fn(() => chainable),
    FieldValue: mockFieldValue
  });
  firestoreFn.FieldValue = mockFieldValue;
  return {
    initializeApp: jest.fn(),
    firestore: firestoreFn
  };
});
jest.mock("firebase-functions/logger", () => ({ warn: jest.fn() }));

const { appendIngestionEvent, STAGE_COLORS } = require("../ingestionEventWriter");

beforeEach(() => {
  globalThis.__mockEventSet.mockClear();
  globalThis.__mockEventChain.doc.mockClear();
  globalThis.__mockEventChain.collection.mockClear();
});

function mockSetCall() {
  const calls = globalThis.__mockEventSet.mock.calls;
  return calls.length > 0 ? calls[calls.length - 1][0] : null;
}

describe("STAGE_COLORS", () => {
  test("exports all expected stage keys", () => {
    const keys = Object.keys(STAGE_COLORS);
    expect(keys).toContain("SYSTEM");
    expect(keys).toContain("RECEIVED");
    expect(keys).toContain("EXTRACT");
    expect(keys).toContain("PARSE");
    expect(keys).toContain("CANONICAL");
    expect(keys).toContain("STORE");
    expect(keys).toContain("COMPLETE");
    expect(keys).toContain("ERROR");
    expect(keys).toContain("SUMMARY");
    expect(keys).toContain("WARNING");
    expect(keys).toContain("RETRY");
    expect(keys.length).toBe(23);
  });

  test("each stage maps to a lowercase string", () => {
    for (const [key, val] of Object.entries(STAGE_COLORS)) {
      expect(typeof val).toBe("string");
      expect(val).toBe(val.toLowerCase());
    }
  });
});

describe("appendIngestionEvent — required fields", () => {
  test("does nothing when jobId is missing", async () => {
    await appendIngestionEvent({ stage: "RECEIVED", message: "test" });
    expect(globalThis.__mockEventSet).not.toHaveBeenCalled();
  });

  test("does nothing when stage is invalid", async () => {
    await appendIngestionEvent({ jobId: "job-1", stage: "INVALID", message: "test" });
    expect(globalThis.__mockEventSet).not.toHaveBeenCalled();
  });

  test("does nothing when stage is empty", async () => {
    await appendIngestionEvent({ jobId: "job-1", stage: "", message: "test" });
    expect(globalThis.__mockEventSet).not.toHaveBeenCalled();
  });

  test("writes event with required fields for valid stage", async () => {
    await appendIngestionEvent({ jobId: "job-1", stage: "RECEIVED", message: "Evidence received" });
    expect(globalThis.__mockEventSet).toHaveBeenCalledTimes(1);
    const event = mockSetCall();
    expect(event.jobId).toBe("job-1");
    expect(event.stage).toBe("RECEIVED");
    expect(event.message).toBe("Evidence received");
    expect(event.severity).toBe("info");
    expect(event.timestamp).toBe("SERVER_TIMESTAMP");
  });

  test("writes to a Firestore document under the events subcollection", async () => {
    await appendIngestionEvent({ jobId: "job-42", stage: "EXTRACT", message: "extracting" });
    expect(globalThis.__mockEventSet).toHaveBeenCalledTimes(1);
    const event = mockSetCall();
    expect(event.jobId).toBe("job-42");
    expect(event.stage).toBe("EXTRACT");
  });
});

describe("appendIngestionEvent — optional fields", () => {
  test("includes detail when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "PARSE", message: "parsing", detail: "file_1.json" });
    expect(mockSetCall().detail).toBe("file_1.json");
  });

  test("includes progress clamped to [0, 1]", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "PARSE", message: "p", progress: 0.5 });
    expect(mockSetCall().progress).toBe(0.5);

    await appendIngestionEvent({ jobId: "j1", stage: "PARSE", message: "p", progress: 2 });
    expect(mockSetCall().progress).toBe(1);

    await appendIngestionEvent({ jobId: "j1", stage: "PARSE", message: "p", progress: -1 });
    expect(mockSetCall().progress).toBe(0);
  });

  test("includes source when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "STORAGE", message: "s", source: "worker.js" });
    expect(mockSetCall().source).toBe("worker.js");
  });

  test("includes fileName when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "EXTRACT", message: "e", fileName: "archive.zip" });
    expect(mockSetCall().fileName).toBe("archive.zip");
  });

  test("includes fileCount and byteCount when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "DETECT", message: "d", fileCount: 12, byteCount: 4096 });
    expect(mockSetCall().fileCount).toBe(12);
    expect(mockSetCall().byteCount).toBe(4096);
  });

  test("includes durationMs when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "STORE", message: "s", durationMs: 1500 });
    expect(mockSetCall().durationMs).toBe(1500);
  });

  test("includes errorCode when provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "ERROR", message: "err", errorCode: "FILE_NOT_FOUND" });
    expect(mockSetCall().errorCode).toBe("FILE_NOT_FOUND");
  });

  test("includes caseId when provided", async () => {
    await appendIngestionEvent({ caseId: "case-1", jobId: "j1", stage: "COMPLETE", message: "done" });
    expect(mockSetCall().caseId).toBe("case-1");
  });

  test("handles severity override", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "WARNING", message: "warn", severity: "warning" });
    expect(mockSetCall().severity).toBe("warning");
  });
});

describe("appendIngestionEvent — message truncation", () => {
  test("truncates message to 500 characters", async () => {
    const long = "x".repeat(1000);
    await appendIngestionEvent({ jobId: "j1", stage: "SYSTEM", message: long });
    expect(mockSetCall().message.length).toBe(500);
  });

  test("truncates detail to 500 characters", async () => {
    const long = "x".repeat(600);
    await appendIngestionEvent({ jobId: "j1", stage: "SYSTEM", message: "m", detail: long });
    expect(mockSetCall().detail.length).toBe(500);
  });

  test("converts non-string message to string", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "RECEIVED", message: 42 });
    expect(mockSetCall().message).toBe("42");
  });
});

describe("appendIngestionEvent — metadata sanitization", () => {
  test("includes safe metadata fields", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "EXTRACT", message: "m", metadata: { fileCount: 10, totalSize: 2048 } });
    expect(mockSetCall().metadata.fileCount).toBe(10);
    expect(mockSetCall().metadata.totalSize).toBe(2048);
  });

  test("filters metadata keys containing blocked patterns", async () => {
    await appendIngestionEvent({
      jobId: "j1", stage: "EXTRACT", message: "m",
      metadata: { apiKey: "sk-123", safe: "ok", secret_token: "abc", normal: "visible" }
    });
    const meta = mockSetCall().metadata;
    expect(meta.safe).toBe("ok");
    expect(meta.normal).toBe("visible");
    expect(meta.apiKey).toBeUndefined();
    expect(meta.secret_token).toBeUndefined();
  });

  test("filters metadata values containing blocked patterns", async () => {
    await appendIngestionEvent({
      jobId: "j1", stage: "EXTRACT", message: "m",
      metadata: { note: "contains secret in value", other: "fine" }
    });
    const meta = mockSetCall().metadata;
    expect(meta.note).toBeUndefined();
    expect(meta.other).toBe("fine");
  });

  test("handles null metadata", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "SYSTEM", message: "m", metadata: null });
    expect(mockSetCall().metadata).toBeUndefined();
  });

  test("handles undefined metadata", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "SYSTEM", message: "m" });
    expect(mockSetCall().metadata).toBeUndefined();
  });
});

describe("appendIngestionEvent — failure isolation", () => {
  test("does not throw when Firestore set fails", async () => {
    globalThis.__mockEventSet.mockRejectedValueOnce(new Error("Network error"));
    await expect(
      appendIngestionEvent({ jobId: "j1", stage: "SYSTEM", message: "should not throw" })
    ).resolves.toBeUndefined();
  });

  test("does not throw when jobId is missing (early return)", async () => {
    await expect(
      appendIngestionEvent({ stage: "RECEIVED", message: "no job" })
    ).resolves.toBeUndefined();
  });
});

describe("appendIngestionEvent — caseId defaults", () => {
  test("caseId defaults to empty string when not provided", async () => {
    await appendIngestionEvent({ jobId: "j1", stage: "COMPLETE", message: "done" });
    expect(mockSetCall().caseId).toBe("");
  });
});
