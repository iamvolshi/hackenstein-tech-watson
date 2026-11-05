/**
 * Binary file identification via magic bytes, ZIP content inspection,
 * and text-based format detection.
 */

const path = require("path");

/* ─── Magic byte signatures ─── */

const SIGNATURES = [
  { bytes: [0x89, 0x50, 0x4E, 0x47], offset: 0, mime: "image/png", type: "image", ext: "png", name: "PNG" },
  { bytes: [0xFF, 0xD8, 0xFF], offset: 0, mime: "image/jpeg", type: "image", ext: "jpg", name: "JPEG" },
  { bytes: [0x47, 0x49, 0x46, 0x38], offset: 0, mime: "image/gif", type: "image", ext: "gif", name: "GIF" },
  { bytes: [0x42, 0x4D], offset: 0, mime: "image/bmp", type: "image", ext: "bmp", name: "BMP" },
  { bytes: [0x49, 0x49, 0x2A, 0x00], offset: 0, mime: "image/tiff", type: "image", ext: "tiff", name: "TIFF-LE" },
  { bytes: [0x4D, 0x4D, 0x00, 0x2A], offset: 0, mime: "image/tiff", type: "image", ext: "tiff", name: "TIFF-BE" },
  { bytes: [0x25, 0x50, 0x44, 0x46], offset: 0, mime: "application/pdf", type: "pdf", ext: "pdf", name: "PDF" },
  { bytes: [0x50, 0x4B, 0x03, 0x04], offset: 0, mime: null, type: null, ext: null, name: "PKZIP", handler: "inspectZip" },
  { bytes: [0x49, 0x44, 0x33], offset: 0, mime: "audio/mpeg", type: "audio", ext: "mp3", name: "ID3" },
  { bytes: [0xFF, 0xFB], offset: 0, mime: "audio/mpeg", type: "audio", ext: "mp3", name: "MP3" },
  { bytes: [0xFF, 0xF3], offset: 0, mime: "audio/mpeg", type: "audio", ext: "mp3", name: "MP3" },
  { bytes: [0xFF, 0xF2], offset: 0, mime: "audio/mpeg", type: "audio", ext: "mp3", name: "MP3" },
  { bytes: [0x66, 0x4C, 0x61, 0x43], offset: 0, mime: "audio/flac", type: "audio", ext: "flac", name: "FLAC" },
  { bytes: [0x4F, 0x67, 0x67, 0x53], offset: 0, mime: "audio/ogg", type: "audio", ext: "ogg", name: "OGG" },
  { bytes: [0x1A, 0x45, 0xDF, 0xA3], offset: 0, mime: "video/webm", type: "video", ext: "webm", name: "WebM" },
  { bytes: [0x00, 0x00, 0x00], offset: 0, mime: null, type: null, ext: null, name: "ISO-BMFF", handler: "inspectIsoBmff" },
  { bytes: [0x46, 0x4F, 0x52, 0x4D], offset: 0, mime: "audio/x-aiff", type: "audio", ext: "aiff", name: "AIFF" },
  { bytes: [0x52, 0x49, 0x46, 0x46], offset: 0, mime: null, type: null, ext: null, name: "RIFF" },
];

/* ─── MIME-to-SHERLOCK type mapping for OOXML ─── */

const MIME_TYPE_MAP = {
  "image/png": "image", "image/jpeg": "image", "image/webp": "image",
  "image/gif": "image", "image/bmp": "image", "image/tiff": "image",
  "application/pdf": "pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "document",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "document",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation": "document",
  "application/vnd.oasis.opendocument.text": "document",
  "application/vnd.oasis.opendocument.spreadsheet": "document",
  "application/vnd.oasis.opendocument.presentation": "document",
  "application/msword": "document",
  "application/vnd.ms-excel": "document",
  "application/vnd.ms-powerpoint": "document",
  "application/zip": "archive",
  "audio/mpeg": "audio", "audio/flac": "audio", "audio/ogg": "audio",
  "audio/wav": "audio", "audio/x-aiff": "audio",
  "video/mp4": "video", "video/webm": "video", "video/quicktime": "video",
  "text/plain": "text", "text/html": "html", "text/xml": "xml",
  "application/json": "json", "text/csv": "csv",
  "text/markdown": "markdown",
};

/* ─── Main identification function ─── */

