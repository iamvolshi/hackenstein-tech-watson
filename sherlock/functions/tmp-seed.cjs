const { execSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const adcPath = path.join(process.env.APPDATA, "gcloud", "application_default_credentials.json");
process.env.GOOGLE_APPLICATION_CREDENTIALS = adcPath;

const admin = require("firebase-admin");
admin.initializeApp({ projectId: "sherlock-xprize" });
const { getFirestore, Timestamp } = require("firebase-admin/firestore");
const db = getFirestore();

const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const PROJECT = "bret_beta_synth";

const CONVERSATION = [
  "--- Monday ---",
  "Alex: still trying to pick a name for the bakery.",
  "Alex: I keep coming back to 'Second Rise' but I am not sure yet.",
  "Sam: Crumb Together sounds cute.",
  "Alex: my sister said Crumb Together is too cute, she rejected it hard.",
  "Alex: Okay, decided: Second Rise it is.",
  "--- Tuesday ---",
  "Alex: now the location. Portland has a few good spots.",
  "Alex: Sellwood and Hawthorne are both nice.",
  "Alex: Going with the Sellwood spot."
].join("\n");

async function seed() {
  const batch = db.batch();
  batch.set(db.doc(`users/${UID}/projects/${PROJECT}`), {
    ownerId: UID,
    name: "Bret Beta Synthetic",
    createdAt: Timestamp.now(),
    schemaVersion: 1
  });
  batch.set(db.doc(`users/${UID}/cases/${PROJECT}`), {
    projectId: PROJECT,
    name: "Bret Beta Synthetic",
    userId: UID,
    createdAt: Timestamp.now()
  });
  batch.set(db.doc(`users/${UID}/projects/${PROJECT}/artifacts/conv_1`), {
    sourceId: "src_bakery",
    title: "Bakery and location planning",
    fileName: "baker-chat.txt",
    type: "conversation",
    evidenceClass: "Primary",
    extractedContent: CONVERSATION,
    searchableContent: CONVERSATION,
    createdAt: Timestamp.fromDate(new Date("2026-01-15T00:00:00.000Z"))
  });
  batch.set(db.doc(`users/${UID}/projects/${PROJECT}/sourceSignals/src_bakery`), {
    sourceId: "src_bakery",
    projectId: PROJECT,
    userId: UID,
    chronosStatus: "complete",
    status: "complete",
    chronosCompletedAt: Timestamp.now(),
    updatedAt: Timestamp.now()
  });
  await batch.commit();
  console.log("SEEDED", PROJECT, "conversation chars:", CONVERSATION.length);
}

seed().catch((e) => { console.error("SEED ERR", e); process.exit(1); });
