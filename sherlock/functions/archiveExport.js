const archiver = require("archiver");
const crypto = require("crypto");
const path = require("path");
const unzipper = require("unzipper");
const { randomUUID } = require("crypto");
const { FieldPath, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { reconstructRecoveryArtifact } = require("./artifactReconstruction");
const { validateInventoryQuery, matchesFilters } = require("./recoveryQuery");
const ticketLedger = require("./recoveryTicketLedger");

const JOB_ID = "artifactArchiveExport";
const EXPORT_SCHEMA_VERSION = 1;
const EXPORT_VERSION = 1;
const BATCH_SIZE = 50;
const MAX_SELECTED_ITEMS = 500;
const MAX_ATTEMPTS = 3;
const LEASE_MS = 4 * 60 * 1000;
const EXPIRY_MS = 24 * 60 * 60 * 1000;
const TERMINAL = new Set(["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"]);

const CATEGORY_FOLDERS = {
  handoff: "Handoffs", architecture_note: "Documents/Architecture", milestone_report: "Milestones",
  plan: "Documents/Plans", application: "Applications", prompt: "Prompts",
  decision: "Documents/Decisions", code_or_configuration: "Code", document: "Documents",
  unclassified: "Unsorted"
};

function jobRef(db, uid, projectId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId).collection("recoveryJobs").doc(JOB_ID);
}

function entitlementPointerRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("exportEntitlementCases").doc(caseId);
}

function entitlementRef(db, uid, entitlementId) {
  return db.collection("users").doc(uid).collection("exportEntitlements").doc(entitlementId);
}

