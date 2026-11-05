jest.mock("../ingestion/artifactPayload", () => ({ resolveTextPayload: jest.fn() }));
jest.mock("../ingestion/recoveryModel", () => ({ parseConversationMessages: jest.fn(() => []) }));

const { nativeSourceForArtifact } = require("../artifactReconstruction");

describe("materialized native recovery source", () => {
  test("reads the recovered object directly instead of reopening the archive", () => {
    const native = nativeSourceForArtifact({
      type: "pdf",
      fileName: "27c9b6.pdf",
      originalFileName: "27c9b6.dat",
      mimeType: "application/pdf",
      checksum: "abc123",
      sizeBytes: 42,
      storagePath: "users/u/projects/p/sources/s/recovered/a/27c9b6.pdf",
      sourceStoragePath: "users/u/projects/p/sources/s/export.zip",
      archivePosition: "attachments/27c9b6.dat",
      recovery: { status: "materialized" },
    });

    expect(native).toMatchObject({
      storagePath: "users/u/projects/p/sources/s/recovered/a/27c9b6.pdf",
      archivePosition: null,
      provenanceArchivePosition: "attachments/27c9b6.dat",
      provenanceStoragePath: "users/u/projects/p/sources/s/export.zip",
      displayFileName: "27c9b6.pdf",
      materialized: true,
    });
  });

  test("keeps the legacy archive reconstruction fallback for old artifacts", () => {
    const native = nativeSourceForArtifact({
      type: "pdf",
      fileName: "27c9b6.pdf",
      originalFileName: "27c9b6.dat",
      mimeType: "application/pdf",
      storagePath: "users/u/projects/p/sources/s/export.zip",
      sourceStoragePath: "users/u/projects/p/sources/s/export.zip",
      archivePosition: "attachments/27c9b6.dat",
    });

    expect(native.storagePath).toBe("users/u/projects/p/sources/s/export.zip");
    expect(native.archivePosition).toBe("attachments/27c9b6.dat");
    expect(native.materialized).toBe(false);
  });
});
