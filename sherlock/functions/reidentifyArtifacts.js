/**
 * Re-identify opaque .dat artifacts by downloading source ZIPs from
 * Cloud Storage and running binary signature detection.
 *
 * Set STORAGE_BUCKET env var (recommended) or the script will try to
 * auto-detect from Firebase project config.
 *
 *   set STORAGE_BUCKET=sherlock-xprize.firebasestorage.app
 *
 * Staged workflow:
 *   1. Inspect largest N  (--inspect --limit 10 --largest-first)
 *   2. Validate detection accuracy
 *   3. Expand to largest 50
 *   4. Re-identify full set
 *
 * Usage:
 *   node reidentifyArtifacts.js <uid> <projectId> --inspect --limit 10 --largest-first
 *   node reidentifyArtifacts.js <uid> <projectId> --reidentify --limit 50 --dry-run
 *   node reidentifyArtifacts.js <uid> <projectId> --reidentify
 *   node reidentifyArtifacts.js <uid> <projectId> --reidentify --min-size 1048576
 *
 * Flags:
 *   --inspect          Report-only mode: download, detect, report, no writes
 *   --reidentify       Update artifact type/mimeType/extension/metadata in Firestore
 *   --limit N          Max artifacts to process (default: all)
 *   --min-size N       Minimum sizeBytes (default: 0)
 *   --largest-first    Sort by sizeBytes descending
 *   --dry-run          Preview changes without writing
 */
const admin = require("firebase-admin");
const path = require("path");
const fs = require("fs");
const os = require("os");
const unzipper = require("unzipper");
const { identifyFile } = require("./ingestion/fileSignature");
const { classifyEvidenceClass } = require("./ingestion/evidenceClassifier");

// ── Bucket initialization ──
// Resolve bucket name: env var → Firebase project config → error
const BUCKET_NAME = resolveBucketName();

if (!BUCKET_NAME) {
  console.error("");
  console.error("Storage bucket not found.");
  console.error("Set the STORAGE_BUCKET environment variable and re-run.");
  console.error("");
  console.error('  Windows PowerShell:');
  console.error('    $env:STORAGE_BUCKET = "sherlock-xprize.firebasestorage.app"');
  console.error('');
  console.error('  Windows CMD:');
  console.error('    set STORAGE_BUCKET=sherlock-xprize.firebasestorage.app');
  console.error('');
  console.error('  Or pass --bucket to this script:');
  console.error('    node reidentifyArtifacts.js --bucket sherlock-xprize.firebasestorage.app');
  console.error('');
  process.exit(1);
}

if (!admin.apps.length) {
  admin.initializeApp({ storageBucket: BUCKET_NAME });
}
const db = admin.firestore();
const bucket = admin.storage().bucket(BUCKET_NAME);
const { FieldValue } = require("firebase-admin/firestore");

function resolveBucketName() {
  // 1. Explicit --bucket argument
  const bucketIdx = process.argv.indexOf("--bucket");
  if (bucketIdx !== -1 && bucketIdx + 1 < process.argv.length) {
    return process.argv[bucketIdx + 1];
  }
  // 2. Environment variables (both legacy and modern names)
  if (process.env.FIREBASE_STORAGE_BUCKET) return process.env.FIREBASE_STORAGE_BUCKET;
  if (process.env.STORAGE_BUCKET) return process.env.STORAGE_BUCKET;
  if (process.env.GCLOUD_STORAGE_BUCKET) return process.env.GCLOUD_STORAGE_BUCKET;
  // 3. Try to read from Firebase project config
  try {
    const projectId = process.env.GCLOUD_PROJECT || process.env.GOOGLE_CLOUD_PROJECT;
    if (projectId) {
      // Try modern format first, then legacy
      return `${projectId}.firebasestorage.app`;
    }
  } catch { /* fall through */ }
  return null;
}

const BATCH_SIZE = 500;
const ARGV = process.argv.slice(2);

const UID = ARGV[0];
const PROJECT_ID = ARGV[1];
const INSPECT = ARGV.includes("--inspect");
const REIDENTIFY = ARGV.includes("--reidentify");
const DRY_RUN = ARGV.includes("--dry-run");
const LARGEST_FIRST = ARGV.includes("--largest-first");

function getFlagValue(flag) {
  const idx = ARGV.indexOf(flag);
  if (idx === -1 || idx + 1 >= ARGV.length) return null;
  return parseInt(ARGV[idx + 1], 10);
}

