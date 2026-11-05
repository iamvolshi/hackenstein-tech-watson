/**
 * Safe source-level deletion tool.
 *
 * Deletes one uploaded source and all data derived from it:
 *   - artifacts (by sourceId field)
 *   - scanResult (doc keyed by sourceId)
 *   - timeline events (by sourceId field)
 *   - source document
 *   - job documents (root jobs/ collection, by sourceId)
 *
 * Usage:
 *   node deleteSourceData.js <uid> <projectId> <sourceId>
 *   node deleteSourceData.js <uid> <projectId> <sourceId> --dry-run
 *   node deleteSourceData.js <uid> <projectId> <sourceId> --force
 *
 * Flags:
 *   --dry-run   Preview what would be deleted without making changes
 *   --force     Skip confirmation prompt (use with caution)
 *   --yes       Alias for --force
 */
const admin = require("firebase-admin");

const ARGV = process.argv.slice(2);
const UID = ARGV[0];
const PROJECT_ID = ARGV[1];
const SOURCE_ID = ARGV[2];
const DRY_RUN = ARGV.includes("--dry-run");
const FORCE = ARGV.includes("--force") || ARGV.includes("--yes");
const IS_CLOUD = process.env.FUNCTION_TARGET || process.env.K_SERVICE || false;

if (!UID || !PROJECT_ID || !SOURCE_ID) {
  console.error("Usage: node deleteSourceData.js <uid> <projectId> <sourceId> [--dry-run] [--force]");
  console.error("");
  console.error("  <uid>        Firestore user document ID");
  console.error("  <projectId>  Firestore project document ID");
  console.error("  <sourceId>   Source ID to delete (exact match, required)");
  console.error("  --dry-run    Preview without deleting");
  console.error("  --force      Skip confirmation prompt");
  process.exit(1);
}

// Guard against wildcard or empty sourceId
if (SOURCE_ID === "*" || SOURCE_ID === "" || SOURCE_ID.length < 3) {
  console.error("ERROR: sourceId must be a specific, non-wildcard value (3+ chars).");
  process.exit(1);
}

if (!admin.apps.length) {
  admin.initializeApp();
}
const db = admin.firestore();
const { FieldValue } = require("firebase-admin/firestore");

const BATCH_SIZE = 500;

function plural(n, s) {
  return `${n} ${s}${n !== 1 ? "s" : ""}`;
}

