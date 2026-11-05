const fs = require("fs");
const path = require("path");
const {
  initializeTestEnvironment,
  assertFails,
  assertSucceeds
} = require("@firebase/rules-unit-testing");
const {
  collection,
  doc,
  getDoc,
  getDocs,
  query,
  setDoc,
  updateDoc,
  where,
  Timestamp,
  writeBatch
} = require("firebase/firestore");

const PROJECT_ID = "sherlock-rules-test";
const OWNER = "owner-user";
const OTHER = "other-user";
const PROJECT = "case-1";
const NOW = Timestamp.fromDate(new Date("2026-07-17T12:00:00Z"));

let env;

function authed(uid, token = {}) {
  return env.authenticatedContext(uid, token).firestore();
}

function userPath(uid) {
  return `users/${uid}`;
}

function projectPath(uid, name, id = "record-1") {
  return `users/${uid}/projects/${PROJECT}/${name}/${id}`;
}

function validProfile(uid) {
  return {
    uid,
    displayName: "Ordinary User",
    email: "ordinary@example.com",
    lastSeenAt: NOW
  };
}

function validCase(uid, caseId = "case-1") {
  return {
    name: "Security Validation",
    createdAt: NOW,
    updatedAt: NOW,
    owner: uid,
    status: "active",
    projectId: caseId,
    schemaVersion: 1
  };
}

function validProject(uid = OWNER, caseId = "case-1") {
  return {
    ownerId: uid,
    caseId,
    projectId: caseId,
    createdAt: NOW,
    updatedAt: NOW,
    status: "active",
    schemaVersion: 1
  };
}

async function createRelationship(db, uid = OWNER, caseId = "case-1") {
  const batch = writeBatch(db);
  batch.set(doc(db, `${userPath(uid)}/cases/${caseId}`), validCase(uid, caseId));
  batch.set(doc(db, `${userPath(uid)}/projects/${caseId}`), validProject(uid, caseId));
  await batch.commit();
}

function validSource(uid = OWNER, projectId = PROJECT, sourceId = "source-1") {
  return {
    fileName: "evidence.zip",
    storagePath: `users/${uid}/projects/${projectId}/sources/${sourceId}/evidence.zip`,
    mimeType: "application/zip",
    uploadedAt: NOW,
    fileLastModified: 1784289600000,
    caseId: "case-1"
  };
}

function validJob(uid = OWNER, projectId = PROJECT, sourceId = "source-1") {
  return {
    uid,
    projectId,
    sourceId,
    status: "queued",
    progressPercentage: 0,
    error: { message: null, code: null },
    fileInfo: {
      name: "evidence.zip",
      size: 1024,
      mimeType: "application/zip"
    },
    createdAt: NOW,
    startedAt: null,
    updatedAt: NOW,
    completedAt: null
  };
}

async function seed(pathName, data) {
  await env.withSecurityRulesDisabled(async (context) => {
    await setDoc(doc(context.firestore(), pathName), data);
  });
}

beforeAll(async () => {
  env = await initializeTestEnvironment({
    projectId: PROJECT_ID,
    firestore: {
      rules: fs.readFileSync(path.resolve(__dirname, "../../firestore.rules"), "utf8")
    }
  });
});

beforeEach(async () => {
  await env.clearFirestore();
});

afterAll(async () => {
  await env.cleanup();
});

describe("authentication and administrator authority", () => {
  test("unauthenticated access is denied", async () => {
    await seed(userPath(OWNER), validProfile(OWNER));
    const db = env.unauthenticatedContext().firestore();
    await assertFails(getDoc(doc(db, userPath(OWNER))));
  });

  test("owner is allowed and cross-user access is denied", async () => {
    await seed(userPath(OWNER), validProfile(OWNER));
    await assertSucceeds(getDoc(doc(authed(OWNER), userPath(OWNER))));
    await assertFails(getDoc(doc(authed(OTHER), userPath(OWNER))));
  });

  test("admin claim allows access", async () => {
    await seed(userPath(OWNER), validProfile(OWNER));
    await assertSucceeds(getDoc(doc(authed("admin", { admin: true }), userPath(OWNER))));
  });

  test("verified admin email fallback works and unverified email is denied", async () => {
    await seed(userPath(OWNER), validProfile(OWNER));
    await assertSucceeds(getDoc(doc(authed("admin", {
      email: "archepersona@gmail.com",
      email_verified: true
    }), userPath(OWNER))));
    await assertFails(getDoc(doc(authed("fake-admin", {
      email: "archepersona@gmail.com",
      email_verified: false
    }), userPath(OWNER))));
  });
});

