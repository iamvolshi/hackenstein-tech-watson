const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { getStorage } = require("firebase-admin/storage");
const { logger } = require("firebase-functions");
const { sourceInvestigationId } = require("./identityRelationships");
const { refreshRecoverySummary } = require("./ingestion/recoveryInventory");
const { releaseReservedEntitlement } = require("./archiveExport");

function db() {
  return getFirestore();
}

const PROJECT_RESET_COLLECTIONS = [
  "sources",
  "artifacts",
  "recoveryArtifacts",
  "recoveryArtifactEdits",
  "scanResults",
  "timelineEvents",
  "chronology_buckets",
  "candidateSessions",
  "sourceSignals",
  "transcripts",
  "reconstructedProjects",
  "narrativeEvents",
  "projectArcs",
  "agentLogs",
  "temporalSummaries",
  "chronosJobs",
  "state"
];

const RESET_STAGES = [
  { id: "removing_evidence", label: "Removing evidence" },
  { id: "removing_investigations", label: "Removing investigations" },
  { id: "removing_specialist_telemetry", label: "Removing specialist telemetry" },
  { id: "removing_chronos_summaries", label: "Removing Chronos summaries" },
  { id: "resetting_mission_control", label: "Resetting Mission Control" }
];

const RESET_STAGE_LABELS = Object.fromEntries(RESET_STAGES.map((stage) => [stage.id, stage.label]));
const RESET_TOTAL_STAGES = RESET_STAGES.length;
const RESET_PROGRESS_INTERVAL = 100;
const DELETE_CONCURRENCY = 10;

const EVIDENCE_COLLECTIONS = [
  "sources",
  "artifacts",
  "recoveryArtifacts",
  "recoveryArtifactEdits",
  "scanResults",
  "timelineEvents",
  "chronology_buckets",
  "candidateSessions",
  "sourceSignals",
  "transcripts",
  "reconstructedProjects",
  "narrativeEvents",
  "projectArcs"
];
const CHRONOS_COLLECTIONS = ["temporalSummaries", "chronosJobs"];
const TELEMETRY_COLLECTIONS = ["agentTelemetry", "agentLogs"];
const MISSION_CONTROL_COLLECTIONS = ["state"];

function ensureStageStats(results, stage) {
  if (!results.stageCounts[stage]) {
    results.stageCounts[stage] = { deletedDocs: 0, deletedStorageFiles: 0 };
  }
  return results.stageCounts[stage];
}

function addDeletedDocs(results, stage, count) {
  const delta = Number(count || 0);
  if (delta <= 0) return;
  results.deletedDocs += delta;
  results.stageDeletedDocs += delta;
  ensureStageStats(results, stage).deletedDocs += delta;
}

function addDeletedStorageFiles(results, stage, count) {
  const delta = Number(count || 0);
  if (delta <= 0) return;
  results.deletedStorageFiles += delta;
  results.stageDeletedStorageFiles += delta;
  ensureStageStats(results, stage).deletedStorageFiles += delta;
}

async function reportProgress(results, update = {}) {
  if (typeof results.onProgress !== "function") return;
  await results.onProgress({
    status: "running",
    stage: results.stage,
    stageLabel: RESET_STAGE_LABELS[results.stage] || results.stageLabel || "Reset in progress",
    deletedDocs: results.deletedDocs,
    deletedStorageFiles: results.deletedStorageFiles,
    stageDeletedDocs: results.stageDeletedDocs,
    stageDeletedStorageFiles: results.stageDeletedStorageFiles,
    completedStages: results.completedStages,
    totalStages: RESET_TOTAL_STAGES,
    completedStageIds: [...results.completedStageIds],
    stageCounts: results.stageCounts,
    ...update
  });
}

async function beginStage(results, stage) {
  results.stage = stage;
  results.stageLabel = RESET_STAGE_LABELS[stage] || stage;
  results.stageDeletedDocs = 0;
  results.stageDeletedStorageFiles = 0;
  ensureStageStats(results, stage);
  await reportProgress(results, { stageStartedAt: FieldValue.serverTimestamp() });
}

async function completeStage(results, stage) {
  if (!results.completedStageIds.includes(stage)) {
    results.completedStageIds.push(stage);
  }
  results.completedStages = results.completedStageIds.length;
  await reportProgress(results, { stageCompletedAt: FieldValue.serverTimestamp() });
}