function identifyFile(buffer, options = {}) {
  if (!buffer || buffer.length === 0) {
    return { mimeType: null, detectedType: "unknown", extension: null, confidence: 0, detector: "empty" };
  }

  // Priority 1: explicit MIME metadata (if provided via options)
  if (options.mimeHint && MIME_TYPE_MAP[options.mimeHint]) {
    const type = MIME_TYPE_MAP[options.mimeHint];
    const ext = mimeToExtension(options.mimeHint);
    return {
      mimeType: options.mimeHint,
      detectedType: type,
      extension: ext,
      confidence: 1.0,
      detector: "mime-hint",
    };
  }

  // Priority 2: magic bytes
  const magicResult = detectByMagic(buffer);
  if (magicResult) {
    return magicResult;
  }

  // Priority 2b: text-based detection for non-binary formats
  const textResult = detectTextFormat(buffer, options);
  if (textResult) {
    return textResult;
  }

  // Priority 5: filename fallback (only if extension gives a specific type)
  if (options.extension && options.extension !== "dat" && options.extension !== "unknown") {
    const extType = MIME_TYPE_MAP[options.mimeType] || extensionToType(options.extension);
    if (extType && extType !== "unknown") {
      return {
        mimeType: options.mimeType || extensionToMime(options.extension),
        detectedType: extType,
        extension: options.extension,
        confidence: 0.3,
        detector: "filename",
      };
    }
  }

  return {
    mimeType: null,
    detectedType: "unknown",
    extension: options.extension || null,
    confidence: 0,
    detector: "none",
  };
}

/* ─── Magic byte detection ─── */

function detectByMagic(buffer) {
  for (const sig of SIGNATURES) {
    if (buffer.length < sig.offset + sig.bytes.length) continue;

    let match = true;
    for (let i = 0; i < sig.bytes.length; i++) {
      if (buffer[sig.offset + i] !== sig.bytes[i]) {
        match = false;
        break;
      }
    }

    if (!match) continue;

    // Handle special signatures that need further inspection
    if (sig.handler === "inspectZip") {
      return detectZipType(buffer);
    }
    if (sig.handler === "inspectIsoBmff") {
      return detectIsoBmff(buffer);
    }

    // RIFF-based formats (WebP, WAV, AVI)
    if (sig.name === "RIFF" || (sig.bytes[0] === 0x52 && sig.bytes[1] === 0x49 && sig.bytes[2] === 0x46 && sig.bytes[3] === 0x46)) {
      return detectRiffSubformat(buffer);
    }

    return {
      mimeType: sig.mime,
      detectedType: sig.type,
      extension: sig.ext,
      confidence: 0.9,
      detector: "magic-bytes",
    };
  }

  return null;
}

/* ─── RIFF subformat detection (WebP, WAV, AVI) ─── */

function detectRiffSubformat(buffer) {
  if (buffer.length < 12) return null;
  const fourCC = String.fromCharCode(buffer[8], buffer[9], buffer[10], buffer[11]);
  if (fourCC === "WEBP") {
    return { mimeType: "image/webp", detectedType: "image", extension: "webp", confidence: 0.9, detector: "magic-bytes" };
  }
  if (fourCC === "WAVE") {
    return { mimeType: "audio/wav", detectedType: "audio", extension: "wav", confidence: 0.9, detector: "magic-bytes" };
  }
  if (fourCC === "AVI ") {
    return { mimeType: "video/x-msvideo", detectedType: "video", extension: "avi", confidence: 0.9, detector: "magic-bytes" };
  }
  return null;
}

/* ─── ISO-BMFF / MP4 detection ─── */

function detectIsoBmff(buffer) {
  if (buffer.length < 16) return null;
  // Read first 4 bytes as big-endian box size
  const boxSize = (buffer[0] << 24) | (buffer[1] << 16) | (buffer[2] << 8) | buffer[3];
  if (boxSize < 8 || boxSize > buffer.length) return null;
  // Box type at offset 4
  const boxType = String.fromCharCode(buffer[4], buffer[5], buffer[6], buffer[7]);
  if (boxType !== "ftyp") return null;
  // Read major brand at offset 8
  const brand = String.fromCharCode(buffer[8], buffer[9], buffer[10], buffer[11]);
  const mp4Brands = ["isom", "mp42", "mp41", "avc1", "mp71", "dash", "mmp4"];
  if (mp4Brands.includes(brand)) {
    return { mimeType: "video/mp4", detectedType: "video", extension: "mp4", confidence: 0.9, detector: "magic-bytes" };
  }
  // M4A / M4V
  const audioBrands = ["M4A ", "M4B ", "M4P ", "f4a ", "f4b "];
  if (audioBrands.includes(brand)) {
    return { mimeType: "audio/mp4", detectedType: "audio", extension: "m4a", confidence: 0.9, detector: "magic-bytes" };
  }
  // 3GP
  if (brand.startsWith("3gp")) {
    return { mimeType: "video/3gpp", detectedType: "video", extension: "3gp", confidence: 0.9, detector: "magic-bytes" };
  }
  // Default: treat as MP4
  return { mimeType: "video/mp4", detectedType: "video", extension: "mp4", confidence: 0.8, detector: "magic-bytes" };
}