function cleanSegment(value, fallback = "Untitled") {
  const cleaned = String(value || fallback).normalize("NFKC")
    .replace(/[<>:"/\\|?*\u0000-\u001f]/g, " ")
    .replace(/\s+/g, " ").replace(/^\.+/g, "").replace(/[. ]+$/g, "").trim();
  return (cleaned || fallback).slice(0, 120);
}

function projectFolder(value) {
  const normalized = String(value || "").toLowerCase();
  if (normalized.includes("arche")) return "ARCHEngine";
  if (normalized.includes("sherlock")) return "SHERLOCK";
  if (normalized.includes("control") && normalized.includes("tower")) return "CONTROL-TOWER";
  if (normalized.includes("heliark")) return "HELIARK";
  return null;
}

function datePrefix(value) {
  const match = String(value || "").match(/^\d{4}-\d{2}-\d{2}/);
  return match ? `${match[0]}_` : "";
}

function allocateFilename(reconstruction, counts = {}) {
  const folder = projectFolder(reconstruction.project) || CATEGORY_FOLDERS[reconstruction.category] || "Unsorted";
  const stem = `${datePrefix(reconstruction.estimatedDate)}${cleanSegment(reconstruction.title)}`;
  const key = `${folder}/${stem}.md`.toLowerCase();
  const count = Number(counts[key] || 0) + 1;
  counts[key] = count;
  return `${folder}/${stem}${count > 1 ? ` (${count})` : ""}.md`;
}

function allocateNativeFilename(reconstruction, counts = {}) {
  const folder = projectFolder(reconstruction.project) || CATEGORY_FOLDERS[reconstruction.category] || "Unsorted";
  const sourceName = reconstruction.nativeSource?.displayFileName || reconstruction.nativeSource?.originalFileName || reconstruction.title;
  const extension = path.extname(String(sourceName || ""));
  const stem = `${datePrefix(reconstruction.estimatedDate)}${cleanSegment(path.basename(String(sourceName || reconstruction.title), extension))}`;
  const safeExtension = /^\.[a-z0-9]{1,12}$/i.test(extension) ? extension.toLowerCase() : "";
  const key = `${folder}/${stem}${safeExtension}`.toLowerCase();
  const count = Number(counts[key] || 0) + 1;
  counts[key] = count;
  return `${folder}/${stem}${count > 1 ? ` (${count})` : ""}${safeExtension}`;
}

function csvCell(value) {
  const text = String(value ?? "");
  return `"${text.replace(/"/g, '""')}"`;
}

function checksum(value) {
  return crypto.createHash("sha256").update(value, Buffer.isBuffer(value) ? undefined : "utf8").digest("hex");
}

async function readNativeSource(bucket, nativeSource) {
  const [sourceBuffer] = await bucket.file(nativeSource.storagePath).download();
  if (!nativeSource.archivePosition) return sourceBuffer;
  const archive = await unzipper.Open.buffer(sourceBuffer);
  const expected = String(nativeSource.archivePosition).replace(/\\/g, "/").replace(/^\/+/, "");
  const entry = archive.files.find((candidate) => (
    candidate.type === "File" &&
    String(candidate.path).replace(/\\/g, "/").replace(/^\/+/, "") === expected
  ));
  if (!entry) throw Object.assign(new Error("Original archive entry is unavailable."), { code: "NATIVE_ENTRY_NOT_FOUND" });
  return entry.buffer();
}

function archiveIndex(items, generatedAt, warningCount) {
  const categories = Object.entries(items.reduce((out, item) => {
    out[item.category] = (out[item.category] || 0) + 1; return out;
  }, {})).sort();
  return [
    "# SHERLOCK Archive", "", `Generated: ${generatedAt}`, `Artifacts: ${items.length}`,
    `Warnings: ${warningCount}`, "", "## Category totals", "",
    ...categories.map(([name, count]) => `- ${name}: ${count}`),
    "", "## Directory map", "",
    ...[...new Set(items.map((item) => item.exportFilename.split("/")[0]))].sort().map((name) => `- ${name}/`),
    "", "## Artifacts", "",
    ...items.map((item) => `- [${item.title}](${encodeURI(item.exportFilename)}) — ${item.category}; ${item.project || "Unsorted"}; confidence ${item.confidence}; source ${item.canonicalArtifactId}`)
  ].join("\n");
}

function sourceMap(items) {
  const header = ["Export filename", "Recovery ID", "Canonical artifact ID", "Conversation ID", "Message range", "Project", "Category", "Confidence"];
  return [header.map(csvCell).join(","), ...items.map((item) => [
    item.exportFilename, item.recoveryId, item.canonicalArtifactId, item.conversationId,
    `${item.messageRange?.start ?? 0}-${item.messageRange?.end ?? 0}`,
    item.project, item.category, item.confidence
  ].map(csvCell).join(","))].join("\n");
}

function normalizeSelection(input = {}) {
  const mode = input.mode || "all";
  if (!["all", "filtered", "selected"].includes(mode)) throw Object.assign(new Error("Unsupported export mode."), { code: "INVALID_EXPORT_MODE" });
  const selectedIds = [...new Set((input.selectedIds || []).map(String))];
  if (mode === "selected" && (!selectedIds.length || selectedIds.length > MAX_SELECTED_ITEMS || selectedIds.some((id) => !/^recovery_[a-f0-9]{24}$/.test(id)))) {
    throw Object.assign(new Error("Selected exports require 1 to 500 valid recovery IDs."), { code: "INVALID_SELECTION" });
  }
  const filters = mode === "filtered" ? validateInventoryQuery({ ...(input.filters || {}), pageSize: 50, cursor: null }) : null;
  if (filters) filters.cursor = null;
  return { mode, selectedIds, filters };
}

function leaseExpired(job, nowMs) {
  const value = job?.leaseExpiresAt;
  return !value?.toMillis || value.toMillis() <= nowMs;
}

async function claimJob({ db, uid, caseId, projectId, input, ticketRun = null, nowMs = Date.now(), workerId = randomUUID() }) {
  const ref = jobRef(db, uid, projectId);
  const requested = input ? normalizeSelection(input) : null;
  if (requested && requested.mode === "filtered") {
    throw Object.assign(new Error("A Recovery Export purchase covers one complete case archive."), { code: "FULL_CASE_EXPORT_REQUIRED" });
  }
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const current = snapshot.exists ? snapshot.data() : null;
    if (current?.status === "running" && !leaseExpired(current, nowMs)) throw Object.assign(new Error("An export is already running."), { code: "ACTIVE_EXPORT_EXISTS" });
    if (!requested && !current) throw Object.assign(new Error("No resumable export exists."), { code: "EXPORT_NOT_FOUND" });
    if (current?.status === "complete" && !requested) return { alreadyComplete: true, job: current, ref };
    const retry = current && ["failed", "timed_out"].includes(current.status);
    const attempt = requested ? 1 : retry ? Number(current.attempt || 1) + 1 : Number(current?.attempt || 1);
    if (attempt > MAX_ATTEMPTS) throw Object.assign(new Error("Maximum export attempts reached."), { code: "MAX_ATTEMPTS" });
    const reset = Boolean(requested);
    if (reset && !ticketRun?.exportId) throw Object.assign(new Error("A reserved Recovery Ticket run is required."), { code: "ENTITLEMENT_REQUIRED" });
    const exportId = reset ? ticketRun.exportId : current?.exportId;
    if (!exportId) throw Object.assign(new Error("The export has no durable run."), { code: "EXPORT_RUN_NOT_FOUND" });
    const base = reset ? {
      jobId: JOB_ID, userId: uid, caseId, projectId, selection: requested,
      cursor: null, selectionIndex: 0, processedCount: 0, exportedCount: 0,
      skippedCount: 0, warningCount: 0, warningCounts: {}, filenameCounts: {}, attempt: 1,
      maxAttempts: MAX_ATTEMPTS, schemaVersion: EXPORT_SCHEMA_VERSION,
      startedAt: Timestamp.fromMillis(nowMs), exportId,
      artifactAllowance: Number(ticketRun.artifactAllowance || 0),
      batchSize: BATCH_SIZE
    } : current;
    const next = {
      ...base, status: "running", stage: reset ? "preparing_archive" : "reconstructing_documents",
      attempt, leaseOwner: workerId, leaseExpiresAt: Timestamp.fromMillis(nowMs + LEASE_MS),
      updatedAt: Timestamp.fromMillis(nowMs), completedAt: null, failureCategory: null,
      downloadPath: reset ? null : base.downloadPath || null
    };
    transaction.set(ref, next);
    return { alreadyComplete: false, job: next, ref, workerId, reset };
  });
}

