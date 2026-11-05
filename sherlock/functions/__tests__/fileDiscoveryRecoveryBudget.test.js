const {
  discoverAllFiles,
  DEFAULT_MAX_RECOVERY_ENTRY_BYTES,
  DEFAULT_MAX_RECOVERY_TOTAL_BYTES,
} = require("../ingestion/fileDiscovery");

function archiveEntry(path, uncompressedSize) {
  return {
    path,
    type: "File",
    uncompressedSize,
    compressedSize: Math.max(1, Math.floor((uncompressedSize || 1) / 10)),
    buffer: jest.fn(),
  };
}

describe("mixed archive recovery budget", () => {
  test("defers entries after the cumulative uncompressed limit is reached", () => {
    const first = archiveEntry("files/one.pdf", 120);
    const second = archiveEntry("files/two.pdf", 100);

    const files = discoverAllFiles({
      directory: { files: [first, second] },
      maxRecoveryEntryBytes: 200,
      maxRecoveryTotalBytes: 150,
    });

    expect(files[0]).toMatchObject({ entry: first, recoveryDeferredReason: null, recoveryBudgetBytes: 120 });
    expect(files[1]).toMatchObject({ entry: null, recoveryDeferredReason: "archive_uncompressed_limit_exceeded", recoveryBudgetBytes: 0 });
  });

  test("defers a single oversized or unbounded entry before buffering", () => {
    const oversized = archiveEntry("files/huge.bin", 201);
    const unknown = archiveEntry("files/unknown.bin", undefined);

    const files = discoverAllFiles({
      directory: { files: [oversized, unknown] },
      maxRecoveryEntryBytes: 200,
      maxRecoveryTotalBytes: 500,
    });

    expect(files[0]).toMatchObject({ entry: null, recoveryDeferredReason: "entry_uncompressed_limit_exceeded" });
    expect(files[1]).toMatchObject({ entry: null, recoveryDeferredReason: "uncompressed_size_unknown" });
  });

  test("ships conservative defaults for the 2 GiB worker", () => {
    expect(DEFAULT_MAX_RECOVERY_ENTRY_BYTES).toBe(128 * 1024 * 1024);
    expect(DEFAULT_MAX_RECOVERY_TOTAL_BYTES).toBe(256 * 1024 * 1024);
  });
});