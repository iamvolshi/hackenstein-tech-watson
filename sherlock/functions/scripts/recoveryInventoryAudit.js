#!/usr/bin/env node

const admin = require("firebase-admin");
const { resolveTextPayload } = require("../ingestion/artifactPayload");
const {
  extractRecoverableItems,
  groupRecoveryItems,
  summarizeRecoveryItems
} = require("../ingestion/recoveryModel");

function argument(name, fallback = null) {
  const prefix = `--${name}=`;
  const value = process.argv.find((item) => item.startsWith(prefix));
  return value ? value.slice(prefix.length) : fallback;
}

async function main() {
  const projectId = argument("firebase-project", process.env.GCLOUD_PROJECT || "sherlock-xprize");
  const email = argument("email", "archepersona@gmail.com");
  const selectedProject = argument("project");
  const limit = Math.min(Math.max(Number(argument("limit", "500")) || 500, 1), 5000);
  admin.initializeApp({
    projectId,
    storageBucket: process.env.FIREBASE_STORAGE_BUCKET || `${projectId}.firebasestorage.app`
  });
  const user = await admin.auth().getUserByEmail(email);
  const db = admin.firestore();
  const bucket = admin.storage().bucket();
  const projects = await db.collection("users").doc(user.uid).collection("projects").get();
  const report = [];

  for (const projectDoc of projects.docs) {
    if (selectedProject && projectDoc.id !== selectedProject) continue;
    const snapshot = await projectDoc.ref.collection("artifacts").limit(limit).get();
    const items = [];
    for (const document of snapshot.docs) {
      const artifact = { id: document.id, ...document.data() };
      const hasExtracted = typeof artifact.extractedContent === "string" ||
        artifact.payloads?.extractedContent ||
        artifact.contentLocation?.fieldName === "extractedContent";
      const content = await resolveTextPayload(artifact, {
        fieldName: hasExtracted ? "extractedContent" : "searchableContent",
        bucket
      });
      items.push(...extractRecoverableItems(artifact, content));
    }
    report.push({
      projectId: projectDoc.id,
      artifactsInspected: snapshot.size,
      ...summarizeRecoveryItems(groupRecoveryItems(items))
    });
  }

  console.log(JSON.stringify({
    mode: "read_only",
    ownerUid: user.uid,
    projects: report
  }, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