async function clearPrefix(bucket, prefix) {
  await bucket.deleteFiles({ prefix, force: true }).catch(() => {});
}

async function selectedBatch(project, selection, job) {
  if (selection.mode === "selected") {
    const ids = selection.selectedIds.slice(job.selectionIndex, job.selectionIndex + BATCH_SIZE);
    const snapshots = await Promise.all(ids.map((id) => project.collection("recoveryArtifacts").doc(id).get()));
    if (snapshots.some((snapshot) => !snapshot.exists)) throw Object.assign(new Error("A selected recovery artifact is unavailable."), { code: "INVALID_SELECTION" });
    return { docs: snapshots, cursor: null, nextIndex: job.selectionIndex + snapshots.length, complete: job.selectionIndex + snapshots.length >= selection.selectedIds.length };
  }
  let query = project.collection("recoveryArtifacts").orderBy(FieldPath.documentId()).limit(BATCH_SIZE + 1);
  if (job.cursor) query = query.startAfter(job.cursor);
  const snapshot = await query.get();
  const scanned = snapshot.docs.slice(0, BATCH_SIZE);
  const docs = (selection.mode === "filtered" ? scanned.filter((doc) => matchesFilters({ recoveryId: doc.id, ...doc.data() }, selection.filters)) : scanned).slice(0, BATCH_SIZE);
  const cursorDoc = scanned[scanned.length - 1];
  return { docs, cursor: cursorDoc?.id || job.cursor || null, nextIndex: 0, complete: snapshot.size <= BATCH_SIZE };
}

function warningTaxonomy(codes = []) {
  const counts = { informational: 0, recoverable: 0, artifactFailures: 0, jobFailures: 0, categories: {} };
  for (const raw of codes) {
    const code = String(raw || "RECONSTRUCTION_WARNING");
    counts.categories[code] = Number(counts.categories[code] || 0) + 1;
    if (["POSSIBLE_DUPLICATE"].includes(code)) counts.informational++;
    else if (code === "ARTIFACT_RECONSTRUCTION_FAILED") counts.artifactFailures++;
    else if (code === "JOB_FAILURE") counts.jobFailures++;
    else counts.recoverable++;
  }
  return counts;
}

function mergeWarningCounts(current = {}, next = {}) {
  const merged = { ...current };
  for (const [key, value] of Object.entries(next)) merged[key] = Number(merged[key] || 0) + Number(value || 0);
  return merged;
}

