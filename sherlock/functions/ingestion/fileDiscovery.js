const path = require("path");
const { classifyFile, shouldExclude } = require("./fileClassifier");

const DEFAULT_MAX_RECOVERY_ENTRY_BYTES = 128 * 1024 * 1024;
const DEFAULT_MAX_RECOVERY_TOTAL_BYTES = 256 * 1024 * 1024;

function normalizeLimit(value, fallback) {
  const numeric = Number(value);
  return Number.isSafeInteger(numeric) && numeric >= 0 ? numeric : fallback;
}

function readUncompressedSize(entry) {
  if (entry?.uncompressedSize == null) return null;
  const numeric = Number(entry.uncompressedSize);
  return Number.isSafeInteger(numeric) && numeric >= 0 ? numeric : null;
}

function discoverAllFiles({
  directory,
  excludeBaseNames = [],
  maxRecoveryEntryBytes = DEFAULT_MAX_RECOVERY_ENTRY_BYTES,
  maxRecoveryTotalBytes = DEFAULT_MAX_RECOVERY_TOTAL_BYTES,
}) {
  if (!directory || !directory.files) return [];

  const results = [];
  const entryLimit = normalizeLimit(maxRecoveryEntryBytes, DEFAULT_MAX_RECOVERY_ENTRY_BYTES);
  const totalLimit = normalizeLimit(maxRecoveryTotalBytes, DEFAULT_MAX_RECOVERY_TOTAL_BYTES);
  let reservedRecoveryBytes = 0;

  for (const entry of directory.files) {
    if (entry.type === "Directory") continue;

    const fileName = path.basename(entry.path);

    if (excludeBaseNames.includes(fileName)) continue;
    if (/^conversations-\d+\.json$/.test(fileName)) continue;
    if (shouldExclude({ path: entry.path })) continue;

    const ext = path.extname(fileName).toLowerCase().replace(/^\./, "");
    const classification = classifyFile({ fileName, extension: ext });
    const uncompressedSize = readUncompressedSize(entry);
    let recoveryDeferredReason = null;

    if (uncompressedSize == null) {
      recoveryDeferredReason = "uncompressed_size_unknown";
    } else if (uncompressedSize > entryLimit) {
      recoveryDeferredReason = "entry_uncompressed_limit_exceeded";
    } else if (reservedRecoveryBytes + uncompressedSize > totalLimit) {
      recoveryDeferredReason = "archive_uncompressed_limit_exceeded";
    } else {
      reservedRecoveryBytes += uncompressedSize;
    }

    results.push({
      path: entry.path,
      fileName,
      extension: ext,
      entry: recoveryDeferredReason ? null : entry,
      uncompressedSize: uncompressedSize ?? 0,
      compressedSize: entry.compressedSize || 0,
      recoveryDeferredReason,
      recoveryBudgetBytes: recoveryDeferredReason ? 0 : uncompressedSize,
      ...classification,
    });
  }

  return results;
}

function categorizeDiscoveredFiles(files) {
  const categorized = { conversations: [], assets: [], other: [] };

  for (const file of files) {
    const name = file.fileName.toLowerCase();
    if (/^conversations?\b/.test(name) && file.extension === "json") {
      categorized.conversations.push(file);
    } else if (file.type === "image" || file.type === "pdf" || file.type === "audio" || file.type === "video") {
      categorized.assets.push(file);
    } else {
      categorized.other.push(file);
    }
  }

  return categorized;
}

module.exports = {
  discoverAllFiles,
  categorizeDiscoveredFiles,
  DEFAULT_MAX_RECOVERY_ENTRY_BYTES,
  DEFAULT_MAX_RECOVERY_TOTAL_BYTES,
  readUncompressedSize,
};