async function deleteCollection(collectionRef, options = {}) {
  let count = 0;
  const pageSize = 500;
  let lastDoc = null;
  while (true) {
    let query = collectionRef.orderBy("__name__").limit(pageSize);
    if (lastDoc) query = query.startAfter(lastDoc);
    const snapshot = await query.get();
    if (snapshot.docs.length === 0) break;
    lastDoc = snapshot.docs[snapshot.docs.length - 1];
    const refs = snapshot.docs.map((d) => d.ref);
    for (let i = 0; i < refs.length; i += DELETE_CONCURRENCY) {
      const batch = refs.slice(i, i + DELETE_CONCURRENCY);
      const counts = await Promise.all(batch.map((ref) => deleteDocumentTree(ref)));
      count += counts.reduce((sum, n) => sum + n, 0);
    }
    if (typeof options.onProgress === "function" && count % RESET_PROGRESS_INTERVAL === 0) {
      await options.onProgress(count);
    }
  }
  if (typeof options.onProgress === "function") {
    await options.onProgress(count);
  }
  return count;
}

async function deleteDocumentTree(docRef) {
  let count = 0;
  const subcollections = await docRef.listCollections();
  for (const sub of subcollections) {
    count += await deleteCollection(sub);
  }
  await docRef.delete().catch(() => {});
  count++;
  return count;
}

async function deleteUserData({ uid, caseId, projectId, sourceId, deleteAll, onProgress, relationship = null }) {
  const results = {
    deletedDocs: 0,
    deletedStorageFiles: 0,
    errors: [],
    onProgress,
    stage: null,
    stageLabel: null,
    stageDeletedDocs: 0,
    stageDeletedStorageFiles: 0,
    completedStages: 0,
    completedStageIds: [],
    stageCounts: {}
  };

  if (!sourceId && !deleteAll) {
    return { error: "Provide sourceId or set deleteAll=true" };
  }

  const containerCollection = relationship?.containerCollection || "projects";
  const containerId = relationship?.containerId || projectId;
  const projectBase = db()
    .collection("users").doc(uid)
    .collection(containerCollection).doc(containerId);

  try {
    if (sourceId) {
      await deleteSingleSource(uid, caseId, containerCollection, containerId, sourceId, projectBase, results);
    } else if (deleteAll) {
      if (
        !relationship ||
        relationship.uid !== uid ||
        relationship.caseId !== caseId ||
        relationship.projectId !== projectId
      ) {
        throw new Error("PREVALIDATED_RELATIONSHIP_REQUIRED");
      }
      await deleteAllUserData(relationship, projectBase, results);
    }
  } catch (err) {
    logger.error("DELETE_USER_DATA_ERROR", { uid, projectId, containerCollection, containerId, sourceId, error: err.message });
    results.errors.push(err.message);
  }

  return results;
}

