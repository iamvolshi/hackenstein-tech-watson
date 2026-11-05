const path = require("path");

const PREVIEW_MAX_CHARS = 4000;
const PREVIEW_SNIPPET_LINES = 10;

function extractPreview({ type, buffer, fileName, extension }) {
  if (!buffer) {
    return { preview: "", charCount: 0, metadata: {} };
  }

  switch (type) {
    case "image":
      return extractImagePreview(buffer, fileName);
    case "text":
    case "markdown":
    case "html":
    case "xml":
    case "code":
    case "yaml":
      return extractTextPreview(buffer, type);
    case "json":
      return extractJsonPreview(buffer);
    case "csv":
      return extractCsvPreview(buffer);
    case "pdf":
      return extractPdfPreview(buffer, fileName);
    case "document":
      return extractDocumentPreview(buffer, fileName);
    case "archive":
    case "audio":
    case "video":
    default:
      return extractBinaryPreview(buffer, fileName, type);
  }
}

function safeDecode(buffer) {
  try {
    return buffer.toString("utf-8");
  } catch {
    return "";
  }
}

function extractTextPreview(buffer, type) {
  const text = safeDecode(buffer);
  const lines = text.split("\n");
  const snippet = lines.slice(0, PREVIEW_SNIPPET_LINES).join("\n");
  const preview = snippet.length <= PREVIEW_MAX_CHARS ? snippet : snippet.slice(0, PREVIEW_MAX_CHARS) + "...";
  return {
    preview,
    charCount: text.length,
    metadata: {
      lineCount: lines.length,
      encoding: "utf-8",
    },
  };
}

function extractJsonPreview(buffer) {
  const text = safeDecode(buffer);
  let formatted = text;
  let shape = {};
  try {
    const parsed = JSON.parse(text);
    formatted = JSON.stringify(parsed, null, 2);
    if (Array.isArray(parsed)) {
      shape = { kind: "array", length: parsed.length };
      if (parsed.length > 0) {
        shape.elementType = typeof parsed[0];
        shape.sampleKeys = typeof parsed[0] === "object" && parsed[0] ? Object.keys(parsed[0]).slice(0, 10) : [];
      }
    } else if (typeof parsed === "object" && parsed) {
      shape = { kind: "object", keys: Object.keys(parsed).slice(0, 20) };
    } else {
      shape = { kind: typeof parsed };
    }
  } catch {
    shape = { kind: "unparseable" };
  }
  const preview = formatted.length <= PREVIEW_MAX_CHARS ? formatted : formatted.slice(0, PREVIEW_MAX_CHARS) + "...";
  return {
    preview,
    charCount: text.length,
    metadata: { jsonShape: shape },
  };
}

function extractCsvPreview(buffer) {
  const text = safeDecode(buffer);
  const lines = text.split("\n").filter(Boolean);
  const header = lines[0] || "";
  const dataLines = lines.slice(1, 1 + PREVIEW_SNIPPET_LINES);
  const previewLines = [header, ...dataLines].slice(0, PREVIEW_SNIPPET_LINES + 1);
  const preview = previewLines.join("\n");
  return {
    preview: preview.length <= PREVIEW_MAX_CHARS ? preview : preview.slice(0, PREVIEW_MAX_CHARS) + "...",
    charCount: text.length,
    metadata: {
      rowCount: lines.length,
      columnCount: header.split(",").length,
      headerFields: header.split(",").map((f) => f.trim()).filter(Boolean),
    },
  };
}

function extractImagePreview(buffer, fileName) {
  return {
    preview: `[Image: ${fileName || "untitled"}]`,
    charCount: 0,
    metadata: {
      sizeBytes: buffer.length,
      mimeType: guessImageMime(fileName),
      width: null,
      height: null,
    },
  };
}

function extractPdfPreview(buffer, fileName) {
  return {
    preview: `[PDF: ${fileName || "untitled"}]`,
    charCount: 0,
    metadata: {
      sizeBytes: buffer.length,
      mimeType: "application/pdf",
      textExtracted: false,
    },
  };
}

