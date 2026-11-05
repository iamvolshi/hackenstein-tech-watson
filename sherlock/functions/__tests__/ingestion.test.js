const { classifyFile, shouldExclude } = require("../ingestion/fileClassifier");
const { computeContentChecksum, generateFileArtifactId, generateAssetArtifactId } = require("../ingestion/artifactIdentity");
const { extractPreview } = require("../ingestion/previewExtractor");
const { buildFileArtifact, buildAssetArtifact } = require("../ingestion/artifactWriter");

/* ─── fileClassifier ─── */

describe("fileClassifier", () => {
  test("classifyFile returns type for known extensions", () => {
    expect(classifyFile({ fileName: "photo.png", extension: "png" }).type).toBe("image");
    expect(classifyFile({ fileName: "doc.pdf", extension: "pdf" }).type).toBe("pdf");
    expect(classifyFile({ fileName: "notes.txt", extension: "txt" }).type).toBe("text");
    expect(classifyFile({ fileName: "code.js", extension: "js" }).type).toBe("code");
    expect(classifyFile({ fileName: "page.html", extension: "html" }).type).toBe("html");
    expect(classifyFile({ fileName: "data.json", extension: "json" }).type).toBe("json");
    expect(classifyFile({ fileName: "readme.md", extension: "md" }).type).toBe("markdown");
  });

  test("classifyFile returns unknown for unrecognized extensions", () => {
    const result = classifyFile({ fileName: "file.xyz", extension: "xyz" });
    expect(result.type).toBe("unknown");
    expect(result.supportedPreview).toBe(false);
  });

  test("classifyFile uses mimeType when extension is ambiguous", () => {
    const result = classifyFile({ fileName: "file", extension: "", mimeType: "application/pdf" });
    expect(result.type).toBe("pdf");
  });

  test("shouldExclude filters system files", () => {
    expect(shouldExclude({ path: "__MACOSX/foo" })).toBe(true);
    expect(shouldExclude({ path: ".DS_Store" })).toBe(true);
    expect(shouldExclude({ path: "Thumbs.db" })).toBe(true);
    expect(shouldExclude({ path: "normal/file.txt" })).toBe(false);
  });
});

/* ─── artifactIdentity ─── */

describe("artifactIdentity", () => {
  test("computeContentChecksum produces deterministic SHA-256 prefix", () => {
    const a = computeContentChecksum("hello world");
    const b = computeContentChecksum("hello world");
    expect(a).toBe(b);
    expect(a.length).toBe(16);
  });

  test("computeContentChecksum handles buffers", () => {
    const buf = Buffer.from("test content", "utf-8");
    const hash = computeContentChecksum(buf);
    expect(hash.length).toBe(16);
  });

  test("computeContentChecksum differs for different inputs", () => {
    const a = computeContentChecksum("foo");
    const b = computeContentChecksum("bar");
    expect(a).not.toBe(b);
  });

  test("generateFileArtifactId uses relative path when no checksum", () => {
    const id = generateFileArtifactId({ sourceId: "src1", relativePath: "images/photo.png" });
    expect(id).toMatch(/^src1_.+/);
  });

  test("generateFileArtifactId uses checksum when provided", () => {
    const id = generateFileArtifactId({ sourceId: "src1", relativePath: "x", checksum: "abc123def456" });
    expect(id).toBe("src1_abc123def456");
  });

  test("generateAssetArtifactId includes conversation index", () => {
    const id = generateAssetArtifactId({ sourceId: "src1", conversationIndex: "conv_0", assetName: "photo.png" });
    expect(id).toContain("src1_conv_conv_0");
  });
});

/* ─── previewExtractor ─── */

