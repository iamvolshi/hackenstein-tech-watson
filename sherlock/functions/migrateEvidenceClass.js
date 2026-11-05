/**
 * Evidence class migration and diagnostics.
 *
 * Usage:
 *   node migrateEvidenceClass.js <uid> <projectId>             # classify unclassified only
 *   node migrateEvidenceClass.js <uid> <projectId> --inspect   # report proposed changes without writing
 *   node migrateEvidenceClass.js <uid> <projectId> --update    # write all reclassifications
 *   node migrateEvidenceClass.js <uid> <projectId> --dry-run   # simulate without writing
 *   node migrateEvidenceClass.js                                # all users and projects
 *   node migrateEvidenceClass.js --diag                         # report only, no classification
 *   node migrateEvidenceClass.js --inspect                      # all projects, inspect mode
 *
 * Run from functions/ directory with valid Firestore credentials.
 */
const admin = require("firebase-admin");
const { classifyEvidenceClass } = require("./ingestion/evidenceClassifier");

if (!admin.apps.length) {
  admin.initializeApp();
}
const db = admin.firestore();
const { FieldValue } = require("firebase-admin/firestore");

const BATCH_SIZE = 500;
const DRY_RUN = process.argv.includes("--dry-run");
const FORCE = process.argv.includes("--force");
const DIAG_ONLY = process.argv.includes("--diag");
const INSPECT = process.argv.includes("--inspect");
const UPDATE = process.argv.includes("--update");

async function main() {
  const uid = process.argv[2];
  const projectId = process.argv[3];

  if (uid && projectId) {
    await processProject(uid, projectId);
  } else if (uid) {
    console.log(`Inspecting all projects for user ${uid}...`);
    const projectsSnap = await db.collection("users").doc(uid).collection("projects").get();
    for (const proj of projectsSnap.docs) {
      await processProject(uid, proj.id);
    }
  } else {
    console.log("Inspecting all users and projects...");
    const usersSnap = await db.collection("users").get();
    for (const userDoc of usersSnap.docs) {
      const projectsSnap = await db.collection("users").doc(userDoc.id).collection("projects").get();
      for (const proj of projectsSnap.docs) {
        await processProject(userDoc.id, proj.id);
      }
    }
  }

  if (!DIAG_ONLY) console.log("Done.");
}

