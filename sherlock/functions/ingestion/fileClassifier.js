const path = require("path");

const EXTENSION_TYPE_MAP = {
  // Images
  png: "image", jpg: "image", jpeg: "image", webp: "image", gif: "image",
  svg: "image", avif: "image", heic: "image", bmp: "image", tiff: "image", tif: "image",
  // Documents
  pdf: "pdf",
  docx: "document", doc: "document",
  xlsx: "document", xls: "document",
  pptx: "document", ppt: "document",
  // Text / Markup
  txt: "text",
  md: "markdown", markdown: "markdown",
  html: "html", htm: "html",
  xml: "xml",
  // Data
  json: "json",
  csv: "csv",
  yaml: "yaml", yml: "yaml",
  // Code
  js: "code", ts: "code", jsx: "code", tsx: "code",
  py: "code", rb: "code", java: "code", cs: "code", cpp: "code", c: "code", h: "code",
  go: "code", rs: "code", swift: "code", kt: "code",
  php: "code", pl: "code", sh: "code", bash: "code",
  sql: "code", r: "code", scala: "code",
  // Archives
  zip: "archive",
  // Audio / Video
  mp3: "audio", wav: "audio", m4a: "audio", aac: "audio", flac: "audio", ogg: "audio",
  mp4: "video", mov: "video", webm: "video", avi: "video", mkv: "video", m4v: "video",
  // Web
  css: "code", scss: "code", less: "code",
  // Config
  cfg: "text", ini: "text", env: "text", toml: "text",
};

const MIME_TYPE_MAP = {
  "image/png": "image", "image/jpeg": "image", "image/webp": "image",
  "image/gif": "image", "image/svg+xml": "image", "image/avif": "image",
  "image/heic": "image", "image/bmp": "image", "image/tiff": "image",
  "application/pdf": "pdf",
  "text/plain": "text", "text/markdown": "markdown",
  "text/html": "html", "text/xml": "xml", "application/xml": "xml",
  "application/json": "json",
  "text/csv": "csv",
  "text/javascript": "code", "application/javascript": "code",
  "text/x-python": "code", "text/x-java": "code",
  "text/x-c": "code", "text/x-c++": "code",
  "application/zip": "archive",
  "audio/mpeg": "audio", "audio/wav": "audio", "audio/mp4": "audio",
  "video/mp4": "video", "video/quicktime": "video", "video/webm": "video",
};

const PREVIEW_SUPPORTED = {
  image: true,
  text: true, markdown: true, html: true, xml: true,
  json: true, csv: true, yaml: true,
  code: true,
  pdf: false,
  document: false,
  archive: false,
  audio: false,
  video: false,
};

const EXCLUDED_FILES = new Set([
  ".DS_Store",
  "Thumbs.db",
  ".gitkeep",
  ".gitignore",
  ".directory",
  "desktop.ini",
  ".localized",
  "conversation_asset_file_names.json",
  "conversation_asset_file_names (1).json",
]);

const EXCLUDED_PREFIXES = ["__MACOSX/", "._"];

function classifyFile({ fileName, extension, mimeType, path: entryPath }) {
  const ext = (extension || path.extname(fileName || "")).toLowerCase().replace(/^\./, "");
  const name = (fileName || "").toLowerCase();

  const type = (mimeType && MIME_TYPE_MAP[mimeType]) || EXTENSION_TYPE_MAP[ext] || "unknown";

  return {
    type,
    mimeType: mimeType || "",
    extension: ext,
    supportedPreview: Boolean(PREVIEW_SUPPORTED[type]),
  };
}

function shouldExclude({ path, fileName }) {
  const entryPath = path || fileName || "";
  const name = entryPath.split("/").pop().split("\\").pop();
  if (EXCLUDED_FILES.has(name)) return true;
  for (const prefix of EXCLUDED_PREFIXES) {
    if (entryPath.startsWith(prefix)) return true;
  }
  return false;
}

module.exports = { classifyFile, shouldExclude, EXTENSION_TYPE_MAP };
