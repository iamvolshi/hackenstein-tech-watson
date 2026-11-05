const {
  allocateTranscriptFileName,
  getConversationSpan,
  formatTranscript,
  sanitizeOutputFileName,
  materializeRecoveredArtifact,
  buildRecoveryActivityEvent,
} = require("../ingestion/recoveredFile");

describe("recovered ingestion files", () => {
  test("uses the existing conversation title for a unique transcript filename", () => {
    const usedNames = new Set();
    expect(allocateTranscriptFileName({ title: "Building SHERLOCK", index: 0, usedNames }))
      .toBe("Building_SHERLOCK.txt");
    expect(allocateTranscriptFileName({ title: "Building SHERLOCK", index: 1, usedNames }))
      .toBe("Building_SHERLOCK_2.txt");
    expect(allocateTranscriptFileName({ title: null, index: 2, usedNames }))
      .toBe("conversation_0003.txt");
  });

  test("uses the first and last message timestamps as the conversation span", () => {
    const span = getConversationSpan({
      conversation: { create_time: 1699999000, update_time: 1700000900 },
      messages: [
        { timestamp: 1700000000 },
        { timestamp: 1700000600 },
        { timestamp: 1700000300 },
      ],
    });
    expect(span).toEqual({
      startedAt: "2023-11-14T22:13:20.000Z",
      endedAt: "2023-11-14T22:23:20.000Z",
      durationMs: 600000,
    });
  });

  test("includes every available message timestamp in the physical transcript", () => {
    const text = formatTranscript({
      title: "Timeline Test",
      startedAt: "2023-11-14T22:13:20.000Z",
      endedAt: "2023-11-14T22:18:20.000Z",
      messages: [
        { role: "user", content: "Hello", timestamp: 1700000000 },
        { role: "assistant", content: "Hi", timestamp: 1700000300 },
      ],
    });
    expect(text).toContain("[2023-11-14T22:13:20.000Z] USER\nHello");
    expect(text).toContain("[2023-11-14T22:18:20.000Z] ASSISTANT\nHi");
  });

  test("replaces a dat extension with the detected output extension", () => {
    expect(sanitizeOutputFileName("27c9b6.dat")).toBe("27c9b6.dat");
    expect(sanitizeOutputFileName("27c9b6.pdf")).toBe("27c9b6.pdf");
  });

  test("writes one recovered object and preserves archive provenance", async () => {
    const save = jest.fn().mockResolvedValue(undefined);
    const file = jest.fn(() => ({ save }));
    const bucket = { file };
    const artifact = await materializeRecoveredArtifact({
      bucket,
      uid: "user1",
      projectId: "case1",
      artifactId: "artifact_pdf",
      artifact: {
        id: "artifact_pdf",
        sourceId: "source1",
        type: "pdf",
        fileName: "27c9b6.pdf",
        originalFileName: "27c9b6.dat",
        mimeType: "application/pdf",
        sourceStoragePath: "users/user1/projects/case1/sources/source1/export.zip",
        archivePosition: "attachments/27c9b6.dat",
        recovery: { status: "pending", sourceLabel: "27c9b6.dat" },
        _recoveredBuffer: Buffer.from("%PDF-test"),
      },
    });

    expect(file).toHaveBeenCalledTimes(1);
    expect(file.mock.calls[0][0]).toBe(
      "users/user1/projects/case1/sources/source1/recovered/artifact_pdf/27c9b6.pdf"
    );
    expect(save).toHaveBeenCalledTimes(1);
    expect(artifact.storagePath).toContain("/recovered/artifact_pdf/27c9b6.pdf");
    expect(artifact.sourceStoragePath).toBe("users/user1/projects/case1/sources/source1/export.zip");
    expect(artifact.archivePosition).toBe("attachments/27c9b6.dat");
    expect(artifact._recoveredBuffer).toBeUndefined();
    expect(artifact.recovery).toMatchObject({
      status: "materialized",
      sourceLabel: "27c9b6.dat",
      outputFileName: "27c9b6.pdf",
      renamed: true,
    });

    expect(buildRecoveryActivityEvent(artifact)).toMatchObject({
      stage: "STORE",
      message: "File recovered",
      fileName: "27c9b6.pdf",
      metadata: {
        eventKind: "recovered_file",
        sourceLabel: "27c9b6.dat",
        outputFileName: "27c9b6.pdf",
        renamed: true,
      },
    });
  });
});
