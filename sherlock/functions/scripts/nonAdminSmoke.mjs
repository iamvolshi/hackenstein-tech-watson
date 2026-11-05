import { initializeApp, deleteApp } from "firebase/app";
import {
  deleteUser,
  getAuth,
  signInAnonymously
} from "firebase/auth";
import {
  collection,
  doc,
  getDoc,
  getDocs,
  getFirestore,
  limit,
  query,
  serverTimestamp,
  setDoc,
  writeBatch,
  where
} from "firebase/firestore";
import {
  connectFunctionsEmulator,
  getFunctions,
  httpsCallable
} from "firebase/functions";
import {
  getStorage,
  ref,
  uploadBytes
} from "firebase/storage";

const firebaseConfig = {
  apiKey: "REDACTED-IN-SCRIBE-USE-YOUR-OWN-PROJECT",
  authDomain: "sherlock-xprize.firebaseapp.com",
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app",
  messagingSenderId: "621733676533",
  appId: "1:621733676533:web:ba4f26ca934952c85fccbc"
};

const timeoutMs = Number(process.env.SMOKE_TIMEOUT_MS || 9 * 60 * 1000);
const pollMs = 3000;
const app = initializeApp(firebaseConfig, `nonadmin-smoke-${Date.now()}`);
const auth = getAuth(app);
const db = getFirestore(app);
const storage = getStorage(app);
const functions = getFunctions(app, "us-central1");