async function main() {
  const mode = DRY_RUN ? "DRY RUN (no changes)" : FORCE ? "FORCE (no prompt)" : "INTERACTIVE";
  console.log(`Mode:    ${mode}`);
  console.log(`UID:     ${UID}`);
  console.log(`Project: ${PROJECT_ID}`);
  console.log(`Source:  ${SOURCE_ID}`);
  console.log("");

  // ── Phase 1: Count what would be deleted ──
  console.log("═══ Phase 1: Inventory ═══");

  // 1a. Artifacts with sourceId
  const artifactsRef = db
    .collection("users").doc(UID)
    .collection("projects").doc(PROJECT_ID)
    .collection("artifacts");
  const artifactQuery = artifactsRef.where("sourceId", "==", SOURCE_ID);
  const artifactCountSnap = await artifactQuery.count().get();
  const artifactCount = artifactCountSnap.data().count;
  console.log(`  Artifacts:  ${artifactCount}`);

  // Sample a few to show types
  let typeSummary = {};
  if (artifactCount > 0) {
    const sample = await artifactQuery.limit(10).get();
    for (const doc of sample.docs) {
      const d = doc.data();
      const t = d.type || "unknown";
      typeSummary[t] = (typeSummary[t] || 0) + 1;
    }
  }
  if (Object.keys(typeSummary).length > 0) {
    console.log(`  Type preview (up to 10):`);
    for (const [t, c] of Object.entries(typeSummary)) {
      console.log(`    ${t}: ${c}`);
    }
  }

  // 1b. Scan result
  const scanResultRef = db
    .collection("users").doc(UID)
    .collection("projects").doc(PROJECT_ID)
    .collection("scanResults")
    .doc(SOURCE_ID);
  const scanSnap = await scanResultRef.get();
  const hasScanResult = scanSnap.exists;
  console.log(`  ScanResult: ${hasScanResult ? "YES" : "none"}`);

  // 1c. Timeline events
  const timelineRef = db
    .collection("users").doc(UID)
    .collection("projects").doc(PROJECT_ID)
    .collection("timelineEvents");
  const timelineQuery = timelineRef.where("sourceId", "==", SOURCE_ID);
  const timelineCountSnap = await timelineQuery.count().get();
  const timelineCount = timelineCountSnap.data().count;
  console.log(`  Timeline events: ${timelineCount}`);

  // 1d. Source document
  const sourceDocRef = db
    .collection("users").doc(UID)
    .collection("projects").doc(PROJECT_ID)
    .collection("sources")
    .doc(SOURCE_ID);
  const sourceSnap = await sourceDocRef.get();
  const hasSourceDoc = sourceSnap.exists;
  console.log(`  Source document: ${hasSourceDoc ? "YES" : "none"}`);

  // 1e. Job documents (root jobs/ collection)
  const jobsQuery = db.collection("jobs").where("uid", "==", UID).where("sourceId", "==", SOURCE_ID);
  const jobsCountSnap = await jobsQuery.count().get();
  const jobsCount = jobsCountSnap.data().count;
  console.log(`  Job documents: ${jobsCount}`);

  const totalToDelete = artifactCount + (hasScanResult ? 1 : 0) + timelineCount + (hasSourceDoc ? 1 : 0) + jobsCount;
  console.log(`\n  TOTAL documents to delete/update: ${totalToDelete}`);

  if (totalToDelete === 0) {
    console.log("\nNothing to delete for this sourceId.");
    return;
  }

  // ── Phase 2: Confirmation ──
  if (DRY_RUN) {
    console.log("\n── Dry run complete. No changes made. ──");
    return;
  }

  if (!FORCE && !IS_CLOUD) {
    console.log(`\n⚠ This will PERMANENTLY DELETE ${plural(totalToDelete, "document")}.`);
    console.log(`  Source: ${SOURCE_ID}`);
    console.log(`  Project: ${PROJECT_ID}`);
    console.log(`  User: ${UID}`);
    console.log("");
    // Node.js readline-based confirmation
    const readline = require("readline");
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
    const answer = await new Promise((resolve) => {
      rl.question('Type the sourceId to confirm deletion (or "cancel" to abort): ', resolve);
    });
    rl.close();
    if (answer.trim() !== SOURCE_ID) {
      console.log("Aborted.");
      return;
    }
  }

  // ── Phase 3: Delete ──
  console.log("\n═══ Phase 3: Deleting ═══");
  let deleted = 0;

  // 3a. Delete artifacts in batches
  if (artifactCount > 0) {
    let offset = 0;
    while (offset < artifactCount) {
      const snap = await artifactQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      deleted += ops;
      offset += ops;
      process.stdout.write(`  Artifacts: ${deleted}/${artifactCount}\r`);
    }
    process.stdout.write(`  Artifacts: ${deleted}/${artifactCount} ✓\n`);
  }

  // 3b. Delete scan result
  if (hasScanResult) {
    await scanResultRef.delete();
    deleted++;
    console.log(`  ScanResult: deleted ✓`);
  }

  // 3c. Delete timeline events in batches
  if (timelineCount > 0) {
    let offset = 0;
    let tDeleted = 0;
    while (offset < timelineCount) {
      const snap = await timelineQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      tDeleted += ops;
      offset += ops;
      process.stdout.write(`  Timeline: ${tDeleted}/${timelineCount}\r`);
    }
    deleted += tDeleted;
    process.stdout.write(`  Timeline: ${tDeleted}/${timelineCount} ✓\n`);
  }

  // 3d. Delete source document
  if (hasSourceDoc) {
    await sourceDocRef.delete();
    deleted++;
    console.log(`  Source doc: deleted ✓`);
  }

  // 3e. Delete job documents in batches
  if (jobsCount > 0) {
    let offset = 0;
    let jDeleted = 0;
    while (offset < jobsCount) {
      const snap = await jobsQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      jDeleted += ops;
      offset += ops;
      process.stdout.write(`  Jobs: ${jDeleted}/${jobsCount}\r`);
    }
    deleted += jDeleted;
    process.stdout.write(`  Jobs: ${jDeleted}/${jobsCount} ✓\n`);
  }

  console.log(`\n═══ Done. ${deleted} documents deleted. ═══`);

  // ── Note about denormalized data ──
  console.log("");
  console.log("NOTE: Denormalized aggregates (chronology_buckets, temporalSummaries)");
  console.log("were NOT updated. Their source counts will be stale.");
  console.log("To reset them, delete and regenerate the affected buckets.");
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