function extractDocumentPreview(buffer, fileName) {
  const ext = path.extname(fileName || "").toLowerCase();
  // Try to extract text from DOCX (ZIP with word/document.xml)
  if (ext === ".docx") {
    try {
      const text = extractDocxText(buffer);
      if (text) {
        const preview = text.length <= PREVIEW_MAX_CHARS ? text : text.slice(0, PREVIEW_MAX_CHARS) + "...";
        return {
          preview,
          charCount: text.length,
          metadata: { textExtracted: true, format: "docx" },
        };
      }
    } catch (e) { /* fall through to placeholder */ }
  }

  return {
    preview: `[Document: ${fileName || "untitled"}]`,
    charCount: 0,
    metadata: {
      sizeBytes: buffer.length,
      textExtracted: false,
    },
  };
}

function extractDocxText(buffer) {
  // DOCX is a ZIP containing word/document.xml with the main text
  // Use simple string search to avoid pulling in a full XML parser
  const str = buffer.toString("latin1");
  const docStart = str.indexOf("word/document.xml");
  if (docStart === -1) return null;

  // Find the XML content after "word/document.xml" header in the local file header
  // The actual XML content is compressed; we need to locate the central directory
  // For simplicity, extract <w:t> elements using a basic regex on the raw buffer
  // This is fragile but works for preview purposes
  try {
    const text = extractTextFromOoxml(buffer);
    return text || null;
  } catch {
    return null;
  }
}

function extractTextFromOoxml(buffer) {
  // Find central directory signature
  const str = buffer.toString("latin1");

  // Try to find word/document.xml content using end-of-central-directory approach
  // Simple approach: scan for <w:t> tags in the decompressed XML portion
  const textSegments = [];
  let searchPos = 0;

  // Look for word/document.xml content by finding the ZIP entry
  const localHeaderSig = Buffer.from([0x50, 0x4B, 0x03, 0x04]);
  let pos = 0;

  while (pos < buffer.length - 30) {
    // Find next local file header
    if (buffer[pos] !== 0x50 || buffer[pos + 1] !== 0x4B ||
        buffer[pos + 2] !== 0x03 || buffer[pos + 3] !== 0x04) {
      pos++;
      continue;
    }

    const fileNameLen = buffer.readUInt16LE(pos + 26);
    const extraLen = buffer.readUInt16LE(pos + 28);
    const dataOffset = pos + 30 + fileNameLen + extraLen;
    const fileName = buffer.toString("latin1", pos + 30, pos + 30 + fileNameLen);

    if (fileName === "word/document.xml") {
      const compressed = buffer.slice(dataOffset);
      try {
        const zlib = require("zlib");
        const xml = zlib.inflateRawSync(compressed);
        const xmlStr = xml.toString("utf-8");
        // Extract text from <w:t> tags
        const wtRegex = /<w:t[^>]*>([^<]+)<\/w:t>/g;
        let match;
        while ((match = wtRegex.exec(xmlStr)) !== null) {
          textSegments.push(match[1]);
        }
      } catch {
        return null;
      }
      break;
    }

    // Skip to next header
    const compressedSize = buffer.readUInt32LE(pos + 18);
    pos = dataOffset + compressedSize;
  }

  return textSegments.length > 0 ? textSegments.join(" ") : null;
}

function extractBinaryPreview(buffer, fileName, type) {
  const label = type.charAt(0).toUpperCase() + type.slice(1);
  return {
    preview: `[${label}: ${fileName || "untitled"}]`,
    charCount: 0,
    metadata: {
      sizeBytes: buffer.length,
    },
  };
}

function guessImageMime(fileName) {
  const ext = path.extname(fileName || "").toLowerCase();
  const mimeMap = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".avif": "image/avif",
    ".bmp": "image/bmp",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
    ".heic": "image/heic",
  };
  return mimeMap[ext] || "image/unknown";
}

module.exports = { extractPreview };