describe("user profile and case schemas", () => {
  test("valid profile create and heartbeat update succeed", async () => {
    const db = authed(OWNER);
    await assertSucceeds(setDoc(doc(db, userPath(OWNER)), validProfile(OWNER)));
    await assertSucceeds(updateDoc(doc(db, userPath(OWNER)), {
      displayName: "Updated User",
      lastSeenAt: NOW
    }));
  });

  test("profile privilege escalation, unknown fields, ownership changes, and oversize fail", async () => {
    const db = authed(OWNER);
    await assertFails(setDoc(doc(db, userPath(OWNER)), {
      ...validProfile(OWNER),
      tier: "admin"
    }));
    await assertFails(setDoc(doc(db, userPath(OWNER)), {
      ...validProfile(OWNER),
      extraData: "pollution"
    }));
    await assertFails(setDoc(doc(db, userPath(OTHER)), validProfile(OTHER)));
    await assertFails(setDoc(doc(db, userPath(OWNER)), {
      ...validProfile(OWNER),
      displayName: "x".repeat(201)
    }));
  });

  test("valid case succeeds; malformed and ownership-changing cases fail", async () => {
    const db = authed(OWNER);
    const ref = doc(db, `${userPath(OWNER)}/cases/case-1`);
    await assertSucceeds(createRelationship(db));
    await assertSucceeds(updateDoc(ref, { status: "archived", updatedAt: NOW }));
    await assertFails(updateDoc(ref, { owner: OTHER }));
    await assertFails(updateDoc(ref, { projectId: "case-2" }));
    await assertFails(updateDoc(ref, { createdAt: Timestamp.now() }));
    await assertFails(setDoc(doc(db, `${userPath(OWNER)}/cases/bad`), {
      ...validCase(OWNER),
      status: "complete"
    }));
  });

  test("case/project relationship must be atomic, one-to-one, and owner-scoped", async () => {
    const db = authed(OWNER);
    await assertFails(setDoc(
      doc(db, `${userPath(OWNER)}/cases/orphan`),
      validCase(OWNER, "orphan")
    ));
    await assertFails(setDoc(
      doc(db, `${userPath(OWNER)}/projects/orphan`),
      validProject(OWNER, "orphan")
    ));

    const mismatched = writeBatch(db);
    mismatched.set(
      doc(db, `${userPath(OWNER)}/cases/case-a`),
      { ...validCase(OWNER, "case-a"), projectId: "case-b" }
    );
    mismatched.set(
      doc(db, `${userPath(OWNER)}/projects/case-b`),
      validProject(OWNER, "case-b")
    );
    await assertFails(mismatched.commit());

    const crossUser = writeBatch(db);
    crossUser.set(
      doc(db, `${userPath(OTHER)}/cases/case-x`),
      validCase(OTHER, "case-x")
    );
    crossUser.set(
      doc(db, `${userPath(OTHER)}/projects/case-x`),
      validProject(OTHER, "case-x")
    );
    await assertFails(crossUser.commit());
  });

  test("legacy case shape remains readable and updateable without guessing a project", async () => {
    const legacy = {
      name: "Historical Case",
      createdAt: NOW,
      updatedAt: NOW,
      owner: OWNER,
      status: "active"
    };
    await seed(`${userPath(OWNER)}/cases/legacy-case`, legacy);
    const ref = doc(authed(OWNER), `${userPath(OWNER)}/cases/legacy-case`);
    await assertSucceeds(getDoc(ref));
    await assertSucceeds(updateDoc(ref, { status: "archived", updatedAt: NOW }));
    await assertFails(updateDoc(ref, {
      projectId: "guessed-project",
      schemaVersion: 1
    }));
  });
});