describe("previewExtractor", () => {
  test("extractPreview returns preview for text files", () => {
    const result = extractPreview({
      fileName: "notes.txt",
      extension: "txt",
      mimeType: "text/plain",
      type: "text",
      buffer: Buffer.from("Hello world\nThis is a text file.\n".repeat(100), "utf-8"),
    });
    expect(result.preview.length).toBeLessThanOrEqual(4000);
    expect(result.charCount).toBeGreaterThan(0);
    expect(result.metadata.lineCount).toBeGreaterThan(0);
  });

  test("extractPreview returns metadata for json", () => {
    const result = extractPreview({
      fileName: "data.json",
      extension: "json",
      mimeType: "application/json",
      type: "json",
      buffer: Buffer.from(JSON.stringify({ key: "value", arr: [1, 2, 3] }), "utf-8"),
    });
    expect(result.metadata.jsonShape).toBeDefined();
    expect(result.charCount).toBeGreaterThan(0);
  });

  test("extractPreview handles empty buffer", () => {
    const result = extractPreview({
      fileName: "empty.txt",
      extension: "txt",
      mimeType: "text/plain",
      type: "text",
      buffer: Buffer.from(""),
    });
    expect(typeof result.preview).toBe("string");
  });

  test("extractPreview returns placeholder for images", () => {
    const result = extractPreview({
      fileName: "photo.png",
      extension: "png",
      mimeType: "image/png",
      type: "image",
      buffer: Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    });
    expect(result.preview).toContain("[Image:");
    expect(result.metadata.mimeType).toBe("image/png");
  });

  test("extractPreview returns placeholder for unsupported types", () => {
    const result = extractPreview({
      fileName: "doc.pdf",
      extension: "pdf",
      mimeType: "application/pdf",
      type: "pdf",
      buffer: Buffer.from("PDF content"),
    });
    expect(result.preview).toContain("[PDF:");
    expect(result.charCount).toBe(0);
  });
});

/* ─── artifactWriter ─── */