async function deleteSingleSource(uid, caseId, containerCollection, containerId, sourceId, projectBase, results) {
  const invId = sourceInvestigationId({ uid, caseId, projectId: containerId, sourceId });

  const artifactsSnap = await projectBase.collection("artifacts")
    .where("sourceId", "==", sourceId).get();
  for (const doc of artifactsSnap.docs) {
    await doc.ref.delete().catch(() => {});
    results.deletedDocs++;
  }

  const recoverySnap = await projectBase.collection("recoveryArtifacts")
    .where("sourceId", "==", sourceId).get();
  for (const doc of recoverySnap.docs) {
    await doc.ref.delete().catch(() => {});
    results.deletedDocs++;
  }
  await refreshRecoverySummary({ db: db(), uid, projectId: containerId });
  await projectBase.collection("recoveryJobs").doc("artifactRecoveryBackfill").delete().catch(() => {});
  results.deletedDocs++;
  const exportJobRef = projectBase.collection("recoveryJobs").doc("artifactArchiveExport");
  const exportJobSnapshot = await exportJobRef.get();
  if (exportJobSnapshot.exists) {
    const exportJob = exportJobSnapshot.data();
    await releaseReservedEntitlement({
      db: db(), uid, caseId, entitlementId: exportJob.entitlementId,
      ref: exportJobRef, status: "cancelled",
      error: { code: "SOURCE_DELETED_DURING_EXPORT" }
    });
    results.deletedDocs += await deleteDocumentTree(exportJobRef);
  }

  await projectBase.collection("sources").doc(sourceId).delete().catch(() => {});
  results.deletedDocs++;

  await projectBase.collection("scanResults").doc(sourceId).delete().catch(() => {});
  results.deletedDocs++;

  await projectBase.collection("sourceSignals").doc(sourceId).delete().catch(() => {});
  results.deletedDocs++;

  const eventsSnap = await projectBase.collection("timelineEvents")
    .where("sourceId", "==", sourceId).get();
  for (const doc of eventsSnap.docs) {
    await doc.ref.delete().catch(() => {});
    results.deletedDocs++;
  }

  const jobsSnap = await db().collection("jobs")
    .where("sourceId", "==", sourceId)
    .where("uid", "==", uid)
    .where("projectId", "==", containerId)
    .get();
  for (const doc of jobsSnap.docs) {
    await doc.ref.delete().catch(() => {});
    results.deletedDocs++;
  }

  const invRef = db().collection("investigations").doc(invId);
  const invSnap = await invRef.get();
  if (invSnap.exists) {
    results.deletedDocs += await deleteDocumentTree(invRef);
  }

  const storagePrefix = `users/${uid}/${containerCollection}/${containerId}/sources/${sourceId}`;
  try {
    const [files] = await getStorage().bucket().getFiles({ prefix: storagePrefix });
    for (const file of files) {
      await file.delete().catch(() => {});
      results.deletedStorageFiles++;
    }
  } catch (err) {
    logger.warn("STORAGE_CLEANUP_FAILED", { prefix: storagePrefix, error: err.message });
  }
  const exportPrefix = `users/${uid}/${containerCollection}/${containerId}/exports/artifactArchiveExport`;
  try {
    const [files] = await getStorage().bucket().getFiles({ prefix: exportPrefix });
    for (const file of files) {
      await file.delete().catch(() => {});
      results.deletedStorageFiles++;
    }
  } catch (err) {
    logger.warn("EXPORT_STORAGE_CLEANUP_FAILED", { prefix: exportPrefix, error: err.message });
  }

  logger.info("delete_source_complete", {
    uid,
    containerCollection,
    containerId,
    sourceId,
    investigationId: invId,
    deletedDocs: results.deletedDocs,
    deletedStorageFiles: results.deletedStorageFiles
  });
}

async function validateResetScope(relationship, projectBase) {
  const { uid, caseId, projectId, legacy, containerCollection, containerId } = relationship;
  const sourcesSnap = await projectBase.collection("sources").get();
  let jobsSnap;
  let invSnap;
  if (containerCollection === "cases") {
    jobsSnap = await db().collection("jobs")
      .where("uid", "==", uid)
      .where("caseId", "==", caseId)
      .get();
    invSnap = await db().collection("investigations")
      .where("userId", "==", uid)
      .where("caseId", "==", caseId)
      .get();
  } else {
    jobsSnap = await db().collection("jobs")
      .where("uid", "==", uid)
      .where("projectId", "==", projectId)
      .get();
    invSnap = await db().collection("investigations")
      .where("userId", "==", uid)
      .where("projectId", "==", projectId)
      .get();
  }
  const relationshipBoundDocs = [...sourcesSnap.docs, ...invSnap.docs];
  const crossCase = relationshipBoundDocs.find((doc) => {
    const recordCaseId = doc.data().caseId;
    return recordCaseId ? recordCaseId !== caseId : !legacy;
  }) || jobsSnap.docs.find((doc) => (
    doc.data().caseId && doc.data().caseId !== caseId
  ));
  if (crossCase) {
    throw new Error("CROSS_CASE_DATA_DETECTED");
  }
  return { sourcesSnap, jobsSnap, invSnap };
}

