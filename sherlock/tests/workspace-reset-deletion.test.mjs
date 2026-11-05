import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const read = (...parts) => fs.readFileSync(path.join(root, ...parts), "utf8");

test("resolveActiveResetIdentity supports schema v2 cases with independent caseId", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /schemaVersion === 2 && data\.caseId === caseId && !\("projectId" in data\)/);
  assert.match(source, /relationshipMode = "case-v2"/);
  assert.match(source, /projectId = null/);
  assert.match(source, /schemaVersion = 2/);
});

test("resolveActiveResetIdentity still supports schema v1 canonical cases", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /data\.schemaVersion === 1 && data\.projectId === caseId/);
  assert.match(source, /relationshipMode = "canonical-v1"/);
});

test("resolveActiveResetIdentity still supports historical fallback cases", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /!\("schemaVersion" in data\) && !\("projectId" in data\)/);
  assert.match(source, /relationshipMode = "historical-explicit-fallback"/);
});

test("resolveActiveResetIdentity rejects malformed cases", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /throw new Error\("The selected case has malformed relationship metadata\."\)/);
});

test("onWorkspaceResetRequested allows v2 cases with projectId=null and caseId set", () => {
  const source = read("functions", "index.js");
  assert.match(source, /if \(!reset\.projectId && !reset\.caseId\)/);
  assert.doesNotMatch(source, /if \(!reset \|\| reset\.status !== "requested" \|\| !reset\.operationId \|\| !reset\.projectId\)/);
});

test("identityRelationships handles canonical v2 cases", () => {
  const source = read("functions", "identityRelationships.js");
  assert.match(source, /isCanonicalV2 = caseData\.schemaVersion === RELATIONSHIP_SCHEMA_VERSION/);
  assert.match(source, /relationshipMode: "case-v2"/);
  assert.match(source, /containerCollection: "cases"/);
  assert.match(source, /containerId: caseId/);
});

test("userDataManager uses containerCollection and containerId from relationship", () => {
  const source = read("functions", "userDataManager.js");
  assert.match(source, /const containerCollection = relationship\?\.containerCollection \|\| "projects"/);
  assert.match(source, /const containerId = relationship\?\.containerId \|\| projectId/);
  assert.match(source, /\.collection\(containerCollection\)\.doc\(containerId\)/);
});

test("deleteAllUserData uses containerCollection/containerId for storage prefix", () => {
  const source = read("functions", "userDataManager.js");
  assert.match(source, /const storagePrefix = `users\/\$\{uid\}\/\$\{containerCollection\}\/\$\{containerId\}`/);
});

test("deleteSingleSource uses containerCollection/containerId for storage prefix", () => {
  const source = read("functions", "userDataManager.js");
  assert.match(source, /const storagePrefix = `users\/\$\{uid\}\/\$\{containerCollection\}\/\$\{containerId\}\/sources\/\$\{sourceId\}`/);
  assert.match(source, /const exportPrefix = `users\/\$\{uid\}\/\$\{containerCollection\}\/\$\{containerId\}\/exports\/artifactArchiveExport`/);
});

test("validateResetScope queries by caseId for v2 cases and projectId for v1 cases", () => {
  const source = read("functions", "userDataManager.js");
  assert.match(source, /if \(containerCollection === "cases"\)/);
  assert.match(source, /\.where\("caseId", "==", caseId\)/);
});

test("deleteAllUserData skips project deletion for v2 cases", () => {
  const source = read("functions", "userDataManager.js");
  assert.match(source, /if \(containerCollection !== "cases" && projectSnap\.exists\)/);
});

test("verifyWorkspaceCollectionsEmpty handles v2 cases with cases collection", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /relationshipMode === "case-v2" \? "cases" : "projects"/);
  assert.match(source, /relationshipMode === "case-v2" \? caseId : projectId/);
  assert.match(source, /containerCollection, containerId, name/);
});

test("executeDataDeletion passes relationship identity to monitor", () => {
  const source = read("src", "dashboardSync.js");
  assert.match(source, /await monitorWorkspaceReset\(data\.operationId, operationOverlay, identity\)/);
});

test("backend deleteUserData passes relationship to onWorkspaceResetRequested", () => {
  const source = read("functions", "index.js");
  assert.match(source, /relationship = await resolveWorkspaceResetRelationship/);
  assert.match(source, /resolveWorkspaceResetRelationship\(\{/);
});