describe("artifactWriter builders", () => {
  const baseInfo = {
    path: "images/photo.png",
    fileName: "photo.png",
    extension: "png",
    type: "image",
    uncompressedSize: 1024,
  };

  test("buildFileArtifact creates artifact with correct shape", () => {
    const art = buildFileArtifact({
      fileInfo: { ...baseInfo, id: "test_id" },
      preview: { preview: "test", charCount: 10, metadata: { width: 100 } },
      checksum: "abc123",
      sourceId: "src1",
      caseId: "case1",
      sourceFileName: "export.zip",
      sourceStoragePath: "uploads/export.zip",
    });

    expect(art.id).toBe("test_id");
    expect(art.type).toBe("image");
    expect(art.fileName).toBe("photo.png");
    expect(art.extension).toBe("png");
    expect(art.sizeBytes).toBe(1024);
    expect(art.checksum).toBe("abc123");
    expect(art.preview).toBe("test");
    expect(art.metadata.width).toBe(100);
    expect(art.parentArtifactId).toBeNull();
    expect(art.relationType).toBeNull();
  });

  test("buildFileArtifact stores originalFileName and archivePath", () => {
    const art = buildFileArtifact({
      fileInfo: { ...baseInfo, id: "test_id2" },
      preview: null,
      checksum: "def456",
      sourceId: "src1",
    });

    expect(art.originalFileName).toBe("photo.png");
    expect(art.archivePosition).toBe("images/photo.png");
    expect(art.metadata.archivePath).toBe("images/photo.png");
  });

  test("buildFileArtifact preserves real extension in filename", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "docs/report.docx",
        fileName: "report.docx",
        extension: "docx",
        type: "document",
        uncompressedSize: 5000,
        id: "id1",
      },
      preview: null,
      checksum: "a",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("report.docx");
    expect(art.extension).toBe("docx");
    expect(art.originalFileName).toBe("report.docx");
  });

  test("buildFileArtifact appends detected extension for extensionless file", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "files/file_0000000000",
        fileName: "file_0000000000",
        extension: "png",
        type: "image",
        detector: "magic-bytes",
        detectionConfidence: 0.9,
        mimeType: "image/png",
        uncompressedSize: 4096,
        id: "id2",
      },
      preview: null,
      checksum: "b",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("file_0000000000.png");
    expect(art.extension).toBe("png");
    expect(art.originalFileName).toBe("file_0000000000");
  });

  test("buildFileArtifact replaces .dat with detected extension", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "files/file_0000000000.dat",
        fileName: "file_0000000000.dat",
        extension: "png",
        type: "image",
        detector: "magic-bytes",
        detectionConfidence: 0.9,
        mimeType: "image/png",
        uncompressedSize: 4096,
        id: "id3",
      },
      preview: null,
      checksum: "c",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("file_0000000000.png");
    expect(art.extension).toBe("png");
    expect(art.originalFileName).toBe("file_0000000000.dat");
  });

  test("buildFileArtifact falls back to .dat when no detection", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "files/file_0000000000",
        fileName: "file_0000000000",
        extension: "",
        type: "unknown",
        uncompressedSize: 128,
        id: "id4",
      },
      preview: null,
      checksum: "d",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("file_0000000000.dat");
    expect(art.extension).toBe("dat");
    expect(art.type).toBe("unknown");
  });

  test("buildFileArtifact does not append duplicate extension", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "data/file.txt",
        fileName: "file.txt",
        extension: "txt",
        type: "text",
        uncompressedSize: 100,
        id: "id5",
      },
      preview: null,
      checksum: "e",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("file.txt");
    expect(art.fileName).not.toMatch(/\.txt\.txt$/);
    expect(art.extension).toBe("txt");
  });

  test("buildFileArtifact preserves explicit originalFileName param", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "files/unknown",
        fileName: "unknown",
        extension: "jpg",
        type: "image",
        detector: "magic-bytes",
        detectionConfidence: 0.9,
        uncompressedSize: 256,
        id: "id6",
      },
      preview: null,
      checksum: "f",
      sourceId: "s1",
      originalFileName: "original_name_from_archive",
    });

    expect(art.originalFileName).toBe("original_name_from_archive");
  });

  test("buildFileArtifact keeps real extension even when detection differs", () => {
    const art = buildFileArtifact({
      fileInfo: {
        path: "images/photo.jpg",
        fileName: "photo.jpg",
        extension: "jpg",
        type: "image",
        uncompressedSize: 2048,
        id: "id7",
      },
      preview: null,
      checksum: "g",
      sourceId: "s1",
    });

    expect(art.fileName).toBe("photo.jpg");
    expect(art.extension).toBe("jpg");
    expect(art.originalFileName).toBe("photo.jpg");
  });

  test("buildAssetArtifact links to conversation", () => {
    const asset = buildAssetArtifact({
      assetInfo: { ...baseInfo, id: "asset_id", conversationId: "conv0" },
      conversationArtifactId: "src1_conversation_0",
      preview: { preview: "img", charCount: 0, metadata: {} },
      checksum: "def456",
      sourceId: "src1",
    });

    expect(asset.id).toBe("asset_id");
    expect(asset.parentArtifactId).toBe("src1_conversation_0");
    expect(asset.relationType).toBe("attachment");
    expect(asset.conversationId).toBe("conv0");
  });

  test("buildAssetArtifact passes through originalFileName", () => {
    const asset = buildAssetArtifact({
      assetInfo: {
        ...baseInfo, id: "asset_id2", fileName: "file_0000000000",
        extension: "png", detector: "magic-bytes", detectionConfidence: 0.9,
      },
      conversationArtifactId: "src1_conversation_0",
      preview: null,
      checksum: "xyz",
      sourceId: "s1",
      originalFileName: "file_0000000000",
    });

    expect(asset.originalFileName).toBe("file_0000000000");
    expect(asset.fileName).toBe("file_0000000000.png");
    expect(asset.extension).toBe("png");
  });
});

/* ─── evidenceClassifier ─── */

