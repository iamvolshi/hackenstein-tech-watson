const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { createHash } = require("crypto");

const RELATIONSHIP_SCHEMA_VERSION = 2;
const LEGACY_RELATIONSHIP_SCHEMA_VERSION = 1;
const LEGACY_PROJECT_ID = "project_sherlock_live";

function relationshipError(code, message) {
  const error = new Error(message);
  error.code = code;
  return error;
}

function sourceInvestigationId({ uid, caseId, sourceId }) {
  if (!uid || !caseId) return `inv_${sourceId}`;
  const digest = createHash("sha256")
    .update(`${uid}\n${caseId}\n${sourceId}`)
    .digest("hex")
    .slice(0, 32);
  return `inv_v1_${digest}`;
}

async function resolveCaseProjectRelationship({
  uid,
  caseId,
  projectId,
  allowLegacy = true,
  firestore = getFirestore()
}) {
  if (!uid || !caseId) {
    throw relationshipError(
      "RELATIONSHIP_IDENTIFIERS_REQUIRED",
      "uid and caseId are required."
    );
  }

  const caseRef = firestore.collection("users").doc(uid).collection("cases").doc(caseId);
  const caseSnap = await caseRef.get();

  if (!caseSnap.exists) {
    throw relationshipError("CASE_NOT_FOUND", "The case does not exist for this user.");
  }

  const caseData = caseSnap.data();
  if (caseData.owner !== uid) {
    throw relationshipError("CASE_OWNERSHIP_MISMATCH", "The case owner does not match.");
  }

  const isCanonicalV2 = caseData.schemaVersion === RELATIONSHIP_SCHEMA_VERSION &&
    caseData.caseId === caseId &&
    !("projectId" in caseData);
  if (isCanonicalV2) {
    return {
      uid,
      caseId,
      projectId: null,
      legacy: false,
      schemaVersion: RELATIONSHIP_SCHEMA_VERSION,
      relationshipMode: "case-v2",
      containerCollection: "cases",
      containerId: caseId
    };
  }

  const isCanonicalV1 = caseData.schemaVersion === LEGACY_RELATIONSHIP_SCHEMA_VERSION &&
    typeof caseData.projectId === "string";
  const isExplicitHistorical = allowLegacy &&
    !("projectId" in caseData) &&
    !("schemaVersion" in caseData);

  if (isExplicitHistorical) {
    if (projectId !== LEGACY_PROJECT_ID) {
      throw relationshipError(
        "HISTORICAL_PROJECT_MISMATCH",
        "The historical case does not use the documented legacy project."
      );
    }
    return {
      uid,
      caseId,
      projectId: LEGACY_PROJECT_ID,
      legacy: true,
      schemaVersion: 0,
      relationshipMode: "historical-explicit-fallback",
      containerCollection: "projects",
      containerId: LEGACY_PROJECT_ID
    };
  }

  if (
    !isCanonicalV1 ||
    caseData.schemaVersion !== LEGACY_RELATIONSHIP_SCHEMA_VERSION ||
    caseData.projectId !== caseId
  ) {
    throw relationshipError(
      "CASE_RELATIONSHIP_MALFORMED",
      "The case relationship metadata is incomplete or malformed."
    );
  }
  if (projectId !== caseData.projectId) {
    throw relationshipError(
      "CASE_PROJECT_MISMATCH",
      "The requested project does not match the case relationship."
    );
  }

  const projectRef = firestore.collection("users").doc(uid).collection("projects").doc(projectId);
  const projectSnap = await projectRef.get();
  if (projectSnap.exists) {
    const projectData = projectSnap.data();
    if (
      projectData.ownerId !== uid ||
      projectData.caseId !== caseId ||
      projectData.projectId !== projectId ||
      projectData.schemaVersion !== LEGACY_RELATIONSHIP_SCHEMA_VERSION
    ) {
      throw relationshipError(
        "CASE_PROJECT_MISMATCH",
        "The project is not immutably bound to this case and owner."
      );
    }
    if (caseData.projectId !== projectId) {
      throw relationshipError(
        "CASE_PROJECT_MISMATCH",
        "The case does not reference the supplied project."
      );
    }
    return {
      uid,
      caseId,
      projectId,
      legacy: false,
      schemaVersion: projectData.schemaVersion,
      relationshipMode: "canonical-v1",
      containerCollection: "projects",
      containerId: projectId
    };
  }

  throw relationshipError("PROJECT_NOT_FOUND", "The required project parent does not exist.");
}

async function resolveWorkspaceResetRelationship({
  uid,
  caseId,
  requestedProjectId,
  firestore = getFirestore()
}) {
  const relationship = await resolveCaseProjectRelationship({
    uid,
    caseId,
    projectId: requestedProjectId,
    allowLegacy: true,
    firestore
  });

  if (relationship.legacy) {
    const casesSnap = await firestore.collection("users").doc(uid).collection("cases").get();
    const historicalCaseIds = casesSnap.docs
      .filter((doc) => {
        const data = doc.data();
        return data.owner === uid && !("projectId" in data) && !("schemaVersion" in data);
      })
      .map((doc) => doc.id);
    if (!historicalCaseIds.includes(caseId)) {
      throw relationshipError(
        "HISTORICAL_CASE_AMBIGUOUS",
        "The requested case is not a recognized historical case."
      );
    }
  }

  return relationship;
}

async function assertSourceRelationship({
  uid,
  caseId,
  projectId,
  sourceId,
  allowLegacy = true,
  firestore = getFirestore()
}) {
  const relationship = await resolveCaseProjectRelationship({
    uid,
    caseId,
    projectId,
    allowLegacy,
    firestore
  });
  const sourceSnap = await firestore
    .collection("users").doc(uid)
    .collection(relationship.containerCollection).doc(relationship.containerId)
    .collection("sources").doc(sourceId)
    .get();
  if (!sourceSnap.exists || (sourceSnap.data().caseId && sourceSnap.data().caseId !== caseId)) {
    throw relationshipError(
      "SOURCE_RELATIONSHIP_MISMATCH",
      "The source is not bound to the supplied case and project."
    );
  }
  return { ...relationship, sourceId };
}

function investigationRelationshipFields({ uid, caseId, projectId = null, sourceIds = [], artifactIds = [] }) {
  const fields = {
    userId: uid,
    ownerId: uid,
    caseId,
    sourceIds: [...new Set(sourceIds.filter(Boolean))],
    artifactIds: [...new Set(artifactIds.filter(Boolean))],
    schemaVersion: projectId ? LEGACY_RELATIONSHIP_SCHEMA_VERSION : RELATIONSHIP_SCHEMA_VERSION,
    updatedAt: FieldValue.serverTimestamp()
  };
  if (projectId) {
    fields.projectId = projectId;
    fields.legacyProjectId = projectId;
  }
  return fields;
}

module.exports = {
  LEGACY_PROJECT_ID,
  LEGACY_RELATIONSHIP_SCHEMA_VERSION,
  RELATIONSHIP_SCHEMA_VERSION,
  resolveCaseProjectRelationship,
  resolveWorkspaceResetRelationship,
  assertSourceRelationship,
  investigationRelationshipFields,
  sourceInvestigationId
};