const LIMIT = getFlagValue("--limit");
const MIN_SIZE = getFlagValue("--min-size") || 0;

const MODE = INSPECT ? "inspect" : REIDENTIFY ? "reidentify" : "inspect";

async function main() {
  if (!UID || !PROJECT_ID) {
    console.error("Usage: node reidentifyArtifacts.js <uid> <projectId> [--inspect|--reidentify] [--limit N] [--min-size N] [--largest-first] [--dry-run]");
    process.exit(1);
  }

  console.log(`Mode: ${MODE}${DRY_RUN ? " (DRY RUN)" : ""}`);
  console.log(`UID: ${UID}, Project: ${PROJECT_ID}`);
  if (LIMIT) console.log(`Limit: ${LIMIT}`);
  if (MIN_SIZE) console.log(`Min size: ${MIN_SIZE} bytes`);
  if (LARGEST_FIRST) console.log("Order: largest first");
  console.log("");

  const artifactsRef = db
    .collection("users")
    .doc(UID)
    .collection("projects")
    .doc(PROJECT_ID)
    .collection("artifacts");

  // ── Query candidates ──
  // Candidates: type=unknown OR extension=dat
  // Firestore doesn't support OR, so we query type=unknown (most selective)
  let query = artifactsRef.where("type", "==", "unknown");
  const totalSnap = await query.count().get();
  const totalCandidates = totalSnap.data().count;
  console.log(`Total unknown-type artifacts: ${totalCandidates}`);

  if (totalCandidates === 0) {
    // Fallback: query by extension
    query = artifactsRef.where("extension", "==", "dat");
    const extSnap = await query.count().get();
    const extCount = extSnap.data().count;
    console.log(`Total .dat extension artifacts: ${extCount}`);
    if (extCount === 0) {
      console.log("No candidates found. Exiting.");
      return;
    }
  }

  // ── Fetch all candidates ──
  let candidates = [];
  let offset = 0;
  while (true) {
    const snap = await query.limit(BATCH_SIZE).offset(offset).get();
    if (snap.empty) break;
    for (const doc of snap.docs) {
      const d = doc.data();
      candidates.push({
        id: doc.id,
        type: d.type,
        provider: d.provider,
        fileName: d.fileName,
        extension: d.extension,
        mimeType: d.mimeType,
        sizeBytes: d.sizeBytes || 0,
        sourceStoragePath: d.sourceStoragePath,
        archivePosition: d.archivePosition,
        storagePath: d.storagePath,
        sourceId: d.sourceId,
        sourceFileName: d.sourceFileName,
        title: d.title,
        evidenceClass: d.evidenceClass,
      });
    }
    offset += BATCH_SIZE;
    if (offset >= totalCandidates) break;
    console.log(`  Fetched ${candidates.length}/${totalCandidates}...`);
  }

  // Filter by min-size
  if (MIN_SIZE > 0) {
    candidates = candidates.filter((c) => c.sizeBytes >= MIN_SIZE);
    console.log(`After min-size filter: ${candidates.length}`);
  }

  // Sort
  if (LARGEST_FIRST) {
    candidates.sort((a, b) => (b.sizeBytes || 0) - (a.sizeBytes || 0));
  }

  // Limit
  const working = LIMIT ? candidates.slice(0, LIMIT) : candidates;
  console.log(`Processing ${working.length} artifacts\n`);

  // ── Process each candidate ──
  let classified = 0;
  let errors = 0;
  let skipped = 0;

  // Cache opened ZIPs by sourceStoragePath to avoid re-downloading
  const zipCache = new Map();

  for (let i = 0; i < working.length; i++) {
    const art = working[i];
    const label = `[${i + 1}/${working.length}] ${art.id || art.fileName}`;

    if (!art.sourceStoragePath || !art.archivePosition) {
      console.log(`${label} ⚠ No storage path or archive position, skipping`);
      skipped++;
      continue;
    }

    process.stdout.write(`${label} (${formatBytes(art.sizeBytes)})... `);

    try {
      // Get or open the source archive ZIP
      let zipDir, zipFiles, assetNamesMap, manifestMap;
      const cached = zipCache.get(art.sourceStoragePath);
      if (cached) {
        zipDir = cached.directory;
        zipFiles = cached.files || [];
        assetNamesMap = cached.assetNamesMap;
        manifestMap = cached.manifestMap;
      } else {
        const tempDir = os.tmpdir();
        const localZip = path.join(tempDir, `reidentify_${Date.now()}_${path.basename(art.sourceStoragePath)}`);
        try {
          await bucket.file(art.sourceStoragePath).download({ destination: localZip });
          zipDir = await unzipper.Open.file(localZip);
          const zipFiles = zipDir.files || [];
          const assetNamesMap = extractAssetNamesMap(zipFiles);
          const manifestMap = extractManifestMap(zipFiles);
          zipCache.set(art.sourceStoragePath, { directory: zipDir, files: zipFiles, assetNamesMap, manifestMap, tempPath: localZip });
        } catch (e) {
          console.log(`⚠ Cannot open archive (${e.message}) — the source may not be a ZIP`);
          // Fall back: read the raw file from disk and detect directly
          try {
            const rawBuffer = fs.readFileSync(localZip);
            const rawDetect = identifyFile(rawBuffer, { extension: art.extension, mimeType: art.mimeType });
            console.log(` raw detect: ${rawDetect.detectedType || "unknown"}`);
            if (REIDENTIFY && !DRY_RUN && rawDetect.confidence > 0.3) {
              const upd = { "metadata.detector": rawDetect.detector, "metadata.detectionConfidence": rawDetect.confidence, "metadata.reidentifiedAt": FieldValue.serverTimestamp() };
              if (rawDetect.detectedType && rawDetect.detectedType !== "unknown") upd.type = rawDetect.detectedType;
              if (rawDetect.mimeType) upd.mimeType = rawDetect.mimeType;
              if (rawDetect.extension && rawDetect.extension !== "dat") upd.extension = rawDetect.extension;
              const evidenceArtifact = { type: upd.type || art.type, provider: art.provider, fileName: art.fileName, name: art.title, extension: upd.extension || art.extension, archivePosition: art.archivePosition, path: art.archivePosition, relationType: art.relationType, charCount: art.charCount, messageCount: art.messageCount, sizeBytes: art.sizeBytes };
              upd.evidenceClass = classifyEvidenceClass(evidenceArtifact).evidenceClass;
              // Fallback display name recovery (no ZIP available)
              const simpleName = recoverFallbackName(art);
              if (simpleName) upd.displayName = simpleName;
              if (upd.displayName) upd["metadata.displayNameMethod"] = "fallback";
              await artifactsRef.doc(art.id).update(upd);
            }
            classified++;
          } catch (fallbackErr) {
            console.log(`⚠ Raw fallback also failed: ${fallbackErr.message}`);
            errors++;
          }
          continue;
        }
      }

      // Guard: ZIP must have a files array
      if (!zipDir || !Array.isArray(zipDir.files) || zipDir.files.length === 0) {
        console.log("⚠ Archive has no file entries (corrupted or unsupported format)");
        skipped++;
        continue;
      }

      // Find the specific entry by archivePosition
      const files = zipDir.files;
      let targetEntry = files.find((f) => f.path === art.archivePosition);

      // Fallback: match by fileName
      if (!targetEntry) {
        const fileName = art.fileName || path.basename(art.archivePosition);
        targetEntry = files.find((f) => path.basename(f.path) === fileName);
      }
      if (!targetEntry) {
        console.log("⚠ Entry not found");
        skipped++;
        continue;
      }

      const fileBuffer = await targetEntry.buffer();
      const hex64 = fileBuffer.slice(0, Math.min(fileBuffer.length, 64)).toString("hex");

      // Run signature detection
      const detection = identifyFile(fileBuffer, {
        extension: art.extension,
        mimeType: art.mimeType,
      });

      const oldType = art.type || "unknown";
      const newType = detection.detectedType;
      const signature = deriveSignature(detection);

      const changed = newType !== oldType && oldType !== "unknown" ? "⚠ OVERRIDE" : newType !== "unknown" ? "✅" : "❌ UNKNOWN";

      console.log(`\n${changed} ${newType} (${detection.mimeType || "no MIME"})`);
      console.log(`       id:   ${art.id}`);
      console.log(`       path: ${art.sourceStoragePath}`);
      console.log(`       zip:  ${art.archivePosition}`);
      console.log(`       file: ${art.fileName || art.title || "unrecoverable"}`);
      console.log(`       size: ${formatBytes(art.sizeBytes)} (${art.sizeBytes} B)`);
      console.log(`       hex:  ${hex64}`);
      console.log(`       ┌─ detector path ──────────────────────────────────────────┐`);
      console.log(`       │ signal:  ${detection.detector}`);
      console.log(`       │   ↓`);
      console.log(`       │ match:   ${signature}`);
      console.log(`       │   ↓`);
      console.log(`       │ mime:    ${detection.mimeType || "none"}`);
      console.log(`       │   ↓`);
      console.log(`       │ type:    ${newType}`);
      console.log(`       │   ↓`);
      console.log(`       │ extent:  ${detection.extension || art.extension}`);
      console.log(`       └──────────────────────────────────────────────────────────┘`);
      console.log(`       confidence: ${detection.confidence}`);

      // Write to Firestore if reidentify mode and not dry-run
      if (REIDENTIFY && !DRY_RUN && detection.confidence > 0.3) {
        const updateData = {};
        if (detection.detectedType && detection.detectedType !== "unknown") {
          updateData.type = detection.detectedType;
        }
        if (detection.mimeType) {
          updateData.mimeType = detection.mimeType;
        }
        if (detection.extension && detection.extension !== "dat") {
          updateData.extension = detection.extension;
        }
        updateData["metadata.detector"] = detection.detector || "reidentify";
        updateData["metadata.detectionConfidence"] = detection.confidence;
        updateData["metadata.reidentifiedAt"] = FieldValue.serverTimestamp();

        // Recalculate evidenceClass based on updated type/extension
        const evidenceArtifact = { type: updateData.type || art.type, provider: art.provider, fileName: art.fileName, name: art.title, extension: updateData.extension || art.extension, archivePosition: art.archivePosition, path: art.archivePosition, relationType: art.relationType, charCount: art.charCount, messageCount: art.messageCount, sizeBytes: art.sizeBytes };
        updateData.evidenceClass = classifyEvidenceClass(evidenceArtifact).evidenceClass;

        // Recover human-readable display name
        const nameResult = recoverDisplayName(art, { assetNamesMap, manifestMap, zipFiles });
        if (nameResult) {
          updateData.displayName = nameResult.displayName;
          if (nameResult.originalFileName != null) updateData.originalFileName = nameResult.originalFileName;
          updateData["metadata.displayNameMethod"] = nameResult.method;
          updateData["metadata.displayNameRecoveredAt"] = FieldValue.serverTimestamp();
        }

        try {
          await artifactsRef.doc(art.id).update(updateData);
          console.log(`       → Firestore updated (type: ${oldType} → ${detection.detectedType}, ec: ${updateData.evidenceClass})`);
        } catch (e) {
          console.log(`       → Firestore update failed: ${e.message}`);
          errors++;
        }
      } else if (REIDENTIFY && DRY_RUN && detection.confidence > 0.3) {
        const ecArtifact = { type: detection.detectedType || art.type, provider: art.provider, fileName: art.fileName, name: art.title, extension: detection.extension || art.extension, archivePosition: art.archivePosition, path: art.archivePosition, relationType: art.relationType, charCount: art.charCount, messageCount: art.messageCount, sizeBytes: art.sizeBytes };
        const newEc = classifyEvidenceClass(ecArtifact).evidenceClass;
        console.log(`       → WOULD update: type ${oldType} → ${detection.detectedType}, ext ${art.extension} → ${detection.extension || art.extension}, ec: ${art.evidenceClass || "?"} → ${newEc}`);
      }

      classified++;
    } catch (e) {
      console.log(`⚠ Error: ${e.message}`);
      errors++;
    }
  }

  // ── Cleanup temp files ──
  for (const [key, cached] of zipCache) {
    try { fs.unlinkSync(cached.tempPath); } catch { /* ignore */ }
  }

  // ── Summary ──
  console.log("\n═══ Summary ═══");
  console.log(`Processed: ${classified}`);
  console.log(`Skipped:   ${skipped}`);
  console.log(`Errors:    ${errors}`);

  // Count final types
  const typeCounts = {};
  offset = 0;
  while (true) {
    const snap = await artifactsRef.where("type", "==", "unknown").limit(BATCH_SIZE).offset(offset).get();
    if (snap.empty) break;
    for (const doc of snap.docs) {
      const d = doc.data();
      const t = d.type || "unknown";
      typeCounts[t] = (typeCounts[t] || 0) + 1;
    }
    offset += BATCH_SIZE;
  }
  // Also count other types
  const totalSnap2 = await artifactsRef.count().get();
  const totalAll = totalSnap2.data().count;
  console.log(`\nRemaining unknown: ${Object.values(typeCounts).reduce((s, c) => s + c, 0)} of ${totalAll} total`);
}

