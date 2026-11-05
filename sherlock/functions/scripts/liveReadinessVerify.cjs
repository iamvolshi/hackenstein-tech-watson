/* LIVE verification: case cognition readiness transitions on a genuinely
   fresh ingestion + temporal question before/after READY + ARC regression. */
process.env.GOOGLE_APPLICATION_CREDENTIALS =
  process.env.GOOGLE_APPLICATION_CREDENTIALS ||
  require("path").join(process.env.APPDATA, "gcloud", "application_default_credentials.json");
process.env.FIREBASE_CONFIG = JSON.stringify({
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app",
  databaseURL: "https://sherlock-xprize.firebaseio.com"
});
const admin = require("firebase-admin");
admin.initializeApp({
  credential: admin.credential.applicationDefault(),
  projectId: "sherlock-xprize",
  storageBucket: "sherlock-xprize.firebasestorage.app"
});
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const db = getFirestore();

const UID = "IQHGhxFdOiXcPdcJTZ2uGJSyvOA2";
const CASE_ID = "chronos_readiness_verify_20260816";
const PROJECT_ID = CASE_ID;
const FIXTURE_ZIP = "D:/ARCHETemp/opencode/fixture/chronos_fresh_chat.zip";
const SOURCE_NAME = "chronos_fresh_chat.zip";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const { readCaseCognition, buildCognitionNote } = require("D:/Sherlock/functions/caseCognitionReadiness");

async function readiness() {
  const p = await readCaseCognition({ db, uid: UID, projectId: PROJECT_ID });
  return {
    components: p.components,
    summaryFirst: p.summaryFirst,
    caseCognition: p.caseCognition,
    counts: p.counts
  };
}

async function askTemporal(question) {
  const { isHistoryQuestion } = require("D:/Sherlock/functions/historyQuery");
  const { expandQueryTerms } = require("D:/Sherlock/functions/ingestion/artifactSearch");
  const artifactSearch = require("D:/Sherlock/functions/ingestion/artifactSearch");
  const { resolveTemporalScope } = require("D:/Sherlock/functions/temporalScopeResolver");
  const { readSummaryHierarchyAtScope } = require("D:/Sherlock/functions/temporalHierarchyRetrieval");
  const { scoreText, scorePhrases, extractRelevantSnippet, artifactEvidenceContent, searchArtifacts, extractEvidenceWindows } = artifactSearch;

  const cognition = await readCaseCognition({ db, uid: UID, projectId: PROJECT_ID });
  const note = buildCognitionNote({ cognition, isTemporalQuestion: true });
  const expandedQuery = expandQueryTerms(question.trim());
  let windows = [];
  const scope = resolveTemporalScope(question.trim());
  if (scope) {
    const scoped = await readSummaryHierarchyAtScope({ db, uid: UID, projectId: PROJECT_ID, scope, expandedQuery });
    windows = scoped.windows;
  }
  if (!windows.length) {
    const snap = await db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID).collection("temporalSummaries").limit(150).get();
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
  if (!windows.length) {
    const search = await searchArtifacts({ uid: UID, projectId: PROJECT_ID, query: question.trim(), expandedQuery, maxResults: 5, maxContentPerArtifact: 1500 });
    for (const a of search.artifacts || []) {
      const content = artifactEvidenceContent(a);
      if (content.length < 50) continue;
      const found = extractEvidenceWindows(content, expandedQuery.expandedTerms, { contextChars: 300, maxWindows: 2, phrases: expandedQuery.phrases });
      for (const w of found) windows.push({ ...w, artifactId: a.artifactId, conversationTitle: a.title || a.artifactId, type: a.type });
    }
  }
  windows.sort((a, b) => b.score - a.score);
  return { cognition, note, windows: windows.slice(0, 6) };
}

async function geminiAnswer(question, note, windows) {
  const { generateGemini } = require("D:/Sherlock/functions/geminiRouter");
  const plan = { purpose: "chat", agent: "sherlock", temperature: 0.3, maxOutputTokens: 600 };
  const excerpts = windows.map((w, i) => `[WINDOW ${i + 1}] ${w.artifactId}: ${(w.excerpt || "").slice(0, 500)}`).join("\n\n");
  const prompt = `Answer from the evidence windows only. Do not invent. If windows are insufficient, say so.\nQuestion: ${question}\n\n${excerpts || "(no windows)"}`;
  const gen = await generateGemini(plan, prompt, { systemInstruction: "Answer from supplied evidence only.", temperature: 0.3, maxOutputTokens: 600 });
  return gen.text.slice(0, 700);
}

