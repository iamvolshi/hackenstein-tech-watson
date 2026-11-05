/**
 * Recover human-readable display names for artifacts by extracting
 * conversation_asset_file_names.json and export_manifest.json from
 * source ZIP archives in Cloud Storage.
 *
 * Priority:
 *   1. conversation_asset_file_names.json
 *   2. export_manifest.json
 *   3. Embedded document metadata (PDF info dict, Office core.xml)
 *   4. ZIP internal path basename
 *   5. "Recovered {Type} {N}" fallback
 *
 * Usage:
 *   node recoverDisplayNames.js <uid> <projectId> [--source-id <sourceId>]
 *     [--inspect] [--update] [--dry-run] [--limit N] [--largest-first]
 *
 * Flags:
 *   --inspect       Report-only: show what would change, no writes
 *   --update        Write recovered names to Firestore
 *   --dry-run       Preview changes without writing
 *   --limit N       Max artifacts to process
 *   --largest-first Process largest artifacts first
 *   --source-id     Restrict to a single source
 */
const admin = require("firebase-admin");
const path = require("path");
const fs = require("fs");
const os = require("os");
const unzipper = require("unzipper");
const { identifyFile } = require("./ingestion/fileSignature");

const BUCKET_NAME = resolveBucketName();

if (!BUCKET_NAME) {
  console.error("Set STORAGE_BUCKET env var, e.g.:");
  console.error('  $env:STORAGE_BUCKET = "sherlock-xprize.firebasestorage.app"');
  process.exit(1);
}

if (!admin.apps.length) {
  admin.initializeApp({ storageBucket: BUCKET_NAME });
}
const db = admin.firestore();
const bucket = admin.storage().bucket(BUCKET_NAME);
const { FieldValue } = require("firebase-admin/firestore");

const BATCH_SIZE = 500;
const ARGV = process.argv.slice(2);
const UID = ARGV[0];
const PROJECT_ID = ARGV[1];
const INSPECT = ARGV.includes("--inspect");
const UPDATE = ARGV.includes("--update");
const DRY_RUN = ARGV.includes("--dry-run");
const LARGEST_FIRST = ARGV.includes("--largest-first");
const SOURCE_ID_FILTER = getFlagValue("--source-id") || null;

function getFlagValue(flag) {
  const idx = ARGV.indexOf(flag);
  if (idx === -1 || idx + 1 >= ARGV.length) return null;
  return ARGV[idx + 1];
}

const LIMIT = getFlagInt("--limit");
const MODE = UPDATE ? "update" : "inspect";

function getFlagInt(flag) {
  const idx = ARGV.indexOf(flag);
  if (idx === -1 || idx + 1 >= ARGV.length) return null;
  return parseInt(ARGV[idx + 1], 10);
}

function resolveBucketName() {
  const bucketIdx = process.argv.indexOf("--bucket");
  if (bucketIdx !== -1 && bucketIdx + 1 < process.argv.length) {
    return process.argv[bucketIdx + 1];
  }
  if (process.env.FIREBASE_STORAGE_BUCKET) return process.env.FIREBASE_STORAGE_BUCKET;
  if (process.env.STORAGE_BUCKET) return process.env.STORAGE_BUCKET;
  if (process.env.GCLOUD_STORAGE_BUCKET) return process.env.GCLOUD_STORAGE_BUCKET;
  try {
    const projectId = process.env.GCLOUD_PROJECT || process.env.GOOGLE_CLOUD_PROJECT;
    if (projectId) return `${projectId}.firebasestorage.app`;
  } catch {}
  return null;
}

/* ─── Main ─── */

