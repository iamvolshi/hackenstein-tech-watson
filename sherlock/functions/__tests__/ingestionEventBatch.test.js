const mockBatchSet = jest.fn();
const mockBatchCommit = jest.fn();
const mockRefSet = jest.fn().mockResolvedValue(undefined);
const mockEventRef = { set: mockRefSet };
const mockEventsCollection = { doc: jest.fn(() => mockEventRef) };
const mockJobRef = { collection: jest.fn(() => mockEventsCollection) };
const mockJobsCollection = { doc: jest.fn(() => mockJobRef) };
const mockDb = {
  collection: jest.fn(() => mockJobsCollection),
  batch: jest.fn(() => ({ set: mockBatchSet, commit: mockBatchCommit })),
};

jest.mock("firebase-admin", () => {
  const firestore = jest.fn(() => mockDb);
  firestore.FieldValue = { serverTimestamp: jest.fn(() => "SERVER_TIMESTAMP") };
  return { firestore };
});
jest.mock("firebase-functions/logger", () => ({ warn: jest.fn() }));

const { appendIngestionEvents } = require("../ingestionEventWriter");

describe("batched ingestion activity", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockBatchCommit.mockReset().mockResolvedValue(undefined);
  });

  test("assigns deterministic sequence numbers inside a server-timestamp batch", async () => {
    const result = await appendIngestionEvents({
      jobId: "job1",
      caseId: "case1",
      sequenceBase: 1000,
      events: [
        { stage: "STORE", message: "Recovered", fileName: "one.pdf" },
        { stage: "STORE", message: "Recovered", fileName: "two.pdf" },
      ],
    });

    expect(result).toEqual({ written: 2 });
    expect(mockBatchSet).toHaveBeenCalledTimes(2);
    expect(mockBatchSet.mock.calls[0][1]).toMatchObject({ sequence: 1000, fileName: "one.pdf" });
    expect(mockBatchSet.mock.calls[1][1]).toMatchObject({ sequence: 1001, fileName: "two.pdf" });
    expect(mockBatchCommit).toHaveBeenCalledTimes(1);
  });

  test("does not count events from a batch whose commit fails", async () => {
    mockBatchCommit.mockRejectedValueOnce(new Error("commit failed"));

    const result = await appendIngestionEvents({
      jobId: "job1",
      events: [
        { stage: "STORE", message: "Recovered", fileName: "one.pdf" },
        { stage: "STORE", message: "Recovered", fileName: "two.pdf" },
      ],
    });

    expect(result).toEqual({ written: 0 });
    expect(mockBatchSet).toHaveBeenCalledTimes(2);
    expect(mockBatchCommit).toHaveBeenCalledTimes(1);
  });
});