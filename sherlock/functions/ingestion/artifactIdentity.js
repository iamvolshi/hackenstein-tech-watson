const crypto = require("crypto");

const EXISTING_CHECKSUM_LENGTH = 8;

function computeContentChecksum(content) {
  if (typeof content === "string") {
    return crypto.createHash("sha256").update(content, "utf-8").digest("hex").slice(0, 16);
  }
  if (Buffer.isBuffer(content)) {
    return crypto.createHash("sha256").update(content).digest("hex").slice(0, 16);
  }
  return crypto.createHash("sha256").update(String(content || ""), "utf-8").digest("hex").slice(0, 16);
}

function generateFileArtifactId({ sourceId, relativePath, checksum, conversationIndex }) {
  if (conversationIndex != null) {
    return `${sourceId}_file_${conversationIndex}`;
  }
  if (checksum) {
    return `${sourceId}_${checksum}`;
  }
  const pathSegment = relativePath
    .replace(/[^a-zA-Z0-9_\-.]/g, "_")
    .replace(/_{2,}/g, "_")
    .slice(0, 64);
  return `${sourceId}_${pathSegment}`;
}

function generateAssetArtifactId({ sourceId, conversationIndex, assetIndex, assetName }) {
  const namePart = assetName
    ? assetName.replace(/[^a-zA-Z0-9_\-.]/g, "_").slice(0, 32)
    : `asset_${assetIndex}`;
  return `${sourceId}_conv_${conversationIndex}_${namePart}`;
}

function generateRelationshipId({ parentId, childId, relationType }) {
  const hash = crypto.createHash("md5").update(`${parentId}:${childId}:${relationType}`).digest("hex").slice(0, 12);
  return `rel_${hash}`;
}

module.exports = {
  computeContentChecksum,
  generateFileArtifactId,
  generateAssetArtifactId,
  generateRelationshipId,
};