/**
 * Derive a human-readable signature name from a detection result.
 */
function deriveSignature(detection) {
  if (!detection || detection.detectedType === "unknown") return "—";
  const { detector, mimeType, extension } = detection;

  if (detector === "magic-bytes") {
    const sigMap = {
      "image/png": "PNG", "image/jpeg": "JPEG", "image/gif": "GIF",
      "image/bmp": "BMP", "image/tiff": "TIFF", "image/webp": "RIFF/WEBP",
      "audio/wav": "RIFF/WAVE", "video/x-msvideo": "RIFF/AVI ",
      "audio/mpeg": "MP3/ID3", "audio/flac": "FLAC", "audio/ogg": "OGG",
      "video/webm": "WebM", "video/mp4": "ftyp/MP4", "audio/mp4": "ftyp/M4A",
      "video/3gpp": "ftyp/3GP", "audio/x-aiff": "AIFF",
      "image/svg+xml": "SVG text", "text/html": "HTML text",
      "text/xml": "XML text", "application/json": "JSON text",
      "text/markdown": "Markdown text", "application/x-yaml": "YAML text",
      "text/csv": "CSV text", "application/pdf": "PDF",
      "application/zip": "PKZIP (archive)",
    };
    return sigMap[mimeType] || extension?.toUpperCase() || mimeType?.split("/")[1] || "binary";
  }
  if (detector === "zip-inspect") {
    const subtype = {
      docx: "PKZIP/DOCX", xlsx: "PKZIP/XLSX", pptx: "PKZIP/PPTX",
      odt: "PKZIP/ODT", apk: "PKZIP/APK", jar: "PKZIP/JAR",
    };
    return subtype[extension] || "PKZIP/" + (extension || "ZIP").toUpperCase();
  }
  if (detector === "mime-hint") return "manifest MIME";
  if (detector === "filename") return "filename fallback";
  return detector;
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let val = bytes;
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024;
    i++;
  }
  return `${val.toFixed(1)} ${units[i]}`;
}