async function main() {
  if (!UID || !PROJECT_ID) {
    console.error("Usage: node recoverDisplayNames.js <uid> <projectId> [--inspect|--update] [options]");
    process.exit(1);
  }

  console.log(`Mode: ${MODE}${DRY_RUN ? " (DRY RUN)" : ""}`);
  console.log(`UID: ${UID}, Project: ${PROJECT_ID}`);
  if (SOURCE_ID_FILTER) console.log(`Source filter: ${SOURCE_ID_FILTER}`);
  if (LIMIT) console.log(`Limit: ${LIMIT}`);
  if (LARGEST_FIRST) console.log("Order: largest first");
  console.log("");

  const artifactsRef = db
    .collection("users")
    .doc(UID)
    .collection("projects")
    .doc(PROJECT_ID)
    .collection("artifacts");

  // ── Query candidates ──
  let query = artifactsRef;
  if (SOURCE_ID_FILTER) {
    query = query.where("sourceId", "==", SOURCE_ID_FILTER);
  }

  const totalSnap = await query.count().get();
  const totalCandidates = totalSnap.data().count;
  console.log(`Total artifacts: ${totalCandidates}`);

  if (totalCandidates === 0) {
    console.log("No artifacts found. Exiting.");
    return;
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
        sourceId: d.sourceId,
        sourceStoragePath: d.sourceStoragePath,
        sourceFileName: d.sourceFileName,
        archivePosition: d.archivePosition,
        fileName: d.fileName,
        title: d.title,
        displayName: d.displayName || null,
        originalFileName: d.originalFileName || null,
        type: d.type || "unknown",
        extension: d.extension || null,
        sizeBytes: d.sizeBytes || 0,
        conversationIndex: d.conversationIndex,
        conversationId: d.conversationId || null,
        provider: d.provider || null,
        relationType: d.relationType,
        metadata: d.metadata || null,
      });
    }
    offset += BATCH_SIZE;
    console.log(`  Fetched ${candidates.length}/${totalCandidates}...`);
  }

  // Sort
  if (LARGEST_FIRST) {
    candidates.sort((a, b) => (b.sizeBytes || 0) - (a.sizeBytes || 0));
  }

  // Limit
  const working = LIMIT ? candidates.slice(0, LIMIT) : candidates;
  console.log(`\nProcessing ${working.length} artifacts\n`);

  // ── Group by source ──
  const sourceGroups = new Map();
  for (const art of working) {
    if (!art.sourceId) continue;
    if (!sourceGroups.has(art.sourceId)) sourceGroups.set(art.sourceId, []);
    sourceGroups.get(art.sourceId).push(art);
  }

  console.log(`Artifacts grouped into ${sourceGroups.size} sources\n`);

  const zipCache = new Map();
  let protectedConversations = 0;
  let fileArtifacts = 0;
  let datCandidates = 0;
  let recovered = 0;
  let recoverableByArchivePath = 0;
  let recoverableByOriginalFileName = 0;
  let recoverableByManifest = 0;
  let recoverableByMetadata = 0;
  let recoverableByExtension = 0;
  let unresolved = 0;
  let unchanged = 0;
  let errors = 0;
  let skipped = 0;
  let samples = [];

  for (const [sourceId, arts] of sourceGroups) {
    const sourceStoragePath = arts.find((a) => a.sourceStoragePath)?.sourceStoragePath;
    if (!sourceStoragePath) {
      console.log(`[${sourceId}] ⚠ No sourceStoragePath found, skipping ${arts.length} artifacts`);
      skipped += arts.length;
      continue;
    }

    console.log(`[${sourceId}] ${arts.length} artifacts (${sourceStoragePath})`);

    // Download / open ZIP archive
    let zipDir;
    let assetNamesMap = null;
    let manifestMap = null;
    let zipFiles = [];

    const cached = zipCache.get(sourceStoragePath);
    if (cached) {
      zipDir = cached.directory;
      zipFiles = cached.files;
      assetNamesMap = cached.assetNamesMap;
      manifestMap = cached.manifestMap;
    } else {
      const tempDir = os.tmpdir();
      const localZip = path.join(tempDir, `recover_${Date.now()}_${path.basename(sourceStoragePath)}`);
      try {
        await bucket.file(sourceStoragePath).download({ destination: localZip });
        zipDir = await unzipper.Open.file(localZip);
        zipFiles = zipDir.files || [];

        // Extract mapping files
        assetNamesMap = extractAssetNamesMap(zipFiles);
        manifestMap = extractManifestMap(zipFiles);

        zipCache.set(sourceStoragePath, { directory: zipDir, files: zipFiles, assetNamesMap, manifestMap, tempPath: localZip });
        console.log(`   ZIP opened, ${zipFiles.length} entries, assetNames: ${assetNamesMap ? Object.keys(assetNamesMap).length : 0}, manifest: ${manifestMap ? Object.keys(manifestMap).length : 0}`);
      } catch (e) {
        console.log(`   ⚠ Cannot open ZIP: ${e.message}`);
        skipped += arts.length;
        continue;
      }
    }

    // Process each artifact in this source
    for (const art of arts) {
      const label = `${art.id || art.fileName || "?"}`;

      // ── Skip conversation artifacts ──
      if (isConversationArtifact(art)) {
        protectedConversations++;
        continue;
      }

      // ── Only treat file/asset artifacts ──
      fileArtifacts++;

      // ── Skip if current name is already human-readable ──
      const currentName = (art.displayName || art.title || art.fileName || "");
      if (!isOpaqueFileName(currentName)) {
        unchanged++;
        continue;
      }

      // Track .dat candidates
      if (art.extension === "dat" || currentName.endsWith(".dat")) {
        datCandidates++;
      }

      // ── Attempt recovery ──
      let result = recoverDisplayName(art, { assetNamesMap, manifestMap, zipFiles });

      // Fallback: signature extension detection (async buffer access)
      if (!result) {
        result = await recoverSignatureExtension(art, zipFiles);
      }

      if (!result) {
        unresolved++;
        continue;
      }

      const { displayName, originalFileName, method } = result;
      const changedDisplay = displayName !== currentName;
      const changedOriginal = originalFileName !== (art.originalFileName || null);

      if (!changedDisplay && !changedOriginal) {
        unresolved++;
        continue;
      }

      // Collect sample (up to 20)
      if (samples.length < 20) {
        samples.push({
          id: art.id,
          oldName: currentName,
          newName: displayName,
          method
        });
      }

      console.log(`   ${label}`);
      console.log(`     old display:  ${currentName}`);
      console.log(`     new display:  ${displayName}`);
      console.log(`     old original: ${art.originalFileName || "(none)"}`);
      console.log(`     new original: ${originalFileName || "(none)"}`);
      console.log(`     method:       ${method}`);

      // Method tracking
      if (method === "archive path") recoverableByArchivePath++;
      else if (method === "existing originalFileName") recoverableByOriginalFileName++;
      else if (method === "export_manifest.json") recoverableByManifest++;
      else if (method === "embedded metadata") recoverableByMetadata++;
      else recoverableByExtension++;

      if (UPDATE && !DRY_RUN) {
        const updateData = { displayName };
        if (originalFileName != null) {
          updateData.originalFileName = originalFileName;
        }
        updateData["metadata.displayNameRecoveredAt"] = FieldValue.serverTimestamp();
        updateData["metadata.displayNameMethod"] = method;

        try {
          await artifactsRef.doc(art.id).update(updateData);
          console.log(`     → Firestore updated`);
        } catch (e) {
          console.log(`     → Firestore update failed: ${e.message}`);
          errors++;
        }
      } else if (UPDATE && DRY_RUN) {
        console.log(`     → WOULD update displayName + originalFileName`);
      }

      recovered++;
    }
  }

  // ── Cleanup ──
  for (const [, cached] of zipCache) {
    try { fs.unlinkSync(cached.tempPath); } catch {}
  }

  console.log("\n═══ Summary ═══");
  const total = recovered + unresolved + unchanged + skipped + protectedConversations;
  console.log(`Total artifacts:              ${total}`);
  console.log(`Protected conversations:      ${protectedConversations}`);
  console.log(`File/asset artifacts:         ${fileArtifacts}`);
  console.log(`  └ opaque .dat candidates:   ${datCandidates}`);
  console.log(`Recovered:                    ${recovered}`);
  console.log(`  ├ by archive path:          ${recoverableByArchivePath}`);
  console.log(`  ├ by existing originalName: ${recoverableByOriginalFileName}`);
  console.log(`  ├ by export manifest:       ${recoverableByManifest}`);
  console.log(`  ├ by embedded metadata:     ${recoverableByMetadata}`);
  console.log(`  └ by signature extension:   ${recoverableByExtension}`);
  console.log(`Unresolved (opaque, no fix):  ${unresolved}`);
  console.log(`Unchanged (already good):     ${unchanged}`);
  console.log(`Skipped (no storage):         ${skipped}`);
  console.log(`Errors:                       ${errors}`);
  console.log("");

  if (samples.length > 0) {
    console.log("═══ Before/After Samples (up to 20) ═══");
    for (let i = 0; i < samples.length; i++) {
      const s = samples[i];
      console.log(`  ${i + 1}. ${s.oldName}`);
      console.log(`     → ${s.newName}  (${s.method})`);
      console.log("");
    }
  }
}

