#!/usr/bin/env node

import { createHash } from "node:crypto";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const admin = require("firebase-admin");
const {
  classifyHistoricalSource,
  buildCompatibilitySummary,
  evaluateRetirementGates
} = require("../compatibilityObservatory");

const PROJECT_ID = process.env.GCLOUD_PROJECT || process.env.GOOGLE_CLOUD_PROJECT || "sherlock-xprize";
const LEGACY_PROJECT_ID = "project_sherlock_live";
const INITIALIZE_OBSERVATION = process.argv.includes("--initialize");

function timestampMillis(value) {
  if (!value) return null;
  if (typeof value.toMillis === "function") return value.toMillis();
  const millis = Date.parse(value);
  return Number.isFinite(millis) ? millis : null;
}

function scopeHash(uid, projectId, sourceId) {
  return createHash("sha256")
    .update(`${uid}\n${projectId}\n${sourceId}`)
    .digest("hex")
    .slice(0, 16);
}

function hasRecoverablePayload(data = {}) {
  return typeof data.extractedContent === "string"
    || typeof data.contentPreview === "string"
    || Boolean(data.contentLocation?.storagePath)
    || Boolean(data.payloads?.extractedContent?.storagePath);
}

async function buildReport() {
  if (!admin.apps.length) admin.initializeApp({ projectId: PROJECT_ID });
  const db = admin.firestore();
  const userRefs = await db.collection("users").listDocuments();
  const metricDocuments = [];
  const subsystemTotals = {};
  const sourceInventory = [];
  let artifactRecords = 0;
  let scanResultRecords = 0;

  for (const userRef of userRefs) {
    const caseSnap = await userRef.collection("cases").get();
    const projectRefs = await userRef.collection("projects").listDocuments();

    for (const projectRef of projectRefs) {
      const relationshipMode = projectRef.id === LEGACY_PROJECT_ID
        ? "historical-explicit-fallback"
        : "canonical-v1";
      const [scanSnap, artifactSnap, initialMetricSnap] = await Promise.all([
        projectRef.collection("scanResults").get(),
        projectRef.collection("artifacts").get(),
        projectRef.collection("state").doc("scanResultsCompatibility").get()
      ]);
      const metricRef = projectRef.collection("state").doc("scanResultsCompatibility");
      let metricSnap = initialMetricSnap;
      if (INITIALIZE_OBSERVATION && scanSnap.size > 0 && !metricSnap.exists) {
        await metricRef.set({
          totalReads: 0,
          artifactReads: 0,
          artifactMisses: 0,
          successfulFallbacks: 0,
          failedFallbacks: 0,
          historicalHits: 0,
          version1Hits: 0,
          totalHits: 0,
          observationStartedAt: admin.firestore.FieldValue.serverTimestamp(),
          initializedAt: admin.firestore.FieldValue.serverTimestamp()
        }, { merge: true });
        metricSnap = await metricRef.get();
      }

      artifactRecords += artifactSnap.size;
      scanResultRecords += scanSnap.size;
      const artifactsBySource = new Map();
      for (const artifact of artifactSnap.docs) {
        const sourceId = artifact.data().sourceId;
        if (sourceId) artifactsBySource.set(sourceId, (artifactsBySource.get(sourceId) || 0) + 1);
      }

      if (metricSnap.exists) {
        metricDocuments.push(metricSnap.data());
        const subsystemSnap = await metricSnap.ref.collection("subsystems").get();
        for (const subsystem of subsystemSnap.docs) {
          const data = subsystem.data();
          const current = subsystemTotals[subsystem.id] || {
            totalReads: 0,
            artifactReads: 0,
            artifactMisses: 0,
            successfulFallbacks: 0,
            failedFallbacks: 0,
            historicalHits: 0,
            version1Hits: 0
          };
          for (const field of Object.keys(current)) {
            current[field] += Number(data[field] || 0);
          }
          subsystemTotals[subsystem.id] = current;
        }
      }

      for (const scanDoc of scanSnap.docs) {
        const data = scanDoc.data();
        const sourceId = data.sourceId || scanDoc.id;
        const artifactCount = artifactsBySource.get(sourceId) || 0;
        const matchingCases = caseSnap.docs.filter((caseDoc) => {
          const caseData = caseDoc.data();
          if (relationshipMode === "canonical-v1") {
            return caseData.projectId === projectRef.id
              && caseData.schemaVersion === 1
              && caseDoc.id === projectRef.id;
          }
          return caseData.owner === userRef.id
            && !("projectId" in caseData)
            && !("schemaVersion" in caseData);
        }).length;
        const corrupted = !hasRecoverablePayload(data) && artifactCount === 0;
        const classification = classifyHistoricalSource({
          relationshipMode,
          artifactCount,
          hasRecoverablePayload: hasRecoverablePayload(data),
          caseMatchCount: matchingCases,
          corrupted
        });
        sourceInventory.push({
          scopeHash: scopeHash(userRef.id, projectRef.id, sourceId),
          relationshipMode,
          classification,
          artifactCount,
          recoverablePayload: hasRecoverablePayload(data),
          caseMapping: matchingCases === 1 ? "deterministic" : "ambiguous"
        });
      }
    }
  }

  const summary = buildCompatibilitySummary(metricDocuments, sourceInventory);
  const startTimes = metricDocuments
    .map((metric) => timestampMillis(metric.observationStartedAt))
    .filter((value) => value !== null);
  const observationWindowDays = startTimes.length
    ? Math.floor((Date.now() - Math.min(...startTimes)) / 86_400_000)
    : 0;
  const activeFallbackSubsystems = Object.entries(subsystemTotals)
    .filter(([, data]) => data.successfulFallbacks > 0)
    .map(([subsystem]) => subsystem)
    .sort();
  const retirement = evaluateRetirementGates({
    summary,
    sourceInventory,
    observationWindowDays,
    activeFallbackSubsystems,
    recoveryToolingValidated: false,
    administratorApproved: false
  });

  return {
    generatedAt: new Date().toISOString(),
    projectId: PROJECT_ID,
    privacy: {
      containsEvidenceContent: false,
      containsFileNames: false,
      containsRawUserIds: false,
      sourceIdentifiers: "sha256-prefix"
    },
    observationInitialized: INITIALIZE_OBSERVATION,
    inventory: {
      usersInspected: userRefs.length,
      artifactRecords,
      scanResultRecords,
      sources: sourceInventory
    },
    telemetry: {
      ...summary,
      observationWindowDays,
      subsystems: subsystemTotals
    },
    retirement
  };
}

buildReport()
  .then((report) => {
    process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
  })
  .catch((error) => {
    console.error(`Compatibility report failed: ${error.message}`);
    process.exitCode = 1;
  });
