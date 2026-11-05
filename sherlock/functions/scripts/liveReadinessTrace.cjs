process.env.GOOGLE_APPLICATION_CREDENTIALS =
  process.env.GOOGLE_APPLICATION_CREDENTIALS ||
  require("path").join(process.env.APPDATA, "gcloud", "application_default_credentials.json");
process.env.FIREBASE_CONFIG = JSON.stringify({ projectId: "sherlock-xprize", storageBucket: "sherlock-xprize.firebasestorage.app", databaseURL: "https://sherlock-xprize.firebaseio.com" });
const admin = require("firebase-admin");
admin.initializeApp({ credential: admin.credential.applicationDefault(), projectId: "sherlock-xprize", storageBucket: "sherlock-xprize.firebasestorage.app" });
const { getFirestore } = require("firebase-admin/firestore");
const db = getFirestore();
const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const { projectCaseCognition } = require("D:/Sherlock/functions/caseCognitionReadiness");

(async () => {
  const proj = await db.collection("users").doc(UID).collection("projects").get();
  console.log("projects:", proj.size);
  for (const p of proj.docs) {
    const pid = p.id;
    const artifacts = await p.ref.collection("artifacts").get().catch(() => null);
    if (!artifacts) continue;
    const aCount = artifacts.size;
    if (aCount < 300) continue; // focus on the large production case
    const convs = artifacts.docs.filter((d) => d.data().type === "conversation").length;
    const [noun, erie, summary] = await Promise.all([
      p.ref.collection("state").doc("nounSummary").get().catch(() => null),
      p.ref.collection("state").doc("erieLedger").get().catch(() => null),
      p.ref.collection("state").doc("chronosSummaryGeneration").get().catch(() => null)
    ]);
    const signals = await p.ref.collection("sourceSignals").get().catch(() => null);
    const sources = await p.ref.collection("sources").get().catch(() => null);
    const projection = projectCaseCognition({
      sources: (sources?.docs || []).map((d) => d.data()),
      signals: (signals?.docs || []).map((d) => d.data()),
      nounState: noun?.exists ? noun.data() : null,
      erieState: erie?.exists ? erie.data() : null,
      summaryState: summary?.exists ? summary.data() : null
    });
    console.log(pid, "| artifacts:", aCount, "| convs:", convs);
    console.log("  noun:", noun?.exists ? JSON.stringify({ status: noun.data().status, discovered: noun.data().discoveredNounCount, materialized: noun.data().materializedNounCount }) : "MISSING");
    console.log("  erie:", erie?.exists ? JSON.stringify({ status: erie.data().status, events: erie.data().eventsDiscovered }) : "MISSING");
    console.log("  summary:", summary?.exists ? JSON.stringify({ status: summary.data().status, counts: summary.data().counts }) : "MISSING");
    console.log("  signals:", signals?.size, "sources:", sources?.size);
    console.log("  PROJECTION:", JSON.stringify(projection.components), "aggregate:", projection.caseCognition, "summaryFirst:", projection.summaryFirst);
  }
  process.exit(0);
})().catch((e) => { console.error("TRACE FAILED", e); process.exit(1); });