/* ─── Recovery Logic ─── */

function recoverDisplayName(art, { assetNamesMap, manifestMap, zipFiles }) {
  // Priority 1: original archive entry path (ZIP internal path)
  if (art.archivePosition) {
    const zipName = path.basename(art.archivePosition);
    const zipNameLower = (zipName || "").toLowerCase();
    if (
      zipName &&
      !isOpaqueFileName(zipName) &&
      !SYSTEM_CONTAINER_NAMES.has(zipNameLower) &&
      !zipNameLower.endsWith(".zip")
    ) {
      return { displayName: zipName, originalFileName: art.originalFileName || zipName, method: "archive path" };
    }
  }

  // Priority 2: existing originalFileName
  if (art.originalFileName && !isOpaqueFileName(art.originalFileName)) {
    return { displayName: art.originalFileName, originalFileName: art.originalFileName, method: "existing originalFileName" };
  }

  // Priority 3: manifest metadata (export_manifest.json)
  if (manifestMap) {
    const fromManifest = lookupManifestName(art, manifestMap);
    if (fromManifest) {
      return { displayName: fromManifest, originalFileName: fromManifest, method: "export_manifest.json" };
    }
  }

  return null;
}

/**
 * Attempt signature-based extension recovery for a file artifact.
 * Separated from recoverDisplayName because it requires async buffer access.
 */
