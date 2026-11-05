const { FieldValue } = require("firebase-admin/firestore");
const { resolveTextPayload } = require("./artifactPayload");
const {
  MAX_RECOVERY_ITEMS_PER_SOURCE,
  extractRecoverableItems,
  groupRecoveryItems,
  summarizeRecoveryItems
} = require("./recoveryModel");

const WRITE_BATCH_SIZE = 400;
const MAX_PROJECT_RECOVERY_ITEMS = 10000;

async function deleteSourceRecoveryRecords(collection, sourceId) {
  const snapshot = await collection.where("sourceId", "==", sourceId).get();
  for (let index = 0; index < snapshot.docs.length; index += WRITE_BATCH_SIZE) {
    const batch = collection.firestore.batch();
    snapshot.docs.slice(index, index + WRITE_BATCH_SIZE).forEach((document) => batch.delete(document.ref));
    await batch.commit();
  }
}

async function refreshRecoverySummary({ db, uid, projectId }) {
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const snapshot = await project.collection("recoveryArtifacts").limit(MAX_PROJECT_RECOVERY_ITEMS).get();
  const summary = summarizeRecoveryItems(snapshot.docs.map((document) => ({
    recoveryId: document.id,
    ...document.data()
  })));
  summary.truncated = snapshot.size >= MAX_PROJECT_RECOVERY_ITEMS;
  await project.collection("state").doc("artifactRecoveryInventory").set({
    ...summary,
    status: "complete",
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });
  return summary;
}

async function replaceRecoveryItemsForArtifact({ db, uid, projectId, artifact, content }) {
  const collection = db.collection("users").doc(uid).collection("projects").doc(projectId).collection("recoveryArtifacts");
  const existing = await collection.where("sourceArtifactId", "==", artifact.id).get();
  const items = extractRecoverableItems(artifact, content);
  const operations = [
    ...existing.docs.map((document) => ({ type: "delete", ref: document.ref })),
    ...items.map((item) => ({ type: "set", ref: collection.doc(item.recoveryId), item }))
  ];
  for (let index = 0; index < operations.length; index += WRITE_BATCH_SIZE) {
    const batch = db.batch();
    operations.slice(index, index + WRITE_BATCH_SIZE).forEach((operation) => {
      if (operation.type === "delete") batch.delete(operation.ref);
      else batch.set(operation.ref, {
        ...operation.item,
        uid,
        projectId,
        createdAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      });
    });
    await batch.commit();
  }
  return items;
}

async function refreshProjectRecoveryGroups({ db, uid, projectId, publishSummary = true }) {
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const collection = project.collection("recoveryArtifacts");
  const snapshot = await collection.limit(MAX_PROJECT_RECOVERY_ITEMS).get();
  const items = groupRecoveryItems(snapshot.docs.map((document) => ({ recoveryId: document.id, ...document.data() })));
  for (let index = 0; index < items.length; index += WRITE_BATCH_SIZE) {
    const batch = db.batch();
    items.slice(index, index + WRITE_BATCH_SIZE).forEach((item) => batch.update(collection.doc(item.recoveryId), {
      exactDuplicateOf: item.exactDuplicateOf,
      duplicateGroupId: item.duplicateGroupId,
      revisionGroupId: item.revisionGroupId,
      revisionIndex: item.revisionIndex,
      updatedAt: FieldValue.serverTimestamp()
    }));
    await batch.commit();
  }
  const summary = summarizeRecoveryItems(items);
  summary.truncated = snapshot.size >= MAX_PROJECT_RECOVERY_ITEMS;
  if (publishSummary) {
    await project.collection("state").doc("artifactRecoveryInventory").set({
      ...summary,
      status: "complete",
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  }
  return summary;
}

async function rebuildRecoveryInventory({ db, bucket, uid, projectId, sourceId }) {
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const artifactsSnapshot = await project.collection("artifacts").where("sourceId", "==", sourceId).get();
  const items = [];
  for (const document of artifactsSnapshot.docs) {
    if (items.length >= MAX_RECOVERY_ITEMS_PER_SOURCE) break;
    const artifact = { id: document.id, ...document.data() };
    const hasExtracted = typeof artifact.extractedContent === "string" ||
      artifact.payloads?.extractedContent ||
      artifact.contentLocation?.fieldName === "extractedContent";
    const content = await resolveTextPayload(artifact, {
      fieldName: hasExtracted ? "extractedContent" : "searchableContent",
      bucket
    });
    items.push(...extractRecoverableItems(artifact, content).slice(0, MAX_RECOVERY_ITEMS_PER_SOURCE - items.length));
  }

  const recoveryCollection = project.collection("recoveryArtifacts");
  await deleteSourceRecoveryRecords(recoveryCollection, sourceId);
  const grouped = groupRecoveryItems(items);
  for (let index = 0; index < grouped.length; index += WRITE_BATCH_SIZE) {
    const batch = db.batch();
    grouped.slice(index, index + WRITE_BATCH_SIZE).forEach((item) => {
      batch.set(recoveryCollection.doc(item.recoveryId), {
        ...item,
        uid,
        projectId,
        createdAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      });
    });
    await batch.commit();
  }

  const summary = await refreshProjectRecoveryGroups({ db, uid, projectId });
  return { items: grouped, summary };
}

module.exports = {
  rebuildRecoveryInventory,
  refreshRecoverySummary,
  replaceRecoveryItemsForArtifact,
  refreshProjectRecoveryGroups,
  deleteSourceRecoveryRecords,
  WRITE_BATCH_SIZE,
  MAX_PROJECT_RECOVERY_ITEMS
};