describe("source intake and queued jobs", () => {
  test("owner can create a scoped source and cannot mutate backend fields", async () => {
    const db = authed(OWNER);
    await createRelationship(db);
    const ref = doc(db, projectPath(OWNER, "sources", "source-1"));
    await assertSucceeds(setDoc(ref, validSource()));
    await assertFails(updateDoc(ref, { status: "completed" }));
  });

  test("source path traversal, missing fields, wrong types, and unknown fields fail", async () => {
    const db = authed(OWNER);
    await createRelationship(db);
    const base = projectPath(OWNER, "sources", "source-1");
    await assertFails(setDoc(doc(db, base), {
      ...validSource(),
      storagePath: `users/${OTHER}/projects/${PROJECT}/sources/source-1/evidence.zip`
    }));
    const missing = validSource();
    delete missing.mimeType;
    await assertFails(setDoc(doc(db, base), missing));
    await assertFails(setDoc(doc(db, base), { ...validSource(), fileLastModified: "yesterday" }));
    await assertFails(setDoc(doc(db, base), { ...validSource(), forged: true }));
    await assertFails(setDoc(doc(db, base), { ...validSource(), caseId: "case-2" }));
  });

  test("owner can queue only their own immutable valid job", async () => {
    const db = authed(OWNER);
    await createRelationship(db);
    await setDoc(doc(db, projectPath(OWNER, "sources", "source-1")), validSource());
    await assertSucceeds(setDoc(doc(db, "jobs/job-1"), validJob()));
    await assertFails(updateDoc(doc(db, "jobs/job-1"), { status: "complete" }));
    await assertFails(setDoc(doc(db, "jobs/job-2"), validJob(OTHER)));
    await assertFails(setDoc(doc(db, "jobs/job-3"), { ...validJob(), status: "complete" }));
    await assertFails(setDoc(doc(db, "jobs/job-4"), {
      ...validJob(),
      completedAt: NOW
    }));
    await assertFails(setDoc(doc(db, "jobs/job-orphan"), {
      ...validJob(),
      sourceId: "missing-source"
    }));
  });

  test("owner jobs query succeeds without exposing another owner", async () => {
    await seed("jobs/owner-job", validJob(OWNER));
    await seed("jobs/other-job", validJob(OTHER));
    const q = query(collection(authed(OWNER), "jobs"), where("uid", "==", OWNER));
    await assertSucceeds(getDocs(q));
    await assertFails(getDocs(collection(authed(OWNER), "jobs")));
  });
});

describe("backend-derived project collection coverage", () => {
  const readOnlyCollections = [
    "artifacts",
    "scanResults",
    "timelineEvents",
    "transcripts",
    "reconstructedProjects",
    "narrativeEvents",
    "projectArcs",
    "chronology_buckets",
    "candidateSessions",
    "state",
    "chronosJobs",
    "temporalSummaries",
    "sourceSignals",
    "agentTelemetry",
    "agentLogs",
    "decisions",
    "recoveryBrief"
  ];

  test.each(readOnlyCollections)("%s is owner-readable, cross-user denied, client-write denied", async (name) => {
    const pathName = projectPath(OWNER, name);
    await seed(pathName, { status: "complete", createdAt: NOW });
    await assertSucceeds(getDoc(doc(authed(OWNER), pathName)));
    await assertFails(getDoc(doc(authed(OTHER), pathName)));
    await assertFails(setDoc(doc(authed(OWNER), `${pathName}-forged`), {
      status: "complete",
      createdAt: NOW
    }));
  });
});

describe("Chronos lifecycle integrity", () => {
  test("owner can observe lifecycle but no client can forge terminal or retry state", async () => {
    const path = `users/${OWNER}/projects/project-owner/sourceSignals/source-chronos`;
    await seed(path, {
      userId: OWNER,
      caseId: "project-owner",
      projectId: "project-owner",
      sourceId: "source-chronos",
      chronosStatus: "failed",
      chronosAttempt: 1,
      chronosRetryable: true,
      chronosErrorCategory: "SUMMARY_WRITE_FAILED",
      schemaVersion: 1
    });
    await assertSucceeds(getDoc(doc(authed(OWNER), path)));
    await assertFails(getDoc(doc(authed(OTHER), path)));
    await assertFails(updateDoc(doc(authed(OWNER), path), {
      chronosStatus: "complete",
      chronosRetryable: false
    }));
    await assertFails(setDoc(doc(authed(OWNER), `users/${OWNER}/projects/project-owner/chronosJobs/forged-retry`), {
      jobType: "chronos_rebuild",
      sourceId: "source-chronos",
      attempt: 2,
      status: "queued"
    }));
  });
});