/* ─── ZIP subtype detection (DOCX, XLSX, PPTX, ODT, JAR, vs plain ZIP) ─── */

function detectZipType(buffer) {
  // Scan first 64KB for OOXML indicators
  const scanLen = Math.min(buffer.length, 65536);
  const str = buffer.toString("latin1", 0, scanLen);

  if (str.includes("word/document.xml") || str.includes("word/_rels/") || str.includes("word/header")) {
    return { mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", detectedType: "document", extension: "docx", confidence: 0.85, detector: "zip-inspect" };
  }
  if (str.includes("xl/workbook.xml") || str.includes("xl/_rels/") || str.includes("xl/sharedStrings")) {
    return { mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", detectedType: "document", extension: "xlsx", confidence: 0.85, detector: "zip-inspect" };
  }
  if (str.includes("ppt/presentation.xml") || str.includes("ppt/_rels/") || str.includes("ppt/slides")) {
    return { mimeType: "application/vnd.openxmlformats-officedocument.presentationml.presentation", detectedType: "document", extension: "pptx", confidence: 0.85, detector: "zip-inspect" };
  }
  if (str.includes("META-INF/") && str.includes("content.xml")) {
    return { mimeType: "application/vnd.oasis.opendocument.text", detectedType: "document", extension: "odt", confidence: 0.85, detector: "zip-inspect" };
  }
  if (str.includes("AndroidManifest.xml") || str.includes("classes.dex")) {
    return { mimeType: "application/vnd.android.package-archive", detectedType: "archive", extension: "apk", confidence: 0.85, detector: "zip-inspect" };
  }
  if (str.includes("META-INF/MANIFEST.MF") || str.includes("META-INF/maven/")) {
    return { mimeType: "application/java-archive", detectedType: "archive", extension: "jar", confidence: 0.85, detector: "zip-inspect" };
  }

  return { mimeType: "application/zip", detectedType: "archive", extension: "zip", confidence: 0.85, detector: "magic-bytes" };
}

/* ─── Text-based format detection ─── */

function detectTextFormat(buffer, options) {
  if (buffer.length === 0) return null;

  // Check if the buffer looks like text (no null bytes in first 512 bytes)
  const sampleLen = Math.min(buffer.length, 512);
  let nullCount = 0;
  for (let i = 0; i < sampleLen; i++) {
    if (buffer[i] === 0) nullCount++;
  }
  const nullRatio = nullCount / sampleLen;
  if (nullRatio > 0.1) return null; // Binary, not text

  const str = buffer.toString("utf-8", 0, Math.min(buffer.length, 4096)).trim();

  // SVG
  if (/^<\?xml\b/.test(str) && /<svg[\s>]/i.test(str)) {
    return { mimeType: "image/svg+xml", detectedType: "image", extension: "svg", confidence: 0.9, detector: "magic-bytes" };
  }
  if (/^<svg[\s>]/i.test(str)) {
    return { mimeType: "image/svg+xml", detectedType: "image", extension: "svg", confidence: 0.85, detector: "magic-bytes" };
  }

  // HTML
  if (/^<!DOCTYPE\s+html/i.test(str) || /^<html[\s>]/i.test(str)) {
    return { mimeType: "text/html", detectedType: "html", extension: "html", confidence: 0.9, detector: "magic-bytes" };
  }

  // XML
  if (/^<\?xml\b/.test(str)) {
    return { mimeType: "text/xml", detectedType: "xml", extension: "xml", confidence: 0.85, detector: "magic-bytes" };
  }

  // JSON (starts with { or [)
  const trimmed = str.trim();
  if ((trimmed.startsWith("{") || trimmed.startsWith("[")) && trimmed.length < 100000) {
    try {
      JSON.parse(trimmed);
      return { mimeType: "application/json", detectedType: "json", extension: "json", confidence: 0.85, detector: "magic-bytes" };
    } catch { /* not valid JSON */ }
  }

  // Markdown (contains markdown headers or formatting)
  if (/^#[ \t]/.test(str) || /^#{2,}[ \t]/.test(str) || /^\*{3,}$/m.test(str)) {
    return { mimeType: "text/markdown", detectedType: "markdown", extension: "md", confidence: 0.7, detector: "magic-bytes" };
  }

  // YAML (starts with --- or key: value patterns)
  if (/^---\s*$/.test(trimmed.split("\n")[0]) || /^[a-zA-Z_][a-zA-Z0-9_]*:\s/.test(str)) {
    return { mimeType: "application/x-yaml", detectedType: "yaml", extension: "yaml", confidence: 0.6, detector: "magic-bytes" };
  }

  // CSV (contains comma-separated values with consistent columns)
  const lines = str.split("\n").filter((l) => l.trim().length > 0);
  if (lines.length >= 2 && lines[0].includes(",")) {
    const colCount = lines[0].split(",").length;
    const consistent = lines.slice(1, Math.min(lines.length, 10)).every((l) => l.split(",").length === colCount);
    if (consistent && colCount >= 2) {
      return { mimeType: "text/csv", detectedType: "csv", extension: "csv", confidence: 0.6, detector: "magic-bytes" };
    }
  }

  // Plain text (no nulls, printable ASCII or UTF-8)
  if (str.length > 20) {
    // Check if mostly printable
    let printable = 0;
    for (let i = 0; i < Math.min(str.length, 256); i++) {
      const code = str.charCodeAt(i);
      if (code >= 32 && code <= 126) printable++;
    }
    const printableRatio = printable / Math.min(str.length, 256);
    if (printableRatio > 0.8 && str.length > 20) {
      // Check for code-like patterns
      if (/\b(function|const|let|var|import|export|class|def|if\s*\()/.test(str)) {
        return { mimeType: "text/plain", detectedType: "code", extension: "txt", confidence: 0.5, detector: "magic-bytes" };
      }
      return { mimeType: "text/plain", detectedType: "text", extension: "txt", confidence: 0.5, detector: "magic-bytes" };
    }
  }

  return null;
}

/* ─── Utility functions ─── */

function extensionToType(ext) {
  const extMap = {
    png: "image", jpg: "image", jpeg: "image", webp: "image", gif: "image", svg: "image", bmp: "image", tiff: "image",
    pdf: "pdf",
    doc: "document", docx: "document", xls: "document", xlsx: "document", ppt: "document", pptx: "document", odt: "document",
    txt: "text", md: "markdown", html: "html", htm: "html", xml: "xml",
    json: "json", csv: "csv", yaml: "yaml", yml: "yaml",
    js: "code", ts: "code", py: "code", rb: "code", java: "code", c: "code", cpp: "code", cs: "code",
    zip: "archive", rar: "archive", "7z": "archive", tar: "archive", gz: "archive",
    mp3: "audio", wav: "audio", flac: "audio", ogg: "audio",
    mp4: "video", webm: "video", mov: "video", avi: "video",
  };
  return extMap[(ext || "").toLowerCase()] || "unknown";
}

function extensionToMime(ext) {
  const mimeMap = {
    png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp",
    gif: "image/gif", svg: "image/svg+xml", bmp: "image/bmp", tiff: "image/tiff",
    pdf: "application/pdf",
    docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    txt: "text/plain", md: "text/markdown", html: "text/html", xml: "text/xml",
    json: "application/json", csv: "text/csv", yaml: "application/x-yaml",
    zip: "application/zip", mp3: "audio/mpeg", mp4: "video/mp4",
  };
  return mimeMap[(ext || "").toLowerCase()] || "application/octet-stream";
}

function mimeToExtension(mime) {
  const map = {
    "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp",
    "image/gif": "gif", "image/bmp": "bmp", "image/tiff": "tiff",
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
    "application/vnd.oasis.opendocument.text": "odt",
    "application/zip": "zip",
    "audio/mpeg": "mp3", "audio/flac": "flac", "audio/ogg": "ogg",
    "video/mp4": "mp4", "video/webm": "webm",
    "text/plain": "txt", "text/html": "html", "text/xml": "xml",
    "application/json": "json", "text/csv": "csv",
    "text/markdown": "md",
  };
  return map[mime] || null;
}

module.exports = { identifyFile, detectZipType, detectIsoBmff };
