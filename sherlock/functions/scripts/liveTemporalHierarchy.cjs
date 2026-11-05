/* LIVE verification: temporal summary hierarchy + summary-first retrieval. */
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
const projectBase = () => db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID);

(async () => {
  console.log("=== LIVE TEMPORAL HIERARCHY VERIFICATION ===");
  const out = {};

  // 1. Existing temporal summaries.
  const snap = await projectBase().collection("temporalSummaries").get();
  const byTier = { day: 0, week: 0, month: 0, year: 0 };
  for (const d of snap.docs) {
    const t = d.data().tier;
    if (byTier[t] !== undefined && d.data().chronosSummary === true) byTier[t]++;
  }
  console.log("existing temporalSummaries:", JSON.stringify(byTier), "total docs:", snap.size);
  out.existing = byTier;

  const years = snap.docs.filter((d) => d.data().tier === "year" && d.data().chronosSummary === true);
  for (const y of years.slice(0, 2)) {
    console.log("  YEAR", y.id, "periodStart:", y.data().periodStart, "children:", (y.data().childSummaryIds || []).length, "evidence:", y.data().evidenceCount);
    const months = (y.data().childSummaryIds || []).slice(0, 2);
    for (const m of months) {
      const ms = await projectBase().collection("temporalSummaries").doc(m).get();
      if (ms.exists) {
        console.log("    MONTH", m, "children:", (ms.data().childSummaryIds || []).length);
        const weeks = (ms.data().childSummaryIds || []).slice(0, 2);
        for (const w of weeks) {
          const ws = await projectBase().collection("temporalSummaries").doc(w).get();
          if (ws.exists) {
            console.log("      WEEK", w, "children:", (ws.data().childSummaryIds || []).length, "evidence:", ws.data().evidenceCount);
            const days = (ws.data().childSummaryIds || []).slice(0, 2);
            for (const day of days) {
              const ds = await projectBase().collection("temporalSummaries").doc(day).get();
              if (ds.exists) {
                console.log("        DAY", day, "evidence:", ds.data().evidenceCount, "first:", ds.data().firstTimestamp, "provenance:", (ds.data().evidenceIds || []).slice(0, 3).join(","));
              }
            }
          }
        }
      }
    }
  }

  // 2. Idempotent full build (population-complete path).
  const { generateChronosSummaries } = require("D:/Sherlock/functions/chronosSummaryGenerator");
  const t0 = Date.now();
  const build = await generateChronosSummaries({ userId: UID, projectId: PROJECT_ID, force: false, reason: "live_verify" });
  const buildMs = Date.now() - t0;
  console.log("full build (idempotent):", JSON.stringify(build));
  console.log("build duration ms:", buildMs);
  out.build = { ...build, buildMs };

  // 3. Period-scoped refine on the first day with evidence.
  const daySnap = await projectBase().collection("temporalSummaries")
    .where("tier", "==", "day").limit(5).get();
  const dayDoc = daySnap.docs.find((d) => d.data().evidenceCount > 0);
  if (dayDoc) {
    const { refineTemporalSummaries } = require("D:/Sherlock/functions/temporalSummaryRefinement");
    const dayKey = dayDoc.data().dateKey;
    const r1 = await refineTemporalSummaries({ userId: UID, projectId: PROJECT_ID, dayKeys: [dayKey], reason: "live_verify" });
    console.log("refine", dayKey, "->", JSON.stringify(r1));
    const r2 = await refineTemporalSummaries({ userId: UID, projectId: PROJECT_ID, dayKeys: [dayKey], reason: "live_verify2" });
    console.log("refine again (idempotency) ->", JSON.stringify(r2));
    out.refine = { dayKey, first: r1, second: r2 };
  }

  // 4. Summary-first retrieval at a resolved scope.
  const { resolveTemporalScope } = require("D:/Sherlock/functions/temporalScopeResolver");
  const { readSummaryHierarchyAtScope } = require("D:/Sherlock/functions/temporalHierarchyRetrieval");
  const q1 = "What happened in 2026?";
  const scope1 = resolveTemporalScope(q1);
  console.log("scope('" + q1 + "'):", JSON.stringify(scope1));
  const r1s = await readSummaryHierarchyAtScope({
    db, uid: UID, projectId: PROJECT_ID, scope: scope1,
    expandedQuery: { expandedTerms: ["2026"], phrases: [] }
  });
  console.log("summary-first year:", JSON.stringify({ level: r1s.level, descended: r1s.descended, summariesRead: r1s.summariesRead, childRead: r1s.childSummariesRead, windows: r1s.windows.length, first: r1s.windows[0] && { id: r1s.windows[0].artifactId, title: r1s.windows[0].conversationTitle, score: r1s.windows[0].score } }));
  out.summaryFirst = { scope: scope1, ...r1s, windows: undefined, firstWindow: r1s.windows[0] && { id: r1s.windows[0].artifactId, title: r1s.windows[0].conversationTitle, score: r1s.windows[0].score } };

  const q2 = "What happened on 2026-08-14?";
  const scope2 = resolveTemporalScope(q2);
  const r2s = await readSummaryHierarchyAtScope({
    db, uid: UID, projectId: PROJECT_ID, scope: scope2,
    expandedQuery: { expandedTerms: ["2026", "08", "14"], phrases: [] }
  });
  console.log("summary-first day:", JSON.stringify({ level: r2s.level, descended: r2s.descended, summariesRead: r2s.summariesRead, windows: r2s.windows.length }));
  out.dayScope = { scope: scope2, summariesRead: r2s.summariesRead, windows: r2s.windows.length };

  require("fs").writeFileSync(process.env.TEMP + "\\live-temporal-report.json", JSON.stringify(out, null, 2));
  console.log("=== DONE ===");
  process.exit(0);
})().catch((e) => { console.error("LIVE FAILED", e); process.exit(1); });