/* ─── Display Name Recovery ─── */

function extractAssetNamesMap(zipFiles) {
  if (!zipFiles || !zipFiles.length) return null;
  const entry = zipFiles.find(
    (f) => path.basename(f.path).toLowerCase() === "conversation_asset_file_names.json"
  );
  if (!entry) return null;
  try {
    const content = entry.buffer ? entry.buffer.toString("utf-8") : null;
    if (!content) return null;
    const parsed = JSON.parse(content);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
  } catch {}
  return null;
}

function extractManifestMap(zipFiles) {
  if (!zipFiles || !zipFiles.length) return null;
  const entry = zipFiles.find(
    (f) => path.basename(f.path).toLowerCase() === "export_manifest.json"
  );
  if (!entry) return null;
  try {
    const content = entry.buffer ? entry.buffer.toString("utf-8") : null;
    if (!content) return null;
    const parsed = JSON.parse(content);
    const map = {};
    if (parsed.files && Array.isArray(parsed.files)) {
      for (const f of parsed.files) {
        if (f.original_name || f.originalName || f.name || f.fileName) {
          const key = f.id || f.file_name || f.name || "";
          const val = f.original_name || f.originalName || f.name || f.fileName || "";
          if (key && val) map[key] = val;
        }
      }
    }
    return Object.keys(map).length > 0 ? map : null;
  } catch {}
  return null;
}

