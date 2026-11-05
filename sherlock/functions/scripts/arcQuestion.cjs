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
const { readCaseCognition, buildCognitionNote } = require("D:/Sherlock/functions/caseCognitionReadiness");
const { isHistoryQuestion } = require("D:/Sherlock/functions/historyQuery");
const artifactSearch = require("D:/Sherlock/functions/ingestion/artifactSearch");
const { expandQueryTerms, scoreText, scorePhrases, extractRelevantSnippet } = artifactSearch;
const { resolveTemporalScope } = require("D:/Sherlock/functions/temporalScopeResolver");
const { readSummaryHierarchyAtScope } = require("D:/Sherlock/functions/temporalHierarchyRetrieval");

(async () => {
  const question = "when did i start working on the arc?";
  const cognition = await readCaseCognition({ db, uid: UID, projectId: PID });
  const note = buildCognitionNote({ cognition, isTemporalQuestion: true });
  const expandedQuery = expandQueryTerms(question);
  let windows = [];
  const scope = resolveTemporalScope(question);
  if (scope) {
    const scoped = await readSummaryHierarchyAtScope({ db, uid: UID, projectId: PID, scope, expandedQuery });
    windows = scoped.windows;
  }
  if (!windows.length) {
    const snap = await db.collection("users").doc(UID).collection("projects").doc(PID).collection("temporalSummaries").limit(150).get();
    for (const doc of snap.docs) {
      const d = doc.data();
      if (d.chronosSummary !== true) continue;
      const parts = [d.narrative];
      Object.values(d.sections || {}).forEach((v) => { if (typeof v === "string") parts.push(v); });
      const text = parts.filter(Boolean).join(" ");
      const score = scoreText(text, expandedQuery.expandedTerms) + scorePhrases(text, expandedQuery.phrases || []);
      if (score <= 0) continue;
      windows.push({ artifactId: "summary:" + doc.id, conversationTitle: d.tier + " summary " + d.dateKey, excerpt: extractRelevantSnippet(text, expandedQuery.expandedTerms, 1000), score, type: "summary" });
    }
  }
  windows.sort((a, b) => b.score - a.score);
  console.log("cognition:", JSON.stringify(cognition.components), "| summaryFirst:", cognition.summaryFirst, "| disclosure:", note || "(none)");
  console.log("windows:", windows.length);
  windows.slice(0, 5).forEach((w) => console.log("  ", w.artifactId, "score", w.score, "|", (w.excerpt || "").slice(0, 120).replace(/\n/g, " ")));
  const { generateGemini } = require("D:/Sherlock/functions/geminiRouter");
  const excerpts = windows.slice(0, 6).map((w, i) => `[WINDOW ${i + 1}] ${w.artifactId}: ${(w.excerpt || "").slice(0, 500)}`).join("\n\n");
  const gen = await generateGemini({ purpose: "chat", agent: "sherlock", temperature: 0.3, maxOutputTokens: 600 },
    `Answer from the evidence windows only. Do not invent. If windows are insufficient, say so.\nQuestion: ${question}\n\n${excerpts || "(no windows)"}`,
    { systemInstruction: "Answer from supplied evidence only.", temperature: 0.3, maxOutputTokens: 600 });
  console.log("ANSWER:", gen.text.slice(0, 700));
  process.exit(0);
})().catch((e) => { console.error("ARC FAILED", e); process.exit(1); });