async function deleteAllUserData(relationship, projectBase, results) {
  const { uid, caseId, projectId, containerCollection, containerId } = relationship;
  const { sourcesSnap, jobsSnap, invSnap } = await validateResetScope(relationship, projectBase);
  const sourceIds = sourcesSnap.docs.map((d) => d.id);
  const allInvIds = new Set(sourceIds.map((sourceId) => (
    sourceInvestigationId({ uid, caseId, projectId: containerId, sourceId })
  )));
  for (const doc of invSnap.docs) {
    allInvIds.add(doc.id);
  }

  await beginStage(results, "removing_evidence");
  for (const name of EVIDENCE_COLLECTIONS) {
    const count = await deleteCollection(projectBase.collection(name));
    addDeletedDocs(results, "removing_evidence", count);
    await reportProgress(results, { detail: `${name}: ${count} document(s) removed` });
  }
  const recoveryJobs = await projectBase.collection("recoveryJobs").listDocuments();
  for (const job of recoveryJobs) {
    if (job.id === "artifactArchiveExport") continue;
    const count = await deleteDocumentTree(job);
    addDeletedDocs(results, "removing_evidence", count);
  }

  let deletedJobs = 0;
  for (const doc of jobsSnap.docs) {
    deletedJobs += await deleteDocumentTree(doc.ref);
  }
  addDeletedDocs(results, "removing_evidence", deletedJobs);
  await reportProgress(results, { detail: `jobs: ${deletedJobs} document(s) removed` });

  const storagePrefix = `users/${uid}/${containerCollection}/${containerId}`;
  try {
    const [files] = await getStorage().bucket().getFiles({ prefix: storagePrefix });
    let deletedFiles = 0;
    for (const file of files) {
      if (file.name.includes("/exports/")) continue;
      await file.delete().catch(() => {});
      deletedFiles++;
    }
    addDeletedStorageFiles(results, "removing_evidence", deletedFiles);
    await reportProgress(results, { detail: `storage: ${deletedFiles} file(s) removed` });
  } catch (err) {
    logger.warn("STORAGE_CLEANUP_FAILED", { prefix: storagePrefix, error: err.message });
  }
  await completeStage(results, "removing_evidence");

  await beginStage(results, "removing_investigations");
  let deletedInvestigations = 0;
  for (const invId of allInvIds) {
    const invRef = db().collection("investigations").doc(invId);
    const snap = await invRef.get();
    if (snap.exists) {
      deletedInvestigations += await deleteDocumentTree(invRef);
    }
  }
  addDeletedDocs(results, "removing_investigations", deletedInvestigations);
  await reportProgress(results, { detail: `investigations: ${deletedInvestigations} document(s) removed` });
  await completeStage(results, "removing_investigations");

  await beginStage(results, "removing_specialist_telemetry");
  for (const name of TELEMETRY_COLLECTIONS) {
    const count = await deleteCollection(projectBase.collection(name));
    addDeletedDocs(results, "removing_specialist_telemetry", count);
    await reportProgress(results, { detail: `${name}: ${count} document(s) removed` });
  }
  await completeStage(results, "removing_specialist_telemetry");

  await beginStage(results, "removing_chronos_summaries");
  for (const name of CHRONOS_COLLECTIONS) {
    const count = await deleteCollection(projectBase.collection(name));
    addDeletedDocs(results, "removing_chronos_summaries", count);
    await reportProgress(results, { detail: `${name}: ${count} document(s) removed` });
  }
  await completeStage(results, "removing_chronos_summaries");

  await beginStage(results, "resetting_mission_control");
  for (const name of MISSION_CONTROL_COLLECTIONS) {
    const count = await deleteCollection(projectBase.collection(name));
    addDeletedDocs(results, "resetting_mission_control", count);
    await reportProgress(results, { detail: `${name}: ${count} document(s) removed` });
  }
  const caseRef = db().collection("users").doc(uid).collection("cases").doc(caseId);
  const [caseSnap, projectSnap] = await Promise.all([caseRef.get(), projectBase.get()]);
  if (caseSnap.exists) {
    await caseRef.delete();
    addDeletedDocs(results, "resetting_mission_control", 1);
  }
  if (containerCollection !== "cases" && projectSnap.exists) {
    await projectBase.delete();
    addDeletedDocs(results, "resetting_mission_control", 1);
  }
  await completeStage(results, "resetting_mission_control");

  logger.info("delete_all_data_complete", {
    uid,
    containerCollection,
    containerId,
    deletedDocs: results.deletedDocs,
    deletedStorageFiles: results.deletedStorageFiles
  });
}

module.exports = {
  deleteUserData,
  deleteCollection,
  deleteDocumentTree,
  PROJECT_RESET_COLLECTIONS,
  RESET_STAGES,
  RESET_TOTAL_STAGES,
  DELETE_CONCURRENCY,
  validateResetScope
};