describe("evidenceClassifier", () => {
  const { classifyEvidenceClass } = require("../ingestion/evidenceClassifier");

  /* ── Primary: original types ── */

  test("conversation artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "conversation", provider: "chatgpt" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("image artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "image" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("pdf artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "pdf" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("text artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "text" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("markdown artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "markdown" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("code artifacts are primary", () => {
    const result = classifyEvidenceClass({ type: "code" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("original WAV recording is primary", () => {
    const result = classifyEvidenceClass({ type: "audio", extension: "wav", fileName: "recording.wav" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("original MP3 recording is primary", () => {
    const result = classifyEvidenceClass({ type: "audio", extension: "mp3", fileName: "audio.mp3" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("original MP4 video is primary", () => {
    const result = classifyEvidenceClass({ type: "video", extension: "mp4", fileName: "clip.mp4" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("nested archive entry is primary", () => {
    const result = classifyEvidenceClass({ type: "archive", extension: "zip", fileName: "data.zip" });
    expect(result.evidenceClass).toBe("primary");
  });

  test("original user-authored JSON is primary", () => {
    const result = classifyEvidenceClass({ type: "json", fileName: "user_data.json" });
    expect(result.evidenceClass).toBe("primary");
  });

  /* ── System checks ── */

  test("export_manifest.json is system", () => {
    const result = classifyEvidenceClass({ type: "json", fileName: "export_manifest.json" });
    expect(result.evidenceClass).toBe("system");
  });

  test("conversation_asset_file_names.json is system", () => {
    const result = classifyEvidenceClass({ type: "json", fileName: "conversation_asset_file_names.json" });
    expect(result.evidenceClass).toBe("system");
  });

  test("__MACOSX entries are system", () => {
    const result = classifyEvidenceClass({ type: "unknown", archivePosition: "__MACOSX/foo" });
    expect(result.evidenceClass).toBe("system");
  });

  test("explicit container sourceRole is system", () => {
    const result = classifyEvidenceClass({ type: "archive", fileName: "ChatGPT_chat.zip", metadata: { sourceRole: "container" } });
    expect(result.evidenceClass).toBe("system");
  });

  test("explicit manifest sourceRole is system", () => {
    const result = classifyEvidenceClass({ type: "json", fileName: "manifest.json", metadata: { sourceRole: "manifest" } });
    expect(result.evidenceClass).toBe("system");
  });

  test("generated artifact with no user content is system", () => {
    const result = classifyEvidenceClass({ type: "unknown", metadata: { generated: true }, charCount: 0, sizeBytes: 0 });
    expect(result.evidenceClass).toBe("system");
  });

  /* ── Derived checks ── */

  test("artifact with parentArtifactId is secondary", () => {
    const result = classifyEvidenceClass({ type: "image", fileName: "thumb.png", parentArtifactId: "orig_123" });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("artifact with derivedFrom is secondary", () => {
    const result = classifyEvidenceClass({ type: "text", fileName: "transcript.txt", derivedFrom: "wav_001" });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("artifact with extractionMethod is secondary", () => {
    const result = classifyEvidenceClass({ type: "text", fileName: "extract.txt", metadata: { extractionMethod: "ocr" } });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("artifact with generated metadata and no parent/extraction is system", () => {
    const result = classifyEvidenceClass({ type: "text", fileName: "summary.txt", metadata: { generated: true } });
    expect(result.evidenceClass).toBe("system");
  });

  test("artifact with generated metadata and parentArtifactId is secondary", () => {
    const result = classifyEvidenceClass({ type: "text", fileName: "summary.txt", metadata: { generated: true }, parentArtifactId: "parent_123" });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("artifact with generated metadata and extractionMethod is secondary", () => {
    const result = classifyEvidenceClass({ type: "text", fileName: "summary.txt", metadata: { generated: true, extractionMethod: "summarize" } });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("explicit derived relationType is secondary", () => {
    const result = classifyEvidenceClass({ type: "audio", fileName: "transcript.wav", relationType: "transcribed" });
    expect(result.evidenceClass).toBe("secondary");
  });

  test("generic attachment relationType alone is not secondary", () => {
    const result = classifyEvidenceClass({ type: "image", fileName: "photo.jpg", relationType: "attachment" });
    expect(result.evidenceClass).toBe("primary");
  });

  /* ── .dat file handling ── */

  test("unresolved .dat user file with content is primary", () => {
    const result = classifyEvidenceClass({ type: "unknown", extension: "dat", fileName: "file_0000000000.dat", sizeBytes: 4096 });
    expect(result.evidenceClass).toBe("primary");
  });

  test("generated .dat internal artifact is system", () => {
    const result = classifyEvidenceClass({ type: "unknown", extension: "dat", fileName: "internal.dat", metadata: { generated: true }, charCount: 0, sizeBytes: 0 });
    expect(result.evidenceClass).toBe("system");
  });

  test("operational .dat with sourceRole system is system", () => {
    const result = classifyEvidenceClass({ type: "unknown", extension: "dat", fileName: "op.dat", metadata: { sourceRole: "system" } });
    expect(result.evidenceClass).toBe("system");
  });

  /* ── Fallback behavior ── */

  test("unknown artifact with content defaults to primary", () => {
    const result = classifyEvidenceClass({ type: "unknown", charCount: 50, sizeBytes: 1024 });
    expect(result.evidenceClass).toBe("primary");
  });

  test("unknown artifact with no content defaults to primary", () => {
    const result = classifyEvidenceClass({ type: "unknown", charCount: 0, sizeBytes: 0 });
    expect(result.evidenceClass).toBe("primary");
  });

  test("null input returns system", () => {
    const result = classifyEvidenceClass(null);
    expect(result.evidenceClass).toBe("system");
  });

  /* ── Remaining original type tests ── */

  test("artifact with high charCount is primary", () => {
    const result = classifyEvidenceClass({ type: "unknown", charCount: 500 });
    expect(result.evidenceClass).toBe("primary");
  });
});

/* ─── fileSignature ─── */

describe("fileSignature", () => {
  const { identifyFile } = require("../ingestion/fileSignature");

  function buf(...bytes) {
    return Buffer.from(bytes);
  }

  function bufFromHex(hex) {
    return Buffer.from(hex, "hex");
  }

  test("detects PNG by magic bytes", () => {
    const result = identifyFile(buf(0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A));
    expect(result.detectedType).toBe("image");
    expect(result.mimeType).toBe("image/png");
    expect(result.extension).toBe("png");
    expect(result.detector).toBe("magic-bytes");
  });

  test("detects JPEG by magic bytes", () => {
    const result = identifyFile(buf(0xFF, 0xD8, 0xFF, 0xE0));
    expect(result.detectedType).toBe("image");
    expect(result.mimeType).toBe("image/jpeg");
    expect(result.extension).toBe("jpg");
  });

  test("detects GIF by magic bytes", () => {
    const result = identifyFile(buf(0x47, 0x49, 0x46, 0x38, 0x39, 0x61));
    expect(result.detectedType).toBe("image");
    expect(result.mimeType).toBe("image/gif");
  });

  test("detects PDF by magic bytes", () => {
    const result = identifyFile(buf(0x25, 0x50, 0x44, 0x46));
    expect(result.detectedType).toBe("pdf");
    expect(result.mimeType).toBe("application/pdf");
  });

  test("detects BMP by magic bytes", () => {
    const result = identifyFile(buf(0x42, 0x4D));
    expect(result.detectedType).toBe("image");
  });

  test("detects ZIP and inspects subtype — plain ZIP", () => {
    // Minimal PKZIP local file header with no OOXML indicators
    const result = identifyFile(buf(0x50, 0x4B, 0x03, 0x04));
    expect(result.detectedType).toBe("archive");
    expect(result.extension).toBe("zip");
  });

  test("detects MP3 by ID3 tag", () => {
    const result = identifyFile(buf(0x49, 0x44, 0x33));
    expect(result.detectedType).toBe("audio");
    expect(result.mimeType).toBe("audio/mpeg");
  });

  test("detects FLAC by magic bytes", () => {
    const result = identifyFile(buf(0x66, 0x4C, 0x61, 0x43));
    expect(result.detectedType).toBe("audio");
  });

  test("detects OGG by magic bytes", () => {
    const result = identifyFile(buf(0x4F, 0x67, 0x67, 0x53));
    expect(result.detectedType).toBe("audio");
  });

  test("detects WebM by magic bytes", () => {
    const result = identifyFile(buf(0x1A, 0x45, 0xDF, 0xA3));
    expect(result.detectedType).toBe("video");
  });

  test("detects MP4 via ftyp box", () => {
    // Minimal ftyp box: size 20, "ftyp", brand "isom"
    const ftyp = Buffer.alloc(20);
    ftyp.writeUInt32BE(20, 0);     // box size
    ftyp.write("ftyp", 4, 4);      // box type
    ftyp.write("isom", 8, 4);      // major brand
    const result = identifyFile(ftyp);
    expect(result.detectedType).toBe("video");
    expect(result.mimeType).toBe("video/mp4");
  });

  test("prefers mimeHint over magic bytes", () => {
    const png = buf(0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A);
    const result = identifyFile(png, { mimeHint: "application/pdf" });
    expect(result.detectedType).toBe("pdf");
    expect(result.confidence).toBe(1.0);
    expect(result.detector).toBe("mime-hint");
  });

  test("detects HTML by content", () => {
    const result = identifyFile(Buffer.from("<!DOCTYPE html>\n<html><body>Hello</body></html>"));
    expect(result.detectedType).toBe("html");
  });

  test("detects JSON by content", () => {
    const result = identifyFile(Buffer.from('{"key": "value", "arr": [1, 2, 3]}'));
    expect(result.detectedType).toBe("json");
  });

  test("detects SVG by content", () => {
    const result = identifyFile(Buffer.from('<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"></svg>'));
    expect(result.detectedType).toBe("image");
    expect(result.extension).toBe("svg");
  });

  test("returns unknown for empty buffer", () => {
    const result = identifyFile(Buffer.from([]));
    expect(result.detectedType).toBe("unknown");
    expect(result.confidence).toBe(0);
  });

  test("uses filename fallback for non-.dat known extensions", () => {
    const result = identifyFile(Buffer.from("some random text data"), { extension: "csv" });
    // Should detect as text via content detection first
    expect(result.detectedType).not.toBe("unknown");
  });

  test("ignores filename fallback for .dat extension", () => {
    const result = identifyFile(Buffer.from([0x00, 0x01, 0x02]), { extension: "dat" });
    expect(result.detectedType).toBe("unknown");
    expect(result.confidence).toBe(0);
  });

  test("detects DOCX via ZIP inspection", () => {
    // Simulate a DOCX-like buffer: PK header + "word/document.xml" string
    const buf = Buffer.alloc(1024);
    buf[0] = 0x50; buf[1] = 0x4B; buf[2] = 0x03; buf[3] = 0x04;
    buf.write("word/document.xml", 30);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("document");
    expect(result.extension).toBe("docx");
    expect(result.detector).toBe("zip-inspect");
  });

  test("detects XLSX via ZIP inspection", () => {
    const buf = Buffer.alloc(1024);
    buf[0] = 0x50; buf[1] = 0x4B; buf[2] = 0x03; buf[3] = 0x04;
    buf.write("xl/workbook.xml", 30);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("document");
    expect(result.extension).toBe("xlsx");
  });

  test("detects PPTX via ZIP inspection", () => {
    const buf = Buffer.alloc(1024);
    buf[0] = 0x50; buf[1] = 0x4B; buf[2] = 0x03; buf[3] = 0x04;
    buf.write("ppt/presentation.xml", 30);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("document");
    expect(result.extension).toBe("pptx");
  });

  test("detects TIFF (little-endian)", () => {
    const result = identifyFile(buf(0x49, 0x49, 0x2A, 0x00));
    expect(result.detectedType).toBe("image");
    expect(result.extension).toBe("tiff");
  });

  test("detects TIFF (big-endian)", () => {
    const result = identifyFile(buf(0x4D, 0x4D, 0x00, 0x2A));
    expect(result.detectedType).toBe("image");
    expect(result.extension).toBe("tiff");
  });

  test("ZIP inspection — corrupted/truncated PKZIP falls back to archive", () => {
    // PKZIP magic bytes but content too short to scan for OOXML
    const buf = Buffer.from([0x50, 0x4B, 0x03, 0x04, 0x00, 0x00]);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("archive");
    expect(result.extension).toBe("zip");
    expect(result.detector).toBe("magic-bytes");
    expect(result.confidence).toBeGreaterThanOrEqual(0.8);
  });

  test("ZIP inspection — APK subtype", () => {
    const buf = Buffer.alloc(1024);
    buf[0] = 0x50; buf[1] = 0x4B; buf[2] = 0x03; buf[3] = 0x04;
    buf.write("AndroidManifest.xml", 30);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("archive");
    expect(result.extension).toBe("apk");
    expect(result.detector).toBe("zip-inspect");
  });

  test("RIFF — WAV detection", () => {
    // RIFF header with WAVE format
    const buf = Buffer.alloc(12);
    buf.write("RIFF", 0);
    buf.writeUInt32LE(36, 4);  // file size - 8
    buf.write("WAVE", 8);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("audio");
    expect(result.mimeType).toBe("audio/wav");
  });

  test("RIFF — AVI detection", () => {
    const buf = Buffer.alloc(12);
    buf.write("RIFF", 0);
    buf.writeUInt32LE(36, 4);
    buf.write("AVI ", 8);
    const result = identifyFile(buf);
    expect(result.detectedType).toBe("video");
    expect(result.mimeType).toBe("video/x-msvideo");
  });
});