function recoverDisplayName(art, { assetNamesMap, manifestMap, zipFiles }) {
  if (assetNamesMap) {
    const fromAssetNames = lookupAssetName(art, assetNamesMap);
    if (fromAssetNames) {
      return { displayName: fromAssetNames, originalFileName: fromAssetNames, method: "conversation_asset_file_names.json" };
    }
  }

  if (manifestMap) {
    const fromManifest = lookupManifestName(art, manifestMap);
    if (fromManifest) {
      return { displayName: fromManifest, originalFileName: fromManifest, method: "export_manifest.json" };
    }
  }

  if (zipFiles && art.archivePosition) {
    const embedded = tryEmbeddedMetadata(art, zipFiles);
    if (embedded) {
      return { displayName: embedded, originalFileName: null, method: "embedded metadata" };
    }
  }

  if (art.archivePosition) {
    const zipName = path.basename(art.archivePosition);
    if (zipName && !isOpaqueName(zipName)) {
      return { displayName: zipName, originalFileName: null, method: "archive path" };
    }
  }

  const fallback = recoverFallbackName(art);
  if (fallback) {
    return { displayName: fallback, originalFileName: null, method: "fallback" };
  }

  return null;
}

function recoverFallbackName(art) {
  if (art.type && art.type !== "unknown") {
    const idx = art.conversationIndex != null ? ` #${art.conversationIndex}` : "";
    return `Recovered ${capitalize(art.type)}${idx}`;
  }
  return null;
}

