/**
 * Read-only artifact diagnostic script.
 *
 * Usage:
 *   node diagnoseArtifacts.js <uid> <projectId>
 *
 * Set STORAGE_BUCKET or GOOGLE_APPLICATION_CREDENTIALS as needed.
 * This script NEVER writes to Firestore.
 */
const admin = require("firebase-admin");

const BATCH_SIZE = 500;
const ARGV = process.argv.slice(2);
const UID = ARGV[0];
const PROJECT_ID = ARGV[1];

if (!UID || !PROJECT_ID) {
  console.error("Usage: node diagnoseArtifacts.js <uid> <projectId>");
  process.exit(1);
}

if (!admin.apps.length) {
  admin.initializeApp();
}
const db = admin.firestore();

async function main() {
  console.log(`UID: ${UID}, Project: ${PROJECT_ID}\n`);

  const artifactsRef = db
    .collection("users")
    .doc(UID)
    .collection("projects")
    .doc(PROJECT_ID)
    .collection("artifacts");

  const totalSnap = await artifactsRef.count().get();
  const totalCount = totalSnap.data().count;
  console.log(`Total artifacts: ${totalCount}\n`);

  // ── Paginated scan ──
  const bySourceId = {};
  const byProvider = {};
  const byType = {};
  const byEvidenceClass = {};
  const byChecksum = {};
  const byIdPattern = { known: 0, unknown: [] };
  const byConversation = {};
  const byCreatedAtMinute = {};
  let docsWithNullId = 0;

  let offset = 0;
  while (offset < totalCount) {
    const snap = await artifactsRef.orderBy("__name__").limit(BATCH_SIZE).offset(offset).get();
    if (snap.empty) break;

    for (const doc of snap.docs) {
      const d = doc.data();
      const docId = doc.id;

      // 1. SourceId
      const sid = d.sourceId || "MISSING";
      bySourceId[sid] = (bySourceId[sid] || 0) + 1;

      // 2. Provider
      const prov = d.provider || "MISSING";
      byProvider[prov] = (byProvider[prov] || 0) + 1;

      // 3. Type
      const t = d.type || "MISSING";
      byType[t] = (byType[t] || 0) + 1;

      // 4. EvidenceClass
      const ec = d.evidenceClass || "MISSING";
      byEvidenceClass[ec] = (byEvidenceClass[ec] || 0) + 1;

      // 5. Checksum duplicates
      if (d.checksum) {
        if (!byChecksum[d.checksum]) byChecksum[d.checksum] = [];
        byChecksum[d.checksum].push({ id: docId, sourceId: sid, fileName: d.fileName || d.title || "" });
      }

      // 6. Conversation grouping
      const convId = d.conversationId;
      const convIdx = d.conversationIndex;
      if (sid && convId != null) {
        const key = `${sid}|${convId}`;
        if (!byConversation[key]) byConversation[key] = [];
        byConversation[key].push({ id: docId, index: convIdx, type: t });
      } else if (sid && convIdx != null) {
        const key = `${sid}|idx_${convIdx}`;
        if (!byConversation[key]) byConversation[key] = [];
        byConversation[key].push({ id: docId, type: t });
      }

      // 7. ID pattern audit
      if (!d.id && !docId.startsWith(sid)) {
        docsWithNullId++;
        byIdPattern.unknown.push({ id: docId, sourceId: sid, type: t });
      } else {
        const artId = d.id || docId;
        if (artId.startsWith(sid + "_conversation_")) {
          byIdPattern.known++;
        } else if (artId.startsWith(sid + "_conv_")) {
          byIdPattern.known++;
        } else if (artId.startsWith(sid + "_")) {
          // Could be file (sourceId_checksum) or fallback (sourceId_file_N)
          byIdPattern.known++;
        } else if (artId.startsWith("rel_")) {
          byIdPattern.known++;
        } else {
          byIdPattern.unknown.push({ id: docId, sourceId: sid, type: t });
        }
      }

      // 8. createdAt minute timeline
      const created = d.createdAt || d.importedAt;
      if (created) {
        let date;
        if (typeof created === "string") {
          date = new Date(created);
        } else if (created.toDate) {
          date = created.toDate();
        } else if (created.seconds) {
          date = new Date(created.seconds * 1000);
        } else {
          date = new Date(created);
        }
        if (!isNaN(date.getTime())) {
          const minute = date.toISOString().slice(0, 16);
          byCreatedAtMinute[minute] = (byCreatedAtMinute[minute] || 0) + 1;
        }
      }
    }

    offset += BATCH_SIZE;
    process.stdout.write(`  Scanned: ${Math.min(offset, totalCount)}/${totalCount}\r`);
  }
  process.stdout.write("\n\n");

  // ── Report 1: Count by sourceId ──
  console.log("═══ 1. Artifact count by sourceId ═══");
  const sortedSources = Object.entries(bySourceId).sort((a, b) => b[1] - a[1]);
  for (const [sid, count] of sortedSources) {
    console.log(`  ${count.toString().padStart(5)}  ${sid}`);
  }
  console.log(`  ${totalCount.toString().padStart(5)}  TOTAL`);

  // ── Report 2: Count by provider ──
  console.log("\n═══ 2. Artifact count by provider ═══");
  const sortedProviders = Object.entries(byProvider).sort((a, b) => b[1] - a[1]);
  for (const [prov, count] of sortedProviders) {
    console.log(`  ${count.toString().padStart(5)}  ${prov}`);
  }

  // ── Report 3: Count by type ──
  console.log("\n═══ 3. Artifact count by type ═══");
  const sortedTypes = Object.entries(byType).sort((a, b) => b[1] - a[1]);
  for (const [t, count] of sortedTypes) {
    console.log(`  ${count.toString().padStart(5)}  ${t}`);
  }

  // ── Report 4: Count by evidenceClass ──
  console.log("\n═══ 4. Artifact count by evidenceClass ═══");
  for (const [ec, count] of Object.entries(byEvidenceClass).sort((a, b) => b[1] - a[1])) {
    console.log(`  ${count.toString().padStart(5)}  ${ec}`);
  }

  // ── Report 5: Duplicate checksums ──
  console.log("\n═══ 5. Duplicate checksum analysis ═══");
  const checksumEntries = Object.entries(byChecksum);
  const uniqueChecksums = checksumEntries.filter(([, docs]) => docs.length === 1);
  const duplicateChecksums = checksumEntries.filter(([, docs]) => docs.length > 1);
  console.log(`  Unique checksums:   ${uniqueChecksums.length}`);
  console.log(`  Duplicate checksums: ${duplicateChecksums.length}`);
  if (duplicateChecksums.length > 0) {
    console.log("\n  Duplicate groups (checksum → artifacts):");
    const sortedDups = duplicateChecksums.sort((a, b) => b[1].length - a[1].length);
    for (const [cs, docs] of sortedDups.slice(0, 20)) {
      console.log(`  [${docs.length}] ${cs.slice(0, 16)}`);
      for (const d of docs) {
        console.log(`         ${d.id}  (${d.sourceId})  ${d.fileName || "—"}`);
      }
    }
    if (sortedDups.length > 20) {
      console.log(`  ... and ${sortedDups.length - 20} more`);
    }
  }

  // ── Report 6: Duplicate conversations ──
  console.log("\n═══ 6. Duplicate conversation analysis ═══");
  const convEntries = Object.entries(byConversation);
  const dupConvs = convEntries.filter(([, docs]) => docs.length > 1);
  console.log(`  Unique conversation keys: ${convEntries.length}`);
  console.log(`  Duplicate conversation keys: ${dupConvs.length}`);
  if (dupConvs.length > 0) {
    console.log("\n  Duplicate conversation groups:");
    const sortedConvs = dupConvs.sort((a, b) => b[1].length - a[1].length);
    for (const [key, docs] of sortedConvs.slice(0, 20)) {
      console.log(`  [${docs.length}] ${key}`);
      for (const d of docs) {
        console.log(`         ${d.id}  index=${d.index}  type=${d.type}`);
      }
    }
    if (sortedConvs.length > 20) {
      console.log(`  ... and ${sortedConvs.length - 20} more`);
    }
  }

  // ── Report 7: ID pattern audit ──
  console.log("\n═══ 7. ID pattern audit ═══");
  console.log(`  Known patterns:  ${byIdPattern.known}`);
  console.log(`  Docs with null id field: ${docsWithNullId}`);
  console.log(`  Unknown patterns: ${byIdPattern.unknown.length}`);
  if (byIdPattern.unknown.length > 0) {
    console.log("\n  Unknown IDs:");
    for (const item of byIdPattern.unknown.slice(0, 30)) {
      console.log(`    ${item.id}  (sourceId=${item.sourceId || "—"}, type=${item.type})`);
    }
    if (byIdPattern.unknown.length > 30) {
      console.log(`  ... and ${byIdPattern.unknown.length - 30} more`);
    }
  }

  // ── Report 8: Timeline ──
  console.log("\n═══ 8. Artifact creation timeline ═══");
  const sortedMinutes = Object.entries(byCreatedAtMinute).sort((a, b) => a[0].localeCompare(b[0]));
  if (sortedMinutes.length > 0) {
    for (const [minute, count] of sortedMinutes) {
      const bar = "█".repeat(Math.min(count, 60));
      console.log(`  ${minute}  ${count.toString().padStart(4)}  ${bar}`);
    }
  } else {
    console.log("  No createdAt/importedAt timestamps found.");
  }

  // ── Summary ──
  console.log("\n═══ SUMMARY ═══");
  console.log(`  Total artifacts:      ${totalCount}`);
  console.log(`  Unique sourceIds:     ${sortedSources.length}`);
  console.log(`  Unique checksums:     ${uniqueChecksums.length}`);
  console.log(`  Duplicate checksums:  ${duplicateChecksums.length}`);
  console.log(`  Duplicate conv keys:  ${dupConvs.length}`);
  console.log(`  Unknown ID patterns:  ${byIdPattern.unknown.length}`);

  if (sortedSources.length === 1) {
    console.log(`\n  → Only ONE source detected. Artifacts: ${sortedSources[0][1]}`);
    console.log(`  → The jump from ~1020 to ${totalCount} is NOT from multiple source uploads.`);
    if (totalCount > 1100) {
      console.log(`  → Artifacts somehow exceeded the single-source expected range.`);
    }
  } else {
    console.log(`\n  → Multiple sources detected (${sortedSources.length}).`);
    console.log(`  → The count increase is from separate source ingestions.`);
  }
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