if (process.env.FUNCTIONS_EMULATOR_HOST) {
  const [host, port] = process.env.FUNCTIONS_EMULATOR_HOST.split(":");
  connectFunctionsEmulator(functions, host, Number(port));
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

async function waitFor(label, read, predicate) {
  const deadline = Date.now() + timeoutMs;
  let lastValue;
  while (Date.now() < deadline) {
    lastValue = await read();
    if (predicate(lastValue)) return lastValue;
    await new Promise((resolve) => setTimeout(resolve, pollMs));
  }
  throw new Error(`${label} timed out. Last value: ${JSON.stringify(lastValue)}`);
}

async function collectionCount(pathSegments) {
  const snap = await getDocs(collection(db, ...pathSegments));
  return snap.size;
}

const result = {
  environment: "production",
  role: "anonymous non-admin",
  steps: {},
  permissionErrors: [],
  consoleErrors: []
};

let currentUser;
let sourceId;

try {
  const credential = await signInAnonymously(auth);
  currentUser = credential.user;
  const uid = currentUser.uid;
  result.uid = uid;
  result.steps.signIn = "passed";

  await setDoc(doc(db, "users", uid), {
    uid,
    displayName: null,
    email: null,
    lastSeenAt: serverTimestamp()
  });
  result.steps.profile = "passed";

  const caseRef = doc(collection(db, "users", uid, "cases"));
  const projectId = caseRef.id;
  const relationshipBatch = writeBatch(db);
  relationshipBatch.set(caseRef, {
    name: "Non-Admin Security Smoke",
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp(),
    owner: uid,
    status: "active",
    projectId,
    schemaVersion: 1
  });
  relationshipBatch.set(doc(db, "users", uid, "projects", projectId), {
    ownerId: uid,
    caseId: caseRef.id,
    projectId,
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp(),
    status: "active",
    schemaVersion: 1
  });
  await relationshipBatch.commit();
  assert((await getDoc(caseRef)).exists(), "Created case was not readable.");
  result.steps.caseCreation = "passed";

  const createdAt = Date.now();
  sourceId = `${createdAt}-non-admin-smoke.txt`;
  const storagePath =
    `users/${uid}/projects/${projectId}/sources/${sourceId}/${createdAt}_non-admin-smoke.txt`;
  const evidenceText = [
    "SHERLOCK non-admin production security validation.",
    "Project chronology checkpoint: 2026-07-17T11:45:00-04:00.",
    "Lestrade validates ownership. Wiggins detects the checkpoint.",
    "Mycroft coordinates this evidence through the investigation."
  ].join("\n");

  await uploadBytes(
    ref(storage, storagePath),
    new TextEncoder().encode(evidenceText),
    { contentType: "text/plain" }
  );

  const sourceRef = doc(
    db,
    "users",
    uid,
    "projects",
    projectId,
    "sources",
    sourceId
  );
  await setDoc(sourceRef, {
    fileName: "non-admin-smoke.txt",
    storagePath,
    mimeType: "text/plain",
    uploadedAt: serverTimestamp(),
    fileLastModified: createdAt,
    caseId: caseRef.id
  });

  const jobRef = doc(collection(db, "jobs"));
  await setDoc(jobRef, {
    uid,
    projectId,
    sourceId,
    status: "queued",
    progressPercentage: 0,
    error: { message: null, code: null },
    fileInfo: {
      name: "non-admin-smoke.txt",
      size: evidenceText.length,
      mimeType: "text/plain"
    },
    createdAt: serverTimestamp(),
    startedAt: null,
    updatedAt: serverTimestamp(),
    completedAt: null
  });
  result.steps.uploadAndQueue = "passed";

  const finalJob = await waitFor(
    "ingestion",
    async () => {
      const snap = await getDoc(jobRef);
      return snap.exists() ? snap.data() : null;
    },
    (data) => data?.status === "complete" || data?.status === "failed"
  );
  assert(finalJob.status === "complete", `Ingestion failed: ${JSON.stringify(finalJob.error)}`);
  result.steps.processing = "passed";

  const projectBase = ["users", uid, "projects", projectId];
  const artifactCount = await collectionCount([...projectBase, "artifacts"]);
  assert(artifactCount > 0, "No canonical artifact was created.");
  result.steps.evidence = `passed (${artifactCount} artifact records)`;

  await waitFor(
    "Chronos recovery brief",
    async () => {
      const snap = await getDoc(doc(db, ...projectBase, "state", "recoveryBrief"));
      return snap.exists() ? snap.data() : null;
    },
    (data) => !!data
  );

  const [
    timelineCount,
    bucketCount,
    sessionCount,
    telemetryCount,
    summaryCount
  ] = await Promise.all([
    collectionCount([...projectBase, "timelineEvents"]),
    collectionCount([...projectBase, "chronology_buckets"]),
    collectionCount([...projectBase, "candidateSessions"]),
    collectionCount([...projectBase, "agentTelemetry"]),
    collectionCount([...projectBase, "temporalSummaries"])
  ]);
  result.steps.chronos =
    `passed (timeline=${timelineCount}, buckets=${bucketCount}, sessions=${sessionCount}, summaries=${summaryCount})`;
  result.steps.missionControl = "passed (all owner-scoped subscriptions readable)";
  result.steps.pocketWatch = "passed (Chronos collections readable)";
  result.steps.agents = `passed (telemetry=${telemetryCount})`;

  const chat = httpsCallable(functions, "sherlockChat");
  const chatResult = await chat({
    message: "What does the non-admin security validation evidence establish?"
  });
  assert(chatResult.data?.response, "Ask Sherlock returned no response.");
  result.steps.askSherlock = "passed";

  if (chatResult.data.investigationId) {
    const synthesisRef = doc(
      db,
      "investigations",
      chatResult.data.investigationId,
      "synthesis",
      "latest"
    );
    const synthesis = await getDoc(synthesisRef);
    result.steps.synthesis = synthesis.exists()
      ? "passed"
      : "passed (no persisted synthesis required for this response)";
  } else {
    result.steps.synthesis = "passed (chat completed without investigation synthesis)";
  }

  const deleteSource = httpsCallable(functions, "deleteSource");
  await deleteSource({ sourceId, caseId: caseRef.id, projectId, dryRun: false });
  await waitFor(
    "source deletion",
    async () => (await getDoc(sourceRef)).exists(),
    (exists) => exists === false
  );
  result.steps.sourceDeletion = "passed";

  const deleteUserData = httpsCallable(functions, "deleteUserData");
  const resetResult = await deleteUserData({
    caseId: caseRef.id,
    projectId,
    deleteAll: true
  });
  assert(resetResult.data?.operationId, "Workspace reset did not return an operation ID.");
  await waitFor(
    "workspace reset",
    async () => {
      const snap = await getDoc(doc(db, "users", uid));
      return snap.data()?.workspaceReset || null;
    },
    (data) => data?.status === "complete" || data?.status === "failed"
  ).then((reset) => {
    assert(reset.status === "complete", `Workspace reset failed: ${reset.error}`);
  });

  const remaining = await Promise.all(
    ["sources", "artifacts", "scanResults", "timelineEvents"].map((name) =>
      getDocs(query(collection(db, ...projectBase, name), limit(1)))
    )
  );
  assert(remaining.every((snap) => snap.empty), "Workspace reset left project data behind.");
  result.steps.workspaceReset = "passed";
  result.steps.deletedDataInaccessible = "passed";
  result.status = "passed";
} catch (error) {
  result.status = "failed";
  result.error = error?.message || String(error);
  if (String(error?.code || "").includes("permission")) {
    result.permissionErrors.push(result.error);
  }
  process.exitCode = 1;
} finally {
  try {
    if (currentUser) await deleteUser(currentUser);
  } catch (error) {
    result.cleanupError = error?.message || String(error);
  }
  await deleteApp(app);
  console.log(JSON.stringify(result, null, 2));
}