async function packageArchive({ db, bucket, uid, projectId, job, ref }) {
  await ref.update({ stage: "generating_metadata", updatedAt: FieldValue.serverTimestamp() });
  const itemSnapshot = await ref.collection("items").orderBy("exportFilename").get();
  const items = itemSnapshot.docs.map((doc) => doc.data());
  if (!items.length) throw Object.assign(new Error("No recoverable artifacts were available for export."), { code: "EMPTY_EXPORT" });
  const generatedAt = new Date().toISOString();
  const categoryCounts = {}, projectCounts = {};
  items.forEach((item) => {
    categoryCounts[item.category] = (categoryCounts[item.category] || 0) + 1;
    projectCounts[item.project || "Unsorted"] = (projectCounts[item.project || "Unsorted"] || 0) + 1;
  });
  const manifest = {
    schemaVersion: EXPORT_SCHEMA_VERSION, exportVersion: EXPORT_VERSION, generatedAt,
    totals: {
      artifacts: items.length,
      processed: Number(job.processedCount || 0),
      packaged: items.length,
      skipped: Number(job.skippedCount || 0),
      warnings: Number(job.warningCount || 0)
    },
    warningCounts: job.warningCounts || {},
    categoryCounts, projectCounts,
    artifacts: items.map(({ tempStoragePath, ...item }) => item)
  };
  const index = archiveIndex(items, generatedAt, Number(job.warningCount || 0));
  const csv = sourceMap(items);
  const prefix = `users/${uid}/projects/${projectId}/exports/${JOB_ID}/${job.exportId}`;
  const archivePath = `${prefix}/SHERLOCK-Archive.zip`;
  const downloadToken = randomUUID();
  const output = bucket.file(archivePath).createWriteStream({
    resumable: false,
    contentType: "application/zip",
    metadata: {
      cacheControl: "private, max-age=0",
      contentDisposition: 'attachment; filename="SHERLOCK-Archive.zip"',
      metadata: { firebaseStorageDownloadTokens: downloadToken }
    }
  });
  const zip = archiver("zip", { zlib: { level: 9 } });
  const completed = new Promise((resolve, reject) => {
    output.on("finish", resolve); output.on("error", reject); zip.on("error", reject);
  });
  zip.pipe(output);
  zip.append(index, { name: "SHERLOCK-Archive/archive-index.md" });
  zip.append(JSON.stringify(manifest, null, 2), { name: "SHERLOCK-Archive/manifest.json" });
  zip.append(csv, { name: "SHERLOCK-Archive/source-map.csv" });
  for (const item of items) zip.append(bucket.file(item.tempStoragePath).createReadStream(), { name: `SHERLOCK-Archive/${item.exportFilename}` });
  await ref.update({ stage: "packaging_archive", updatedAt: FieldValue.serverTimestamp() });
  await zip.finalize();
  await completed;
  const [metadata] = await bucket.file(archivePath).getMetadata();
  const expiresAt = Timestamp.fromMillis(Date.now() + EXPIRY_MS);
  const status = Number(job.warningCount || 0) ? "complete_with_warnings" : "complete";
  const manifestHash = checksum(JSON.stringify(manifest));
  await ticketLedger.commitDelivery({
    db, uid, caseId: job.caseId, projectId, run: {
      exportId: job.exportId,
      artifactAllowance: job.artifactAllowance,
      ticketsConsumed: Math.ceil(Number(job.artifactAllowance || 0) / ticketLedger.TICKET_CAPACITY)
    },
    artifactIds: items.map((item) => item.recoveryId),
    manifestHash
  });
  const pointerRef = entitlementPointerRef(db, uid, job.caseId);
  const pointerSnap = await pointerRef.get();
  if (pointerSnap.exists && pointerSnap.data().status === "available") {
    await pointerRef.update({ status: "consumed", updatedAt: FieldValue.serverTimestamp() }).catch(() => {});
  }
  await db.runTransaction(async (transaction) => {
    transaction.update(ref, {
      status, stage: "archive_complete", exportedCount: items.length, downloadPath: archivePath,
      packagedCount: items.length, manifestCount: items.length,
      archiveBytes: Number(metadata.size || 0), manifestChecksum: manifestHash,
      downloadToken,
      expiresAt, leaseOwner: null, leaseExpiresAt: null, completedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
  });
  return { status, stage: "archive_complete", exportedCount: items.length, downloadPath: archivePath, archiveBytes: Number(metadata.size || 0), expiresAt };
}

async function processExportBatch({ db, bucket, uid, caseId, projectId, input = null }) {
  let ticketRun = null;
  if (input) {
    const totalSnapshot = await db.collection("users").doc(uid).collection("projects").doc(projectId)
      .collection("recoveryArtifacts").count().get();
    const exportId = `export_${randomUUID()}`;
    const reserved = await ticketLedger.reserveRun({
      db, uid, caseId, projectId, exportId,
      canonicalTotal: Number(totalSnapshot.data().count || 0)
    });
    ticketRun = reserved.run;
  } else {
    const existing = await jobRef(db, uid, projectId).get();
    if (existing.exists && ["failed", "timed_out"].includes(existing.data().status) && existing.data().exportId) {
      ticketRun = await ticketLedger.reReserveRun({
        db, uid, caseId, exportId: existing.data().exportId
      });
    }
  }
  const claim = await claimJob({ db, uid, caseId, projectId, input, ticketRun });
  if (claim.alreadyComplete) return claim.job;
  const { ref, workerId } = claim;
  let job = claim.job;
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const prefix = `users/${uid}/projects/${projectId}/exports/${JOB_ID}/${job.exportId}`;
  try {
    if (claim.reset) {
      await clearPrefix(bucket, prefix);
      const oldItems = await ref.collection("items").listDocuments();
      await Promise.all(oldItems.map((item) => item.delete()));
    }
    if (!Number(job.exportTargetItems || 0)) {
      const totalSnapshot = await project.collection("recoveryArtifacts").count().get();
      const canonicalTotalItems = Number(totalSnapshot.data().count || 0);
      const selectedLimit = job.selection?.mode === "selected"
        ? Number(job.selection.selectedIds?.length || 0)
        : canonicalTotalItems;
      const exportTargetItems = Math.min(
        canonicalTotalItems,
        selectedLimit,
        Number(job.artifactAllowance || 0)
      );
      const exportTargetBatches = Math.max(1, Math.ceil(exportTargetItems / BATCH_SIZE));
      await ref.update({
        canonicalTotalItems,
        exportTargetItems,
        totalItems: exportTargetItems,
        batchSize: BATCH_SIZE,
        exportTargetBatches,
        totalBatches: exportTargetBatches,
        heartbeatAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      });
      job = {
        ...job,
        canonicalTotalItems,
        exportTargetItems,
        totalItems: exportTargetItems,
        batchSize: BATCH_SIZE,
        exportTargetBatches,
        totalBatches: exportTargetBatches
      };
    }
    const remainingAllowance = Math.max(0, Number(job.artifactAllowance || 0) - Number(job.processedCount || 0));
    const isSelectedMode = job.selection?.mode === "selected";
    const page = remainingAllowance === 0 ? {
      docs: [], cursor: job.cursor, exhausted: true, complete: true, nextIndex: 0
    } : isSelectedMode
      ? await selectedBatch(project, job.selection, job)
      : await ticketLedger.selectUndelivered({
      db, uid, caseId, projectId, run: { exportId: job.exportId },
      limit: Math.min(BATCH_SIZE, remainingAllowance),
      cursor: job.cursor
    });
    if (!isSelectedMode) {
      page.complete = page.exhausted || page.docs.length >= remainingAllowance;
      page.nextIndex = 0;
    }
    let warnings = 0, skipped = 0;
    const warningCodes = [];
    const counts = { ...(job.filenameCounts || {}) };
    for (const document of page.docs) {
      const current = await ref.get();
      if (!current.exists || current.data().leaseOwner !== workerId || current.data().status !== "running") throw Object.assign(new Error("Stale export worker rejected."), { code: "STALE_WORKER" });
      try {
        const reconstruction = await reconstructRecoveryArtifact({ project, bucket, recoveryId: document.id });
        const nativeContent = reconstruction.nativeSource
          ? await readNativeSource(bucket, reconstruction.nativeSource)
          : null;
        const exportFilename = nativeContent
          ? allocateNativeFilename(reconstruction, counts)
          : allocateFilename(reconstruction, counts);
        const tempStoragePath = `${prefix}/items/${document.id}${path.extname(exportFilename) || ".md"}`;
        const exportedContent = nativeContent || reconstruction.content;
        await bucket.file(tempStoragePath).save(exportedContent, {
          resumable: false,
          contentType: nativeContent
            ? reconstruction.nativeSource.mimeType
            : "text/markdown; charset=utf-8",
          metadata: { cacheControl: "private, max-age=0" }
        });
        const item = {
          recoveryId: document.id, exportFilename, title: reconstruction.title,
          category: reconstruction.category, project: reconstruction.project || "Unsorted",
          estimatedDate: reconstruction.estimatedDate, origin: reconstruction.origin,
          confidence: reconstruction.confidence, warnings: reconstruction.warnings,
          exactDuplicateOf: reconstruction.duplicate.exactDuplicateOf,
          revisionGroupId: reconstruction.revision.revisionGroupId,
          revisionIndex: reconstruction.revision.revisionIndex,
          canonicalArtifactId: reconstruction.provenance.canonicalArtifactId,
          conversationId: reconstruction.provenance.conversationId,
          messageRange: reconstruction.provenance.messageRange,
          checksum: checksum(exportedContent),
          exportMode: nativeContent ? "original_binary" : "reconstructed_text",
          originalFileName: reconstruction.nativeSource?.originalFileName || null,
          mimeType: reconstruction.nativeSource?.mimeType || "text/markdown",
          tempStoragePath
        };
        await ref.collection("items").doc(document.id).set(item);
        warnings += item.warnings.length;
        warningCodes.push(...item.warnings);
      } catch {
        warnings++; skipped++; warningCodes.push("ARTIFACT_RECONSTRUCTION_FAILED");
      }
    }
    const processed = Number(job.processedCount || 0) + page.docs.length;
    const taxonomy = warningTaxonomy(warningCodes);
    const update = {
      status: page.complete ? "running" : "queued",
      stage: page.complete ? "generating_metadata" : "waiting_for_next_batch",
      cursor: page.cursor, selectionIndex: page.nextIndex, processedCount: processed,
      canonicalTotalItems: Number(job.canonicalTotalItems || 0),
      exportTargetItems: Number(job.exportTargetItems || job.totalItems || 0),
      totalItems: Number(job.exportTargetItems || job.totalItems || 0),
      batchSize: Number(job.batchSize || BATCH_SIZE),
      currentBatch: Math.max(1, Math.ceil(processed / BATCH_SIZE)),
      exportTargetBatches: Number(job.exportTargetBatches || Math.max(1, Math.ceil(Number(job.exportTargetItems || job.totalItems || 0) / BATCH_SIZE))),
      totalBatches: Number(job.exportTargetBatches || Math.max(1, Math.ceil(Number(job.exportTargetItems || job.totalItems || 0) / BATCH_SIZE))),
      continuationState: page.complete ? "finalizing" : "continuing_automatically",
      exportedCount: processed - Number(job.skippedCount || 0) - skipped,
      skippedCount: Number(job.skippedCount || 0) + skipped,
      warningCount: Number(job.warningCount || 0) + warnings,
      warningCounts: mergeWarningCounts(job.warningCounts, taxonomy.categories),
      filenameCounts: counts, leaseOwner: page.complete ? workerId : null,
      leaseExpiresAt: page.complete ? Timestamp.fromMillis(Date.now() + LEASE_MS) : null,
      heartbeatAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    };
    await ref.update(update);
    job = { ...job, ...update };
    if (page.complete) return packageArchive({ db, bucket, uid, projectId, job, ref });
    return job;
  } catch (error) {
    await ticketLedger.releaseRun({ db, uid, caseId, exportId: job.exportId });
    await releaseReservedEntitlement({ db, uid, caseId, entitlementId: job.entitlementId, ref, status: "failed", error });
    throw error;
  }
}

async function releaseReservedEntitlement({ db, uid, caseId, entitlementId, ref, status, error }) {
  if (!entitlementId) return;
  await db.runTransaction(async (transaction) => {
    const paidRef = entitlementRef(db, uid, entitlementId);
    const pointerRef = entitlementPointerRef(db, uid, caseId);
    const paidSnapshot = await transaction.get(paidRef);
    if (paidSnapshot.exists && paidSnapshot.data().status === "reserved" &&
        paidSnapshot.data().exportJobId === JOB_ID) {
      transaction.update(paidRef, {
        status: "available", reservedAt: null, exportJobId: null,
        lastReleaseReason: String(error?.code || status || "EXPORT_FAILED").slice(0, 100)
      });
      transaction.update(pointerRef, {
        status: "available", updatedAt: FieldValue.serverTimestamp()
      });
    }
    if (ref) transaction.set(ref, {
      status, stage: status, failureCategory: String(error?.code || "EXPORT_FAILED").slice(0, 100),
      leaseOwner: null, leaseExpiresAt: null, completedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  });
}

async function getDownload({ db, bucket, uid, projectId }) {
  const snapshot = await jobRef(db, uid, projectId).get();
  const job = snapshot.exists ? snapshot.data() : null;
  if (!job || !["complete", "complete_with_warnings"].includes(job.status) || !job.downloadPath) throw Object.assign(new Error("Archive is not ready."), { code: "EXPORT_NOT_READY" });
  if (job.expiresAt?.toMillis?.() <= Date.now()) throw Object.assign(new Error("Archive download has expired."), { code: "EXPORT_EXPIRED" });
  if (!job.downloadToken) throw Object.assign(new Error("Archive download token is unavailable."), { code: "EXPORT_NOT_READY" });
  const path = encodeURIComponent(job.downloadPath);
  const url = `https://firebasestorage.googleapis.com/v0/b/${bucket.name}/o/${path}?alt=media&token=${encodeURIComponent(job.downloadToken)}`;
  const expiresInSeconds = Math.max(0, Math.floor((job.expiresAt.toMillis() - Date.now()) / 1000));
  return { url, fileName: "SHERLOCK-Archive.zip", expiresInSeconds, archiveBytes: job.archiveBytes || null };
}

async function cancelExport({ db, bucket, uid, projectId }) {
  const ref = jobRef(db, uid, projectId);
  const snapshot = await ref.get();
  if (!snapshot.exists || TERMINAL.has(snapshot.data().status)) return { cancelled: false };
  await clearPrefix(bucket, `users/${uid}/projects/${projectId}/exports/${JOB_ID}`);
  await releaseReservedEntitlement({
    db, uid, caseId: snapshot.data().caseId, entitlementId: snapshot.data().entitlementId,
    ref, status: "cancelled", error: { code: "EXPORT_CANCELLED" }
  });
  return { cancelled: true };
}

async function cleanupExpiredExports({ db, bucket, now = Timestamp.now(), limit = 100 }) {
  const snapshot = await db.collectionGroup("recoveryJobs").where("expiresAt", "<=", now).limit(limit).get();
  let cleaned = 0;
  for (const document of snapshot.docs) {
    if (document.id !== JOB_ID) continue;
    const data = document.data();
    await clearPrefix(bucket, `users/${data.userId}/projects/${data.projectId}/exports/${JOB_ID}`);
    await db.recursiveDelete(document.ref);
    cleaned++;
  }
  return { scanned: snapshot.size, cleaned };
}

async function releaseStaleExportReservations({ db, now = Timestamp.now(), limit = 200 }) {
  const snapshot = await db.collectionGroup("recoveryJobs").limit(limit).get();
  let released = 0;
  for (const document of snapshot.docs) {
    if (document.id !== JOB_ID) continue;
    const job = document.data();
    if (job.status !== "running" || !job.leaseExpiresAt?.toMillis ||
        job.leaseExpiresAt.toMillis() > now.toMillis()) continue;
    await releaseReservedEntitlement({
      db, uid: job.userId, caseId: job.caseId, entitlementId: job.entitlementId,
      ref: document.ref, status: "timed_out", error: { code: "EXPORT_TIMED_OUT" }
    });
    released++;
  }
  return { scanned: snapshot.size, released };
}

async function continueQueuedExports({ db, bucket, limit = 10 }) {
  const snapshot = await db.collectionGroup("recoveryJobs").where("status", "==", "queued").limit(limit).get();
  let continued = 0;
  let failed = 0;
  for (const document of snapshot.docs) {
    if (document.id !== JOB_ID) continue;
    const job = document.data();
    if (!job.userId || !job.caseId || !job.projectId) continue;
    try {
      await processExportBatch({
        db, bucket, uid: job.userId, caseId: job.caseId, projectId: job.projectId
      });
      continued++;
    } catch {
      failed++;
    }
  }
  return { scanned: snapshot.size, continued, failed };
}

module.exports = {
  JOB_ID, EXPORT_SCHEMA_VERSION, EXPORT_VERSION, BATCH_SIZE, MAX_SELECTED_ITEMS,
  MAX_ATTEMPTS, LEASE_MS, EXPIRY_MS, TERMINAL, CATEGORY_FOLDERS,
  cleanSegment, projectFolder, datePrefix, allocateFilename, allocateNativeFilename, readNativeSource, csvCell, checksum,
  archiveIndex, sourceMap, normalizeSelection, leaseExpired, warningTaxonomy, mergeWarningCounts, selectedBatch, claimJob,
  processExportBatch, getDownload, cancelExport, cleanupExpiredExports,
  entitlementPointerRef, entitlementRef, releaseReservedEntitlement,
  releaseStaleExportReservations, continueQueuedExports
};