async function processProject(uid, projectId) {
  const artifactsRef = db
    .collection("users")
    .doc(uid)
    .collection("projects")
    .doc(projectId)
    .collection("artifacts");

  const totalSnap = await artifactsRef.count().get();
  const totalCount = totalSnap.data().count;
  if (totalCount === 0) {
    console.log(`[${uid}/${projectId}] 0 artifacts, skipped.`);
    return;
  }

  // ── Phase 1: Diagnostics ──
  console.log(`\n═══ ${uid}/${projectId} ═══ (${totalCount} artifacts)`);

  const diag = {
    total: totalCount,
    conversation: 0, image: 0, pdf: 0, document: 0, text: 0,
    markdown: 0, code: 0, json: 0, html: 0, xml: 0, yaml: 0, csv: 0,
    archive: 0, audio: 0, video: 0, unknown: 0, other: 0,
    withRelationType: 0, withParentArtifactId: 0, withEvidenceClass: 0,
    withChecksum: 0, withConversationId: 0,
    providerChatGPT: 0, providerFileDiscovery: 0, providerOther: 0,
    extensionDat: 0, extensionWav: 0, extensionMp3: 0, extensionZip: 0,
    extensionPng: 0, extensionJpg: 0, extensionPdf: 0, extensionMp4: 0,
    manifestName: 0, assetMapName: 0, archivePosMacosx: 0,
  };

  // Count by stored evidence class
  const ecCounts = { primary: 0, secondary: 0, system: 0 };

  // For inspect mode: collect reclassification data
  const changes = {};       // "old→new" => count
  const extChanges = {};    // "ext:old→new" => count
  const typeChanges = {};   // "type:old→new" => count
  const samples = [];

  let offset = 0;
  while (offset < totalCount) {
    const snap = await artifactsRef.orderBy("__name__").limit(BATCH_SIZE).offset(offset).get();
    for (const doc of snap.docs) {
      const d = doc.data();
      const t = (d.type || "").toLowerCase();
      const fname = (d.fileName || d.title || "").toLowerCase();
      const ext = (d.extension || "").toLowerCase();
      const apos = (d.archivePosition || "").toLowerCase();

      // Type counts
      if (diag[t] !== undefined) diag[t]++;
      else diag.other++;

      // Structural fields
      if (d.relationType) diag.withRelationType++;
      if (d.parentArtifactId) diag.withParentArtifactId++;
      if (d.evidenceClass) diag.withEvidenceClass++;
      if (d.checksum) diag.withChecksum++;
      if (d.conversationId) diag.withConversationId++;

      // Provider
      const p = (d.provider || "").toLowerCase();
      if (p === "chatgpt") diag.providerChatGPT++;
      else if (p === "file_discovery") diag.providerFileDiscovery++;
      else if (p) diag.providerOther++;

      // Extension tracking
      if (ext === "dat") diag.extensionDat++;
      if (ext === "wav") diag.extensionWav++;
      if (ext === "mp3") diag.extensionMp3++;
      if (ext === "zip") diag.extensionZip++;
      if (ext === "png") diag.extensionPng++;
      if (ext === "jpg" || ext === "jpeg") diag.extensionJpg++;
      if (ext === "pdf") diag.extensionPdf++;
      if (ext === "mp4") diag.extensionMp4++;

      // Known system indicators
      if (fname === "export_manifest.json") diag.manifestName++;
      if (fname === "conversation_asset_file_names.json") diag.assetMapName++;
      if (apos.startsWith("__macosx/")) diag.archivePosMacosx++;

      // Stored evidence class
      const storedEc = (d.evidenceClass || "").toLowerCase();
      if (storedEc) ecCounts[storedEc] = (ecCounts[storedEc] || 0) + 1;

      // ── Assess with new classifier for inspect/update ──
      if (INSPECT || UPDATE || DRY_RUN || FORCE) {
        const artifact = {
          id: doc.id,
          type: d.type,
          provider: d.provider,
          fileName: d.fileName,
          name: d.title,
          extension: d.extension,
          archivePosition: d.archivePosition,
          path: d.archivePosition,
          relationType: d.relationType,
          parentArtifactId: d.parentArtifactId,
          derivedFrom: d.derivedFrom,
          charCount: d.charCount,
          messageCount: d.messageCount,
          sizeBytes: d.sizeBytes,
          metadata: d.metadata || {},
        };

        const { evidenceClass, reason } = classifyEvidenceClass(artifact);
        const key = `${storedEc || "none"}→${evidenceClass}`;
        changes[key] = (changes[key] || 0) + 1;

        const extKey = ext ? `${ext}:${key}` : `(no ext):${key}`;
        extChanges[extKey] = (extChanges[extKey] || 0) + 1;

        const typeKey = `${t}:${key}`;
        typeChanges[typeKey] = (typeChanges[typeKey] || 0) + 1;

        if (samples.length < 20 && storedEc !== evidenceClass) {
          samples.push({
            artifactId: doc.id,
            type: t,
            extension: ext,
            fileName: d.fileName || d.title || "",
            storedClass: storedEc || "none",
            proposedClass: evidenceClass,
            reason,
          });
        }

        // For UPDATE mode: write back
        if (UPDATE && storedEc !== evidenceClass) {
          await doc.ref.update({
            evidenceClass,
            _ecReason: reason,
            _ecMigratedAt: FieldValue.serverTimestamp(),
          });
        }
      }
    }
    offset += BATCH_SIZE;
    if (offset % (BATCH_SIZE * 4) === 0 || offset >= totalCount) {
      process.stdout.write(`  Scan: ${offset}/${totalCount}\r`);
    }
  }
  process.stdout.write("\n");

  // ── Print diagnostics ──
  console.log("── Diagnostics ──");
  console.log(`  Total records:              ${diag.total}`);
  console.log(`  Types:`);
  console.log(`    conversation:             ${diag.conversation}`);
  console.log(`    image:                    ${diag.image}`);
  console.log(`    pdf:                      ${diag.pdf}`);
  console.log(`    document:                 ${diag.document}`);
  console.log(`    text:                     ${diag.text}`);
  console.log(`    markdown:                 ${diag.markdown}`);
  console.log(`    code:                     ${diag.code}`);
  console.log(`    json:                     ${diag.json}`);
  console.log(`    html:                     ${diag.html}`);
  console.log(`    xml:                      ${diag.xml}`);
  console.log(`    yaml:                     ${diag.yaml}`);
  console.log(`    csv:                      ${diag.csv}`);
  console.log(`    archive:                  ${diag.archive}`);
  console.log(`    audio:                    ${diag.audio}`);
  console.log(`    video:                    ${diag.video}`);
  console.log(`    unknown:                  ${diag.unknown}`);
  console.log(`    other:                    ${diag.other}`);
  console.log(`  Extensions:`);
  console.log(`    .dat:                     ${diag.extensionDat}`);
  console.log(`    .wav:                     ${diag.extensionWav}`);
  console.log(`    .mp3:                     ${diag.extensionMp3}`);
  console.log(`    .zip:                     ${diag.extensionZip}`);
  console.log(`    .png:                     ${diag.extensionPng}`);
  console.log(`    .jpg:                     ${diag.extensionJpg}`);
  console.log(`    .pdf:                     ${diag.extensionPdf}`);
  console.log(`    .mp4:                     ${diag.extensionMp4}`);
  console.log(`  Structural:`);
  console.log(`    with relationType:        ${diag.withRelationType}`);
  console.log(`    with parentArtifactId:    ${diag.withParentArtifactId}`);
  console.log(`    with evidenceClass:       ${diag.withEvidenceClass}`);
  console.log(`    with conversationId:      ${diag.withConversationId}`);
  console.log(`    with checksum:            ${diag.withChecksum}`);
  console.log(`  Provider:`);
  console.log(`    chatgpt:                  ${diag.providerChatGPT}`);
  console.log(`    file_discovery:           ${diag.providerFileDiscovery}`);
  console.log(`    other:                    ${diag.providerOther}`);
  console.log(`  System indicators:`);
  console.log(`    export_manifest.json:     ${diag.manifestName}`);
  console.log(`    conversation_asset_file:  ${diag.assetMapName}`);
  console.log(`    __MACOSX/ archive pos:    ${diag.archivePosMacosx}`);

  console.log(`  Stored evidenceClass:`);
  console.log(`    primary:   ${ecCounts.primary || 0}`);
  console.log(`    secondary: ${ecCounts.secondary || 0}`);
  console.log(`    system:    ${ecCounts.system || 0}`);

  // ── Inspect / Update results ──
  if (INSPECT) {
    console.log("\n── Proposed Reclassification Summary ──");
    const sortedChanges = Object.entries(changes).sort((a, b) => b[1] - a[1]);
    for (const [key, count] of sortedChanges) {
      console.log(`  ${key}: ${count}`);
    }

    console.log("\n── Changes by Extension ──");
    const sortedExt = Object.entries(extChanges).sort((a, b) => b[1] - a[1]);
    for (const [key, count] of sortedExt) {
      console.log(`  ${key}: ${count}`);
    }

    console.log("\n── Changes by Type ──");
    const sortedType = Object.entries(typeChanges).sort((a, b) => b[1] - a[1]);
    for (const [key, count] of sortedType) {
      console.log(`  ${key}: ${count}`);
    }

    console.log(`\n── Sample Reclassifications (${Math.min(samples.length, 20)} of ${samples.length}) ──`);
    for (const s of samples.slice(0, 20)) {
      console.log(`  ${s.artifactId}`);
      console.log(`    file: ${s.fileName}`);
      console.log(`    type: ${s.type}  ext: ${s.extension}`);
      console.log(`    ${s.storedClass} → ${s.proposedClass}  (${s.reason})`);
    }
  }

  if (INSPECT || DIAG_ONLY) return;

  // ── Phase 2: Classify unclassified only (default mode, no flags) ──
  if (!UPDATE && !DRY_RUN && !FORCE) {
    console.log("── Classifying unclassified only ──");
    let classified = 0;
    let skipped = 0;
    offset = 0;

    while (offset < totalCount) {
      const snap = await artifactsRef.orderBy("__name__").limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let batchOps = 0;

      for (const doc of snap.docs) {
        const d = doc.data();
        if (d.evidenceClass) { skipped++; continue; }

        const artifact = {
          id: doc.id, type: d.type, provider: d.provider,
          fileName: d.fileName, name: d.title, extension: d.extension,
          archivePosition: d.archivePosition, path: d.archivePosition,
          relationType: d.relationType, parentArtifactId: d.parentArtifactId,
          derivedFrom: d.derivedFrom, charCount: d.charCount,
          messageCount: d.messageCount, sizeBytes: d.sizeBytes,
          metadata: d.metadata || {},
        };

        const { evidenceClass, reason } = classifyEvidenceClass(artifact);
        if (!DRY_RUN) {
          batch.update(doc.ref, { evidenceClass, _ecReason: reason, _ecMigratedAt: FieldValue.serverTimestamp() });
          batchOps++;
        }
        classified++;
      }

      if (batchOps > 0 && !DRY_RUN) await batch.commit();
      offset += BATCH_SIZE;
      process.stdout.write(`  Classify: ${offset}/${totalCount} — ${classified} classified, ${skipped} skipped\r`);
    }
    process.stdout.write("\n");
    console.log(`── Results ──`);
    console.log(`  Total classified: ${classified} (skipped ${skipped})`);
  }

  if (UPDATE) {
    console.log(`── Update complete for ${uid}/${projectId} ──`);
  }
}

main().catch((err) => {
  console.error("Failed:", err);
  process.exit(1);
});