(async () => {
  console.log("=== LIVE CASE COGNITION READINESS VERIFICATION ===");
  const out = {};

  // Fresh case through the production path.
  const ts = Date.now();
  const sourceId = `${ts}-${SOURCE_NAME}`;
  const storagePath = `users/${UID}/projects/${PROJECT_ID}/sources/${sourceId}/${ts}_${SOURCE_NAME}`;
  const batch = db.batch();
  batch.set(db.collection("users").doc(UID).collection("cases").doc(CASE_ID), {
    name: "Readiness Verify", owner: UID, status: "active", projectId: PROJECT_ID,
    createdAt: FieldValue.serverTimestamp(), updatedAt: FieldValue.serverTimestamp(), schemaVersion: 1
  });
  batch.set(db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID), {
    ownerId: UID, caseId: CASE_ID, projectId: PROJECT_ID, status: "active",
    createdAt: FieldValue.serverTimestamp(), updatedAt: FieldValue.serverTimestamp(), schemaVersion: 1
  });
  await batch.commit();
  await admin.storage().bucket().upload(FIXTURE_ZIP, { destination: storagePath, contentType: "application/zip" });
  await db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID).collection("sources").doc(sourceId).set({
    fileName: SOURCE_NAME, storagePath, mimeType: "application/zip",
    uploadedAt: FieldValue.serverTimestamp(), fileLastModified: ts, caseId: CASE_ID
  });
  const jobRef = await db.collection("jobs").add({
    uid: UID, projectId: PROJECT_ID, sourceId, status: "queued", progressPercentage: 0,
    error: { message: null, code: null },
    fileInfo: { name: SOURCE_NAME, size: 1673, mimeType: "application/zip" },
    createdAt: FieldValue.serverTimestamp(), startedAt: null, updatedAt: FieldValue.serverTimestamp(), completedAt: null
  });
  console.log("fresh case queued:", jobRef.id);
  const t0 = Date.now();

  // Poll readiness transitions.
  let askedDuringBuild = false;
  const transitions = [];
  let prev = "";
  for (let i = 0; i < 30; i++) {
    await sleep(10000);
    const r = await readiness();
    const sig = `${r.components.ingestion}|${r.components.chronos}|${r.components.nouns}|${r.components.erie}|${r.components.summaries}|${r.caseCognition}`;
    if (sig !== prev) {
      transitions.push({ at: Math.round((Date.now() - t0) / 1000) + "s", ...r.components, caseCognition: r.caseCognition, summaryFirst: r.summaryFirst });
      console.log(JSON.stringify(transitions[transitions.length - 1]));
      prev = sig;
    }
    if (!askedDuringBuild && (r.components.chronos === "BUILDING" || r.components.erie === "BUILDING" || r.components.summaries === "BUILDING" || r.components.ingestion === "BUILDING")) {
      askedDuringBuild = true;
      console.log("=== ASK DURING BUILD ===");
      const q = await askTemporal("when did i start working on the bakery?");
      const ans = await geminiAnswer("when did i start working on the bakery?", q.note, q.windows);
      console.log("cognition at question time:", JSON.stringify(q.cognition.components));
      console.log("disclosure:", q.note || "(none)");
      console.log("windows:", q.windows.length, "answer:", ans.slice(0, 300));
      out.duringBuild = { components: q.cognition.components, disclosure: q.note, windows: q.windows.length, answer: ans.slice(0, 300) };
    }
    if (r.caseCognition === "READY") break;
  }
  out.transitions = transitions;

  // Ask after READY.
  console.log("=== ASK AFTER READY ===");
  const q2 = await askTemporal("when did i start working on the bakery?");
  const ans2 = await geminiAnswer("when did i start working on the bakery?", q2.note, q2.windows);
  console.log("cognition:", JSON.stringify(q2.cognition.components));
  console.log("disclosure:", q2.note || "(none)");
  console.log("windows:", q2.windows.length, "| answer:", ans2.slice(0, 400));
  out.afterReady = { components: q2.cognition.components, disclosure: q2.note, windows: q2.windows.length, answer: ans2.slice(0, 400) };

  // ARC regression on the demo case.
  const demoCaseId = "pUQBeezQAKUgbfSBlow5";
  const { readCaseCognition: readCogn } = require("D:/Sherlock/functions/caseCognitionReadiness");
  const arcCognition = await readCogn({ db, uid: UID, projectId: demoCaseId });
  console.log("=== ARC QUESTION (demo case) ===");
  console.log("cognition at question time:", JSON.stringify(arcCognition.components), "summaryFirst:", arcCognition.summaryFirst);
  const arcNote = buildCognitionNote({ cognition: arcCognition, isTemporalQuestion: true });
  console.log("disclosure:", arcNote || "(none)");
  out.arc = { components: arcCognition.components, summaryFirst: arcCognition.summaryFirst, disclosure: arcNote };

  require("fs").writeFileSync(process.env.TEMP + "\\readiness-live.json", JSON.stringify(out, null, 2));
  console.log("=== DONE ===");
  process.exit(0);
})().catch((e) => { console.error("LIVE FAILED", e); process.exit(1); });
