/* LIVE verification: ERIE -> Wiggins -> evidence -> result, against prod data. */
process.env.GOOGLE_APPLICATION_CREDENTIALS =
  process.env.GOOGLE_APPLICATION_CREDENTIALS ||
  require("path").join(process.env.APPDATA, "gcloud", "application_default_credentials.json");

const admin = require("firebase-admin");
admin.initializeApp({
  credential: admin.credential.applicationDefault(),
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app"
});
const { getFirestore } = require("firebase-admin/firestore");
const db = getFirestore();

const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const PROJECT_ID = "pUQBeezQAKUgbfSBlow5";
const CASE_ID = PROJECT_ID;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const out = {};
  console.log("=== LIVE ERIE-DRIVEN AGENT LOOP VERIFICATION ===");

  // 1. Existing ERIE state.
  const projSnap = await db
    .collection("users").doc(UID).collection("projects").doc(PROJECT_ID)
    .collection("erieProjections").get();
  const projections = projSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const unknowns = projections.filter((p) => p.object?.state === "known_unknown");
  const conflicted = projections.filter((p) => p.object?.state === "conflicted");
  console.log("erieProjections total:", projections.length, "known_unknown:", unknowns.length, "conflicted:", conflicted.length);
  for (const p of unknowns.slice(0, 3)) console.log("  UNKNOWN:", p.projectionId, p.subject?.noun, p.relation, "supportingEvents:", (p.supportingEventIds || []).length);
  for (const p of conflicted.slice(0, 3)) console.log("  CONFLICTED:", p.projectionId, p.subject?.noun, p.relation, "candidates:", (p.object?.candidates || []).map((c) => c.noun).join(", "));
  out.projections = { total: projections.length, unknowns: unknowns.length, conflicted: conflicted.length };

  const ledgerSnap = await db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID).collection("state").doc("erieLedger").get();
  const ledger = ledgerSnap.exists ? ledgerSnap.data() : null;
  console.log("erieLedger state:", ledger && { status: ledger.status, events: ledger.eventCount, projections: ledger.projectionCount });

  // 2. Canonical investigation.
  const invSnap = await db.collection("investigations").where("caseId", "==", CASE_ID).limit(20).get();
  const invs = invSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const canonical = invs.find((d) => !String(d.id).startsWith("chat_")) || invs[0] || null;
  console.log("investigations:", invs.length, "canonical:", canonical && canonical.id);
  out.investigationId = canonical && canonical.id;

  // 3. Dispatch (real module, live data).
  const { dispatchErieOpportunities } = require("D:/Sherlock/functions/erieOpportunityDispatch");
  const t0 = Date.now();
  const report = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
  const dispatchMs = Date.now() - t0;
  console.log("dispatch:", JSON.stringify({ investigationId: report.investigationId, reason: report.reason, opportunities: report.opportunities.map((o) => o.opportunityId), dispatched: report.dispatched.map((d) => d.taskId), skippedActive: report.skipped.active, skippedCompleted: report.skipped.completed }));
  out.dispatch = { reason: report.reason, opportunities: report.opportunities.length, dispatched: report.dispatched.length, skippedActive: report.skipped.active.length, skippedCompleted: report.skipped.completed.length, dispatchMs };

  if (!report.dispatched.length) {
    console.log("no new tasks dispatched; checking existing tasks for results");
  }

  // 4. Wait for fire-and-forget workers, then read tasks + decisions.
  const waitMs = 30000;
  console.log("waiting", waitMs / 1000, "s for agent workers...");
  await sleep(waitMs);

  const tasksSnap = await db.collection("investigations").doc(canonical.id).collection("tasks")
    .where("metadata.source", "==", "erie").limit(20).get();
  const tasks = tasksSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  console.log("erie-driven tasks found:", tasks.length);
  for (const t of tasks) {
    console.log("  TASK", t.id, "status=", t.status, "type=", t.type, "opp=", t.metadata?.opportunityId);
    if (t.result) console.log("    result:", JSON.stringify(t.result));
  }
  out.tasks = tasks.map((t) => ({ id: t.id, status: t.status, type: t.type, opportunityId: t.metadata?.opportunityId, result: t.result }));

  // Decisions recorded by the agent.
  const decisionIds = tasks.map((t) => t.decisionId).filter(Boolean);
  for (const decisionId of decisionIds) {
    const dSnap = await db.collection("investigations").doc(canonical.id).collection("decisions").doc(decisionId).get();
    if (dSnap.exists) {
      const d = dSnap.data();
      console.log("  DECISION", decisionId, "agent=", d.agent, "code=", d.decision, "status=", d.status);
      console.log("    summary:", d.summary);
      console.log("    evidenceIds:", (d.evidenceIds || []).length, "artifactIds:", (d.artifactIds || []).length, "reasonCodes:", (d.reasonCodes || []).join(", "));
      console.log("    metadata:", JSON.stringify(d.metadata));
      out.decisions = out.decisions || [];
      out.decisions.push({ id: decisionId, agent: d.agent, code: d.decision, summary: d.summary, evidenceCount: (d.evidenceIds || []).length, metadata: d.metadata });
    }
  }

  // 5. Dedup check: second dispatch must not create duplicates.
  const second = await dispatchErieOpportunities({ db, uid: UID, projectId: PROJECT_ID, caseId: CASE_ID });
  console.log("second dispatch: dispatched=", second.dispatched.length, "skippedActive=", second.skipped.active.length, "skippedCompleted=", second.skipped.completed.length);
  out.dedup = { dispatched: second.dispatched.length, skippedActive: second.skipped.active.length, skippedCompleted: second.skipped.completed.length };

  require("fs").writeFileSync(process.env.TEMP + "\\live-erie-report.json", JSON.stringify(out, null, 2));
  console.log("=== DONE ===");
  process.exit(0);
})().catch((e) => { console.error("LIVE FAILED", e); process.exit(1); });