async function recoverSignatureExtension(art, zipFiles) {
  if (!zipFiles || !art.archivePosition) return null;
  const targetEntry = zipFiles.find((f) => f.path === art.archivePosition);
  if (!targetEntry) return null;
  try {
    const buf = typeof targetEntry.buffer === "function" ? await targetEntry.buffer() : targetEntry.buffer;
    if (!buf || !Buffer.isBuffer(buf) || buf.length === 0) return null;
    const detection = identifyFile(buf, {
      extension: art.extension,
      mimeType: art.mimeType,
    });
    if (detection && detection.confidence > 0.3 && detection.extension && detection.extension !== "dat") {
      const base = path.basename(art.archivePosition, path.extname(art.archivePosition));
      return { displayName: `${base}.${detection.extension}`, originalFileName: null, method: "signature extension" };
    }
  } catch (e) {
    // ignore
  }
  return null;
}

function lookupAssetName(art, assetNamesMap) {
  // assetNamesMap is a map of { assetRef: originalName }
  // Artifact IDs often embed the asset reference.
  // Try to extract asset reference from artifact ID or archivePosition.
  const id = art.id || "";
  const archivePos = art.archivePosition || "";

  // Direct key lookup if archivePosition IS a key
  if (assetNamesMap[archivePos]) return assetNamesMap[archivePos];

  // Extract asset reference like "asset_0" from the ID
  // ID pattern: ${sourceId}_conv_${convIndex}_${assetRef}
  const assetMatch = id.match(/_conv_\d+_(.+)$/);
  if (assetMatch) {
    const assetRef = assetMatch[1];
    if (assetNamesMap[assetRef]) return assetNamesMap[assetRef];
    // Also try as a prefix match
    for (const [key, val] of Object.entries(assetNamesMap)) {
      if (assetRef.startsWith(key) || key.startsWith(assetRef)) return val;
    }
  }

  // Try matching archivePosition as a path containing an asset reference
  const pathMatch = archivePos.match(/[\\/](asset_\d+)/);
  if (pathMatch && assetNamesMap[pathMatch[1]]) return assetNamesMap[pathMatch[1]];

  // Try matching fileName or title against asset name values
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

  // Direct key lookup by artifact ID
  if (manifestMap[id]) return manifestMap[id];

  // By archivePosition (relative path in manifest)
  if (archivePos && manifestMap[archivePos]) return manifestMap[archivePos];

  // By basename of archivePosition
  if (archivePos) {
    const base = path.basename(archivePos);
    if (manifestMap[base]) return manifestMap[base];
  }

  // By original fileName
  if (fileName && manifestMap[fileName]) return manifestMap[fileName];

  // Fuzzy: check values
  for (const val of Object.values(manifestMap)) {
    if (val === fileName || val === archivePos) return val;
  }

  return null;
}

