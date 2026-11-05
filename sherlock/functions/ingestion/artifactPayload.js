const crypto = require("crypto");
const zlib = require("zlib");

const INLINE_TEXT_MAX_BYTES = 700 * 1024;
const PREVIEW_TEXT_MAX_CHARS = 4000;

function byteLength(text) {
  return Buffer.byteLength(String(text || ""), "utf8");
}

function sha256Hex(text) {
  return crypto.createHash("sha256").update(String(text || ""), "utf8").digest("hex");
}

function previewText(text, maxChars = PREVIEW_TEXT_MAX_CHARS) {
  return String(text || "").slice(0, maxChars);
}

function safePathSegment(value) {
  return String(value || "unknown")
    .replace(/[^a-zA-Z0-9._-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 160) || "unknown";
}

function payloadStoragePath({ uid, projectId, ownerType, ownerId, fieldName }) {
  return [
    "users",
    safePathSegment(uid),
    "projects",
    safePathSegment(projectId),
    "payloads",
    safePathSegment(ownerType),
    safePathSegment(ownerId),
    `${safePathSegment(fieldName)}.txt.gz`
  ].join("/");
}

function buildPayloadDescriptor({ storagePath, fieldName, charLength, byteLength: bytes, compressedBytes, hash }) {
  return {
    type: "cloud_storage",
    provider: "firebase_storage",
    storagePath,
    fieldName,
    contentType: "text/plain; charset=utf-8",
    contentEncoding: "gzip",
    charLength,
    byteLength: bytes,
    compressedBytes,
    hash
  };
}

async function uploadBuffer(file, buffer, options) {
  if (typeof file.createWriteStream === "function") {
    await new Promise((resolve, reject) => {
      const stream = file.createWriteStream({
        ...options,
        resumable: true
      });
      stream.on("error", reject);
      stream.on("finish", resolve);
      stream.end(buffer);
    });
    return;
  }

  await file.save(buffer, options);
}

async function prepareTextPayload({
  bucket,
  uid,
  projectId,
  ownerType,
  ownerId,
  fieldName = "extractedContent",
  text,
  inlineMaxBytes = INLINE_TEXT_MAX_BYTES
}) {
  const value = String(text || "");
  const bytes = byteLength(value);
  const chars = value.length;
  const hash = sha256Hex(value);
  const preview = previewText(value);

  const common = {
    previewText: preview,
    previewLength: preview.length,
    payloadByteLength: bytes,
    payloadCharLength: chars,
    payloadHash: hash
  };

  if (bytes <= inlineMaxBytes) {
    return {
      externalized: false,
      fields: {
        ...common,
        [fieldName]: value
      }
    };
  }

  if (!bucket || typeof bucket.file !== "function") {
    throw new Error(`Cannot externalize ${fieldName}; storage bucket is unavailable.`);
  }

  const storagePath = payloadStoragePath({ uid, projectId, ownerType, ownerId, fieldName });
  const compressed = zlib.gzipSync(Buffer.from(value, "utf8"));
  await uploadBuffer(bucket.file(storagePath), compressed, {
    resumable: false,
    metadata: {
      contentType: "application/gzip",
      metadata: {
        fieldName,
        ownerType,
        ownerId,
        payloadHash: hash,
        originalByteLength: String(bytes),
        originalCharLength: String(chars),
        contentEncoding: "gzip"
      }
    }
  });

  const descriptor = buildPayloadDescriptor({
    storagePath,
    fieldName,
    charLength: chars,
    byteLength: bytes,
    compressedBytes: compressed.length,
    hash
  });

  return {
    externalized: true,
    fields: {
      ...common,
      contentLocation: descriptor,
      payloads: {
        [fieldName]: descriptor
      },
      contentExternalized: true
    }
  };
}

async function readStoragePayload(descriptor, bucket) {
  if (!descriptor?.storagePath) return "";
  let storageBucket = bucket;
  if (!storageBucket) {
    const { getStorage } = require("firebase-admin/storage");
    storageBucket = getStorage().bucket();
  }
  const [buffer] = await storageBucket.file(descriptor.storagePath).download();
  const raw = descriptor.contentEncoding === "gzip" ? zlib.gunzipSync(buffer) : buffer;
  const text = raw.toString("utf8");
  if (descriptor.hash && sha256Hex(text) !== descriptor.hash) {
    throw new Error(`Payload hash mismatch for ${descriptor.storagePath}`);
  }
  return text;
}

async function resolveTextPayload(data, { fieldName = "extractedContent", bucket } = {}) {
  if (!data) return "";
  if (typeof data[fieldName] === "string") return data[fieldName];

  const descriptor = data.payloads?.[fieldName] || (
    data.contentLocation?.fieldName === fieldName ? data.contentLocation : null
  );
  if (descriptor?.storagePath) {
    return readStoragePayload(descriptor, bucket);
  }

  return String(data.previewText || data.contentPreview || data.preview || "");
}

function reconstructTextPayload(data, opts) {
  return resolveTextPayload(data, opts);
}

module.exports = {
  INLINE_TEXT_MAX_BYTES,
  PREVIEW_TEXT_MAX_CHARS,
  byteLength,
  sha256Hex,
  previewText,
  payloadStoragePath,
  prepareTextPayload,
  resolveTextPayload,
  reconstructTextPayload
};