describe("artifact recovery inventory access", () => {
  beforeEach(async () => {
    await seed(projectPath(OWNER, "recoveryArtifacts", "recovery-1"), {
      sourceId: "source-1",
      sourceArtifactId: "artifact-1",
      artifactType: "handoff",
      title: "Recovered handoff",
      canonicalPath: "artifacts/artifact-1",
      schemaVersion: 1
    });
    await seed(projectPath(OWNER, "state", "artifactRecoveryInventory"), {
      status: "complete",
      total: 1,
      byType: { handoff: 1 },
      schemaVersion: 1
    });
    await seed(projectPath(OWNER, "recoveryJobs", "artifactRecoveryBackfill"), {
      userId: OWNER,
      caseId: PROJECT,
      projectId: PROJECT,
      status: "running",
      processedCount: 25,
      schemaVersion: 1
    });
    await seed(projectPath(OWNER, "recoveryJobs", "artifactArchiveExport"), {
      userId: OWNER,
      caseId: PROJECT,
      projectId: PROJECT,
      status: "running",
      processedCount: 1,
      schemaVersion: 1
    });
  });

  test("owner can read bounded recovery records and summary; another user cannot", async () => {
    await assertSucceeds(getDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryArtifacts", "recovery-1"))));
    await assertSucceeds(getDocs(collection(authed(OWNER), projectPath(OWNER, "recoveryArtifacts", "").replace(/\/$/, ""))));
    await assertSucceeds(getDoc(doc(authed(OWNER), projectPath(OWNER, "state", "artifactRecoveryInventory"))));
    await assertFails(getDoc(doc(authed(OTHER), projectPath(OWNER, "recoveryArtifacts", "recovery-1"))));
    await assertFails(getDocs(collection(authed(OTHER), projectPath(OWNER, "recoveryArtifacts", "").replace(/\/$/, ""))));
    await assertSucceeds(getDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryJobs", "artifactRecoveryBackfill"))));
    await assertFails(getDoc(doc(authed(OTHER), projectPath(OWNER, "recoveryJobs", "artifactRecoveryBackfill"))));
    await assertSucceeds(getDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryJobs", "artifactArchiveExport"))));
    await assertFails(getDoc(doc(authed(OTHER), projectPath(OWNER, "recoveryJobs", "artifactArchiveExport"))));
  });

  test("clients cannot forge recovery records, summaries, or edit overlays", async () => {
    await assertFails(setDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryArtifacts", "forged")), {
      sourceId: "source-1",
      artifactType: "application",
      title: "Forged"
    }));
    await assertFails(updateDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryArtifacts", "recovery-1")), {
      canonicalPath: "artifacts/other-user"
    }));
    await assertFails(setDoc(doc(authed(OWNER), projectPath(OWNER, "state", "artifactRecoveryInventory")), {
      status: "complete",
      total: 999999
    }));
    await assertFails(setDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryArtifactEdits", "recovery-1")), {
      title: "Not enabled yet"
    }));
    await assertFails(updateDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryJobs", "artifactRecoveryBackfill")), {
      status: "complete",
      recoveredCount: 999999
    }));
    await assertFails(updateDoc(doc(authed(OWNER), projectPath(OWNER, "recoveryJobs", "artifactArchiveExport")), {
      status: "complete",
      downloadPath: "users/other/projects/other/export.zip"
    }));
  });
});