function tryEmbeddedMetadata(art, zipFiles) {
  if (!art.archivePosition) return null;

  const targetEntry = zipFiles.find((f) => f.path === art.archivePosition);
  if (!targetEntry) return null;

  // Only attempt for known types with extractable metadata
  const ext = (art.extension || path.extname(art.archivePosition)).toLowerCase();

  if (ext === ".pdf") {
    return extractPdfTitle(targetEntry);
  }

  // Office docs (docx/xlsx/pptx) — extract from docProps/core.xml
  if ([".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"].includes(ext)) {
    return extractOfficeTitle(targetEntry);
  }

  return null;
}

function extractPdfTitle(entry) {
  try {
    const text = entry.buffer ? entry.buffer.toString("latin1").slice(0, 4096) : "";
    const infoMatch = text.match(/\/Title\s*\(([^)]*)\)/i);
    if (infoMatch && infoMatch[1]) {
      const title = infoMatch[1].replace(/\\\(/g, "(").replace(/\\\)/g, ")").replace(/\\n/g, " ").trim();
      if (title && title.length > 0 && title.length < 200) return title;
    }
  } catch {}
  return null;
}

function extractOfficeTitle(entry) {
  try {
    const text = entry.buffer ? entry.buffer.toString("utf-8") : "";
    const titleMatch = text.match(/<dc:title[^>]*>([^<]+)<\/dc:title>/i);
    if (titleMatch && titleMatch[1]) {
      const title = titleMatch[1].trim();
      if (title && title.length > 0 && title.length < 200) return title;
    }
  } catch {}
  return null;
}

function extractAssetNamesMap(zipFiles) {
  const entry = zipFiles.find(
    (f) => path.basename(f.path).toLowerCase() === "conversation_asset_file_names.json"
  );
  if (!entry) return null;
  try {
    const content = entry.buffer ? entry.buffer.toString("utf-8") : null;
    if (!content) return null;
    const parsed = JSON.parse(content);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed;
    }
  } catch {}
  return null;
}

function extractManifestMap(zipFiles) {
  const entry = zipFiles.find(
    (f) => path.basename(f.path).toLowerCase() === "export_manifest.json"
  );
  if (!entry) return null;
  try {
    const content = entry.buffer ? entry.buffer.toString("utf-8") : null;
    if (!content) return null;
    const parsed = JSON.parse(content);

    // Normalize: build a flat map of id/fileName → originalName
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
    // Also check top-level fields
    if (parsed.export_date) map._export_date = parsed.export_date;
    return Object.keys(map).length > 0 ? map : null;
  } catch {}
  return null;
}

const SYSTEM_CONTAINER_NAMES = new Set([
  "conversations.json", "conversations-1.json", "conversations-2.json",
  "conversations-3.json", "conversations-4.json", "conversations-5.json",
  "conversation_asset_file_names.json",
  "conversation_asset_file_names (1).json",
  "export_manifest.json",
  "chat.html",
]);

const CONVERSATION_PROVIDERS = new Set(["chatgpt", "openai", "file_upload"]);

function isConversationArtifact(art) {
  if (!art) return false;
  if (art.type === "conversation") return true;
  if (art.conversationId) return true;
  if (art.id && art.id.includes("_conversation_")) return true;
  // Metadata check for ChatGPT conversation records
  if (art.metadata) {
    const meta = typeof art.metadata === "object" ? art.metadata : {};
    if (meta.type === "conversation" || meta.recordType === "conversation") return true;
    if (meta.provider === "chatgpt" || meta.source === "chatgpt_export") return true;
  }
  if (art.provider && CONVERSATION_PROVIDERS.has(art.provider)) {
    if (art.archivePosition && SYSTEM_CONTAINER_NAMES.has(path.basename(art.archivePosition))) return true;
  }
  return false;
}

function isOpaqueFileName(name) {
  if (!name) return true;
  const base = path.basename(name, path.extname(name));
  const ext = path.extname(name).toLowerCase();
  if (ext === ".dat") return true;
  if (/^file_\d+$/i.test(base)) return true;
  if (/^asset_\d+$/i.test(base)) return true;
  if (/^[a-f0-9]{16,}$/i.test(base)) return true;
  if (/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(base)) return true;
  if (/^conv_\d+$/i.test(base)) return true;
  if (/^untitled$/i.test(base)) return true;
  return false;
}

function capitalize(str) {
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let val = bytes;
  while (val >= 1024 && i < units.length - 1) { val /= 1024; i++; }
  return `${val.toFixed(1)} ${units[i]}`;
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
