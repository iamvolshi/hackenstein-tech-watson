/* Production trace: ERIE terminal read path for the failing case.
 * Proves where ERIE data actually lives (projects/{caseId}) vs the projectId
 * the terminal feeds the adapter (investigation id). READ-ONLY. */
const admin = require("D:/Sherlock/functions/node_modules/firebase-admin");
const app = admin.initializeApp({
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app",
  databaseURL: "https://sherlock-xprize.firebaseio.com"
});
const db = admin.firestore();

const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const CASE_ID = "chronos_fresh_verify_20260816c";

async function main() {
  // 1. Where does ERIE data live for this case?
  const projBase = db.collection("users").doc(UID).collection("projects").doc(CASE_ID);
  const ledger = await projBase.collection("state").doc("erieLedger").get().catch((e) => ({ err: e.message }));
  console.log("projects/" + CASE_ID + "/state/erieLedger:", ledger.exists ? JSON.stringify(ledger.data()).slice(0, 220) : "MISSING");

  for (const name of ["erieEvents", "erieProjections", "erieTargets", "erieCriteria", "erieCommitments", "erieEventDependencies"]) {
    const snap = await projBase.collection(name).limit(3).get().catch((e) => ({ err: e.message }));
    console.log("projects/" + CASE_ID + "/" + name + ":", Array.isArray(snap.docs) ? snap.size + " docs" : "ERROR " + snap.err);
  }

  // 2. The investigation(s) for this case: their id vs caseId.
  const invsSnap = await db.collection("users").doc(UID).collection("investigations").limit(50).get().catch((e) => ({ err: e.message }));
  if (Array.isArray(invsSnap.docs)) {
    const matches = invsSnap.docs.filter((d) => (d.data().caseId || "") === CASE_ID);
    console.log("investigations matching case:", matches.length);
    for (const m of matches.slice(0, 5)) {
      console.log("  inv id:", m.id, "| caseId:", m.data().caseId, "| status:", m.data().status);
    }
    // Does any investigation id equal the case id? (i.e. would projectId=invId work?)
    console.log("any inv id == CASE_ID:", invsSnap.docs.some((d) => d.id === CASE_ID));
    // Where do OTHER cases' ERIE ledgers live (proving the canonical pattern)?
  } else {
    console.log("investigations read error:", invsSnap.err);
  }

  // 3. What the terminal feeds the adapter: projects/{investigationId}/state/erieLedger
  const invs2 = await db.collection("users").doc(UID).collection("investigations").limit(50).get();
  for (const m of invs2.docs.filter((d) => (d.data().caseId || "") === CASE_ID).slice(0, 2)) {
    const wrong = await db.collection("users").doc(UID).collection("projects").doc(m.id).collection("state").doc("erieLedger").get().catch((e) => ({ err: e.message }));
    console.log("projects/" + m.id + "/state/erieLedger (what terminal reads):", wrong.exists ? "EXISTS " + JSON.stringify(wrong.data()).slice(0, 80) : "MISSING");
  }
  process.exit(0);
}
main().catch((e) => { console.error("FATAL", e.message); process.exit(1); });
