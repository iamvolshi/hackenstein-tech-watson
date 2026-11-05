process.env.GOOGLE_APPLICATION_CREDENTIALS =
  process.env.GOOGLE_APPLICATION_CREDENTIALS ||
  require("path").join(process.env.APPDATA, "gcloud", "application_default_credentials.json");
process.env.FIREBASE_CONFIG = JSON.stringify({ projectId: "sherlock-xprize", storageBucket: "sherlock-xprize.firebasestorage.app", databaseURL: "https://sherlock-xprize.firebaseio.com" });
const admin = require("firebase-admin");
admin.initializeApp({ credential: admin.credential.applicationDefault(), projectId: "sherlock-xprize", storageBucket: "sherlock-xprize.firebasestorage.app" });
const { getFirestore } = require("firebase-admin/firestore");
const db = getFirestore();
const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const PID = "pUQBeezQAKUgbfSBlow5";
const { findNounInManifests } = require("D:/Sherlock/functions/nounSummary");
const { getChronosTimestampInfo } = require("D:/Sherlock/functions/chronosSummaryGenerator");
const { artifactEvidenceContent } = require("D:/Sherlock/functions/ingestion/artifactSearch");

(async () => {
  const found = await findNounInManifests(db, UID, PID, "arc");
  console.log("manifest:", JSON.stringify(found && { noun: found.noun, occurrenceCount: found.occurrenceCount, evidenceCount: found.evidenceCount, refs: found.evidenceRefs }));
  if (!found) process.exit(0);
  for (const ref of found.evidenceRefs || []) {
    const snap = await db.collection("users").doc(UID).collection("projects").doc(PID).collection("artifacts").doc(ref).get();
    if (!snap.exists) { console.log(ref, "MISSING"); continue; }
    const d = snap.data();
    const info = getChronosTimestampInfo(d);
    const inline = artifactEvidenceContent({ ...d, artifactId: ref });
    console.log(ref, "| timestamp:", info && info.timestampMs ? new Date(info.timestampMs).toISOString() : "NONE", "| field:", info && info.field);
    console.log("  inline content length:", (inline || "").length);
    console.log("  payloads keys:", Object.keys(d.payloads || {}).join(","));
    console.log("  content externalized:", d.contentExternalized);
    const text = inline || "";
    console.log("  has 'arc' substring:", text.toLowerCase().includes("arc"));
    const m = text.match(/\barc\b/i);
    console.log("  word-boundary 'arc':", m ? "YES at " + m.index : "NO");
  }
  process.exit(0);
})().catch((e) => { console.error("ERR", e); process.exit(1); });