describe("recovery export entitlement integrity", () => {
  beforeEach(async () => {
    await seed(`${userPath(OWNER)}/exportEntitlements/entitlement-1`, {
      type: "recovery_export",
      status: "available",
      userId: OWNER,
      caseId: PROJECT,
      projectId: PROJECT,
      stripeCheckoutSessionId: "cs_test_123",
      stripePaymentIntentId: "pi_123",
      stripeEventId: "evt_123",
      purchasedAt: NOW,
      reservedAt: null,
      consumedAt: null,
      exportJobId: null,
      schemaVersion: 1
    });
    await seed(`${userPath(OWNER)}/exportEntitlementCases/${PROJECT}`, {
      type: "recovery_export",
      status: "available",
      userId: OWNER,
      caseId: PROJECT,
      projectId: PROJECT,
      entitlementId: "entitlement-1",
      updatedAt: NOW,
      schemaVersion: 1
    });
  });

  test("owner can read entitlement status and another user cannot", async () => {
    await assertSucceeds(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportEntitlements/entitlement-1`)));
    await assertSucceeds(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportEntitlementCases/${PROJECT}`)));
    await seed(`${userPath(OWNER)}/exportTicketLedgers/${PROJECT}`, {
      userId: OWNER, caseId: PROJECT, projectId: PROJECT,
      purchasedTickets: 2, availableCapacity: 500
    });
    await seed(`${userPath(OWNER)}/exportTicketLedgers/${PROJECT}/artifactDeliveries/recovery_aaaaaaaaaaaaaaaaaaaaaaaa`, {
      userId: OWNER, caseId: PROJECT, projectId: PROJECT,
      artifactId: "recovery_aaaaaaaaaaaaaaaaaaaaaaaa", firstExportId: "export-1"
    });
    await assertSucceeds(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportTicketLedgers/${PROJECT}`)));
    await assertSucceeds(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportTicketLedgers/${PROJECT}/artifactDeliveries/recovery_aaaaaaaaaaaaaaaaaaaaaaaa`)));
    await assertFails(getDoc(doc(authed(OTHER), `${userPath(OWNER)}/exportTicketLedgers/${PROJECT}`)));
    await assertFails(setDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportTicketLedgers/${PROJECT}`), {
      availableCapacity: 999999
    }));
    await assertFails(getDoc(doc(authed(OTHER), `${userPath(OWNER)}/exportEntitlements/entitlement-1`)));
    await assertFails(getDocs(collection(authed(OTHER), `${userPath(OWNER)}/exportEntitlements`)));
  });

  test("client cannot forge or mutate any entitlement authority field", async () => {
    const entitlement = doc(authed(OWNER), `${userPath(OWNER)}/exportEntitlements/entitlement-1`);
    await assertFails(updateDoc(entitlement, { status: "consumed" }));
    await assertFails(updateDoc(entitlement, { caseId: "case-2" }));
    await assertFails(updateDoc(entitlement, { exportJobId: "artifactArchiveExport" }));
    await assertFails(setDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportEntitlements/forged`), {
      type: "recovery_export",
      status: "available",
      caseId: PROJECT,
      projectId: PROJECT
    }));
    await assertFails(updateDoc(
      doc(authed(OWNER), `${userPath(OWNER)}/exportEntitlementCases/${PROJECT}`),
      { status: "available", entitlementId: "forged" }
    ));
  });

  test("checkout internals and global webhook records stay hidden", async () => {
    await seed(`${userPath(OWNER)}/exportCheckoutSessions/cs_test_123`, { status: "open" });
    await seed(`${userPath(OWNER)}/exportCheckoutLocks/${PROJECT}`, { status: "open" });
    await seed("stripeWebhookEvents/evt_123", { processedAt: NOW });
    await assertFails(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportCheckoutSessions/cs_test_123`)));
    await assertFails(getDoc(doc(authed(OWNER), `${userPath(OWNER)}/exportCheckoutLocks/${PROJECT}`)));
    await assertFails(getDoc(doc(authed(OWNER), "stripeWebhookEvents/evt_123")));
  });
});

describe("owned investigation visibility and backend-only integrity", () => {
  beforeEach(async () => {
    await seed("investigations/inv-owner", {
      userId: OWNER,
      ownerId: OWNER,
      caseId: PROJECT,
      projectId: PROJECT,
      status: "active",
      createdAt: NOW
    });
    await seed("investigations/inv-owner/synthesis/latest", {
      status: "complete",
      summary: "Verified synthesis"
    });
    await seed("investigations/inv-owner/plans/user_review", {
      status: "ready_for_review",
      question: "What happened?",
      schemaVersion: 1
    });
    await seed("investigations/inv-owner/findings/finding-a", {
      agent: "smith",
      summary: "Canonical evidence inspected.",
      artifactIds: ["artifact-a"]
    });
  });

  test("owner can read investigation and synthesis; another user cannot", async () => {
    await assertSucceeds(getDoc(doc(authed(OWNER), "investigations/inv-owner")));
    await assertSucceeds(getDoc(doc(authed(OWNER), "investigations/inv-owner/synthesis/latest")));
    await assertSucceeds(getDoc(doc(authed(OWNER), "investigations/inv-owner/plans/user_review")));
    await assertSucceeds(getDoc(doc(authed(OWNER), "investigations/inv-owner/findings/finding-a")));
    await assertFails(getDoc(doc(authed(OTHER), "investigations/inv-owner")));
    await assertFails(getDoc(doc(authed(OTHER), "investigations/inv-owner/synthesis/latest")));
  });

  test.each(["tasks", "plans", "assignments", "findings", "decisions", "synthesis", "telemetry", "evidence"])(
    "client cannot forge %s records",
    async (name) => {
      await assertFails(setDoc(
        doc(authed(OWNER), `investigations/inv-owner/${name}/forged`),
        { status: "complete", createdAt: NOW }
      ));
    }
  );
});