function recoverSimpleFallbackName(art) {
  if (art.archivePosition) {
    const base = path.basename(art.archivePosition);
    if (base && !isOpaqueName(base)) return base;
  }
  return recoverFallbackName(art);
}

function lookupAssetName(art, assetNamesMap) {
  const id = art.id || "";
  const archivePos = art.archivePosition || "";

  if (assetNamesMap[archivePos]) return assetNamesMap[archivePos];

  const assetMatch = id.match(/_conv_\d+_(.+)$/);
  if (assetMatch) {
    const assetRef = assetMatch[1];
    if (assetNamesMap[assetRef]) return assetNamesMap[assetRef];
    for (const [key, val] of Object.entries(assetNamesMap)) {
      if (assetRef.startsWith(key) || key.startsWith(assetRef)) return val;
    }
  }

  const pathMatch = archivePos.match(/[\\/](asset_\d+)/);
  if (pathMatch && assetNamesMap[pathMatch[1]]) return assetNamesMap[pathMatch[1]];

  const currentName = art.fileName || art.title || "";
  for (const val of Object.values(assetNamesMap)) {
    if (currentName === val) return val;
  }

  return null;
}

function lookupManifestName(art, manifestMap) {
  const id = art.id || "";
  const archivePos = art.archivePosition || "";
  const fileName = art.fileName || "";

  if (manifestMap[id]) return manifestMap[id];
  if (archivePos && manifestMap[archivePos]) return manifestMap[archivePos];
  if (archivePos) {
    const base = path.basename(archivePos);
    if (manifestMap[base]) return manifestMap[base];
  }
  if (fileName && manifestMap[fileName]) return manifestMap[fileName];

  for (const val of Object.values(manifestMap)) {
    if (val === fileName || val === archivePos) return val;
  }

  return null;
}

function tryEmbeddedMetadata(art, zipFiles) {
  if (!art.archivePosition) return null;
  const targetEntry = zipFiles.find((f) => f.path === art.archivePosition);
  if (!targetEntry) return null;

  const ext = (art.extension || path.extname(art.archivePosition)).toLowerCase();

  if (ext === ".pdf") {
    try {
      const text = targetEntry.buffer ? targetEntry.buffer.toString("latin1").slice(0, 4096) : "";
      const infoMatch = text.match(/\/Title\s*\(([^)]*)\)/i);
      if (infoMatch && infoMatch[1]) {
        const title = infoMatch[1].replace(/\\\(/g, "(").replace(/\\\)/g, ")").replace(/\\n/g, " ").trim();
        if (title && title.length > 0 && title.length < 200) return title;
      }
    } catch {}
  }

  if ([".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"].includes(ext)) {
    try {
      const text = targetEntry.buffer ? targetEntry.buffer.toString("utf-8") : "";
      const titleMatch = text.match(/<dc:title[^>]*>([^<]+)<\/dc:title>/i);
      if (titleMatch && titleMatch[1]) {
        const title = titleMatch[1].trim();
        if (title && title.length > 0 && title.length < 200) return title;
      }
    } catch {}
  }

  return null;
}

function isOpaqueName(name) {
  const base = path.basename(name, path.extname(name));
  const opaquePatterns = [
    /^file_\d+$/i,
    /^asset_\d+$/i,
    /^[a-f0-9]{16,}$/i,
    /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i,
    /^conv_\d+$/i,
    /^untitled$/i,
  ];
  return opaquePatterns.some((p) => p.test(base));
}

function capitalize(str) {
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
