/* LIVE fresh-ingest end-to-end proof.
   Creates a genuinely fresh case through the production ingestion path
   (Storage upload + source doc + queued job doc), then observes the FULL
   automatic chain executed by the DEPLOYED functions: ingestion ->
   chronos -> noun/ERIE population -> temporal summaries -> ERIE dispatch.
   Then runs summary-first investigations using the same modules the
   deployed Ask Sherlock handler uses. */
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
const CASE_ID = "chronos_fresh_verify_20260816c";
const PROJECT_ID = CASE_ID;
const FIXTURE_ZIP = "D:/ARCHETemp/opencode/fixture/chronos_fresh_chat.zip";
const SOURCE_NAME = "chronos_fresh_chat.zip";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const report = {};

(async () => {
  console.log("=== LIVE FRESH-INGEST END-TO-END PROOF ===");

  // ---------- 1. FRESH CASE (mirrors the client's atomic creation) ----------
  const ts = Date.now();
  const sourceId = `${ts}-${SOURCE_NAME}`;
  const storagePath = `users/${UID}/projects/${PROJECT_ID}/sources/${sourceId}/${ts}_${SOURCE_NAME}`;
  const caseRef = db.collection("users").doc(UID).collection("cases").doc(CASE_ID);
  const projectRef = db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID);

  const batch = db.batch();
  batch.set(caseRef, {
    name: "Chronos Fresh Ingest Verification",
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    owner: UID,
    status: "active",
    projectId: PROJECT_ID,
    schemaVersion: 1
  });
  batch.set(projectRef, {
    ownerId: UID,
    caseId: CASE_ID,
    projectId: PROJECT_ID,
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    status: "active",
    schemaVersion: 1
  });
  await batch.commit();
  console.log("case + project created:", CASE_ID);

  // ---------- 2. UPLOAD (production Storage path) ----------
  const bucket = admin.storage().bucket();
  await bucket.upload(FIXTURE_ZIP, { destination: storagePath, contentType: "application/zip" });
  console.log("uploaded fixture to", storagePath);

  // ---------- 3. SOURCE + JOB (mirrors uploader.js exactly) ----------
  const sourceRef = db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID).collection("sources").doc(sourceId);
  await sourceRef.set({
    fileName: SOURCE_NAME,
    storagePath,
    mimeType: "application/zip",
    uploadedAt: FieldValue.serverTimestamp(),
    fileLastModified: ts,
    caseId: CASE_ID
  });
  const jobRef = await db.collection("jobs").add({
    uid: UID,
    projectId: PROJECT_ID,
    sourceId,
    status: "queued",
    progressPercentage: 0,
    error: { message: null, code: null },
    fileInfo: { name: SOURCE_NAME, size: 1673, mimeType: "application/zip" },
    createdAt: FieldValue.serverTimestamp(),
    startedAt: null,
    updatedAt: FieldValue.serverTimestamp(),
    completedAt: null
  });
  console.log("job queued:", jobRef.id, "source:", sourceId);

  // ---------- 4. WATCH THE AUTOMATIC CHAIN ----------
  const base = () => db.collection("users").doc(UID).collection("projects").doc(PROJECT_ID);
  const counts = async (label) => {
    const out = { label };
    out.artifacts = (await base().collection("artifacts").get()).size;
    out.timeline = (await base().collection("timelineEvents").get()).size;
    out.signals = (await base().collection("sourceSignals").get()).size;
    const sig = await base().collection("sourceSignals").doc(sourceId).get().catch(() => null);
    out.signalStatus = sig?.exists ? String(sig.data().chronosStatus || sig.data().status) : "none";
    const noun = await base().collection("state").doc("nounSummary").get().catch(() => null);
    out.nouns = noun?.exists ? noun.data().status : "none";
    const erie = await base().collection("state").doc("erieLedger").get().catch(() => null);
    out.erie = erie?.exists ? erie.data().status : "none";
    const sums = await base().collection("temporalSummaries").get().catch(() => null);
    if (sums) {
      const byTier = { day: 0, week: 0, month: 0, year: 0 };
      for (const d of sums.docs) {
        const t = d.data().tier;
        if (byTier[t] !== undefined && d.data().chronosSummary === true) byTier[t]++;
      }
      out.summaries = byTier;
    }
    const tasks = await db.collection("investigations").doc(canonicalInvId()).collection("tasks")
      .where("metadata.source", "==", "erie").get().catch(() => null);
    if (tasks) out.erieTasks = tasks.size;
    console.log(JSON.stringify(out));
    return out;
  };

  function canonicalInvId() {
    return `inv_v1_${require("crypto").createHash("sha256").update(`${UID}\n${CASE_ID}\n${sourceId}`).digest("hex").slice(0, 32)}`;
  }

  // Phase A: job -> text_extracted -> signal building
  console.log("--- watching ingestion + chronos (poll 12s) ---");
  let signalComplete = false;
  for (let i = 0; i < 40; i++) {
    await sleep(12000);
    const sig = await base().collection("sourceSignals").doc(sourceId).get().catch(() => null);
    const status = sig?.exists ? String(sig.data().chronosStatus || sig.data().status) : "none";
    if (status === "complete" || status === "complete_with_warnings") { signalComplete = true; break; }
    if (i % 3 === 0) console.log("  signal:", status, "artifacts:", (await base().collection("artifacts").get()).size);
  }
  report.signalComplete = signalComplete;
  console.log("signal complete:", signalComplete);

  // Phase B: population + summaries + dispatch (post-signal chain)
  console.log("--- watching population + temporal + dispatch (poll 10s) ---");
  for (let i = 0; i < 30; i++) {
    await sleep(10000);
    const noun = await base().collection("state").doc("nounSummary").get().catch(() => null);
    const erie = await base().collection("state").doc("erieLedger").get().catch(() => null);
    const sums = await base().collection("temporalSummaries").get().catch(() => null);
    const invId = canonicalInvId();
    const tasks = await db.collection("investigations").doc(invId).collection("tasks")
      .where("metadata.source", "==", "erie").get().catch(() => null);
    const done = noun?.exists && erie?.exists && sums && sums.size > 0 && tasks && tasks.size > 0;
    if (done) break;
    if (i % 3 === 0) console.log("  noun:", noun?.exists && noun.data().status, "erie:", erie?.exists && erie.data().status, "summaries:", sums?.size || 0, "erieTasks:", tasks?.size || 0);
  }

  // ---------- 5. READOUT: population ----------
  console.log("=== POPULATION READOUT ===");
  const nounState = (await base().collection("state").doc("nounSummary").get()).data();
  console.log("nounState:", JSON.stringify({ status: nounState.status, discovered: nounState.discoveredNounCount, existence: nounState.existenceNounCount, materialized: nounState.materializedNounCount }));
  report.nouns = { discovered: nounState.discoveredNounCount, materialized: nounState.materializedNounCount };

  const erieState = (await base().collection("state").doc("erieLedger").get()).data();
  const countsOf = async (name) => (await base().collection(name).get()).size;
  const erieCounts = {
    events: await countsOf("erieEvents"),
    projections: await countsOf("erieProjections"),
    targets: await countsOf("erieTargets"),
    criteria: await countsOf("erieCriteria"),
    commitments: await countsOf("erieCommitments"),
    dependencies: await countsOf("erieEventDependencies")
  };
  console.log("erieState:", JSON.stringify({ status: erieState.status, ...erieCounts }));
  report.erie = erieCounts;

  const projections = (await base().collection("erieProjections").get()).docs.map((d) => d.data());
  const unknowns = projections.filter((p) => p.object?.state === "known_unknown");
  const conflicted = projections.filter((p) => p.object?.state === "conflicted");
  const supersessions = projections.reduce((s, p) => s + (p.resolutionHistory || []).filter((h) => h.stage === "superseded").length, 0);
  console.log("projections:", projections.map((p) => `${p.subject?.noun} ${p.relation} -> ${p.object?.state}`).join(" | "));
  console.log("known unknowns:", unknowns.map((p) => `${p.subject?.noun} ${p.relation} ______`).join(" | ") || "(none)");
  console.log("conflicted:", conflicted.length, "supersessions:", supersessions);
  report.unknowns = unknowns.map((p) => p.projectionId);
  report.conflicted = conflicted.length;
  report.supersessions = supersessions;

  // ---------- 6. TEMPORAL HIERARCHY ----------
  console.log("=== TEMPORAL HIERARCHY READOUT ===");
  const sums = (await base().collection("temporalSummaries").get()).docs.map((d) => ({ id: d.id, data: d.data() }));
  const byTier = { day: 0, week: 0, month: 0, year: 0 };
  const dayDates = [];
  for (const s of sums) {
    if (s.data.chronosSummary !== true) continue;
    byTier[s.data.tier]++;
    if (s.data.tier === "day" && s.data.periodStart) dayDates.push(s.data.periodStart);
  }
  console.log("summary counts:", JSON.stringify(byTier));
  dayDates.sort();
  console.log("earliest evidence day:", dayDates[0], "latest evidence day:", dayDates[dayDates.length - 1]);
  report.summaries = byTier;
  report.dateRange = { earliest: dayDates[0], latest: dayDates[dayDates.length - 1] };

  const undated = (await base().collection("artifacts").get()).docs.filter((d) => {
    const info = require("D:/Sherlock/functions/chronosSummaryGenerator").getChronosTimestampInfo(d.data());
    return !info;
  }).length;
  console.log("undated artifacts:", undated);
  report.undated = undated;

  // Provenance trace: year -> month -> week -> day -> evidence
  const year = sums.find((s) => s.data.tier === "year" && s.data.dateKey === "2026");
  if (year) {
    console.log("YEAR", year.id, "children:", (year.data.childSummaryIds || []).join(","));
    const monthId = year.data.childSummaryIds?.[0];
    if (monthId) {
      const month = sums.find((s) => s.id === monthId);
      console.log("  MONTH", monthId, "children:", (month?.data.childSummaryIds || []).join(","));
      const weekId = month?.data.childSummaryIds?.[0];
      if (weekId) {
        const week = sums.find((s) => s.id === weekId);
        console.log("    WEEK", weekId, "children:", (week?.data.childSummaryIds || []).join(","));
        const dayId = week?.data.childSummaryIds?.[0];
        if (dayId) {
          const day = sums.find((s) => s.id === dayId);
          console.log("      DAY", dayId, "evidenceIds:", (day?.data.evidenceIds || []).slice(0, 4).join(","));
          const artId = day?.data.evidenceIds?.[0];
          if (artId) {
            const art = await base().collection("artifacts").doc(artId).get();
            console.log("        EVIDENCE", artId, "exists:", art.exists);
          }
        }
      }
    }
  }
  report.provenance = { year: year?.id };

  // ---------- 7. ERIE-DRIVEN AGENT INVESTIGATION (automatic) ----------
  console.log("=== ERIE-DRIVEN AGENT READOUT ===");
  const invId = canonicalInvId();
  const invSnap = await db.collection("investigations").doc(invId).get();
  console.log("canonical investigation:", invId, "exists:", invSnap.exists);
  const tasks = (await db.collection("investigations").doc(invId).collection("tasks")
    .where("metadata.source", "==", "erie").get()).docs.map((d) => ({ id: d.id, ...d.data() }));
  for (const t of tasks) {
    console.log("  TASK", t.id, t.status, t.type, "opp:", t.metadata?.opportunityId, "subject:", t.metadata?.subjectNoun, "relation:", t.metadata?.relation);
    console.log("    temporalContext:", JSON.stringify(t.metadata?.temporalContext || null));
    console.log("    result:", JSON.stringify(t.result || null));
  }
  report.tasks = tasks.map((t) => ({ id: t.id, status: t.status, opportunityId: t.metadata?.opportunityId, result: t.result, temporalContext: t.metadata?.temporalContext }));
  const decisions = (await db.collection("investigations").doc(invId).collection("decisions").get()).docs
    .map((d) => d.data()).filter((d) => d.decision === "ERIE_UNKNOWN_INVESTIGATED");
  for (const d of decisions) {
    console.log("  DECISION", d.decisionId, "summary:", d.summary, "| metadata:", JSON.stringify(d.metadata));
  }

  // ---------- 8. INVESTIGATIONS (same modules the deployed handler uses) ----------
  console.log("=== SUMMARY-FIRST INVESTIGATIONS ===");
  const { isHistoryQuestion } = require("D:/Sherlock/functions/historyQuery");
  const artifactSearch = require("D:/Sherlock/functions/ingestion/artifactSearch");
  const { expandQueryTerms, searchArtifacts, extractEvidenceWindows, scoreText, scorePhrases, extractRelevantSnippet, artifactEvidenceContent } = artifactSearch;
  const { resolveTemporalScope } = require("D:/Sherlock/functions/temporalScopeResolver");
  const { readSummaryHierarchyAtScope } = require("D:/Sherlock/functions/temporalHierarchyRetrieval");

  // Faithful mirrors of the internal helpers in functions/index.js used by the
  // deployed sherlockChat handler (temporalSummaryText, matchedTermsInText,
  // resolveCanonicalInvestigationId, summaryFirstRetrieval, boundedRawFallback).
  function temporalSummaryText(summary) {
    const parts = [];
    if (summary.tier) parts.push(`tier:${summary.tier}`);
    if (summary.dateKey) parts.push(`date:${summary.dateKey}`);
    if (summary.narrative) parts.push(summary.narrative);
    const sections = summary.sections || {};
    for (const value of Object.values(sections)) {
      if (Array.isArray(value)) parts.push(value.filter((v) => typeof v === "string").join(", "));
      else if (typeof value === "string") parts.push(value);
    }
    if (Array.isArray(summary.evidenceIds)) parts.push(summary.evidenceIds.join(" "));
    if (Array.isArray(summary.sourceIds)) parts.push(summary.sourceIds.join(" "));
    return parts.filter(Boolean).join(" ");
  }
  function matchedTermsInText(text, terms) {
    const lower = text.toLowerCase();
    return [...new Set(terms.filter((t) => t.length >= 2 && lower.includes(t)))].slice(0, 6);
  }
  async function resolveCanonicalInvestigationId(dbx, caseId) {
    if (!caseId) return null;
    const snap = await dbx.collection("investigations").where("caseId", "==", caseId).limit(20).get();
    const docs = snap.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
    return docs.find((doc) => !String(doc.id).startsWith("chat_")) || docs[0] || null;
  }
  async function summaryFirstRetrieval({ dbx, uid, projectId, expandedQuery, caseId }) {
    const windows = [];
    const stats = { summaryCount: 0, summaryHits: 0, timelineCount: 0, timelineHits: 0, wigginsThreadHits: 0 };
    const projectBase = dbx.collection("users").doc(uid).collection("projects").doc(projectId);
    const terms = expandedQuery.expandedTerms;
    const phrases = expandedQuery.phrases || [];
    const snap = await projectBase.collection("temporalSummaries").limit(150).get();
    stats.summaryCount = snap.size;
    for (const doc of snap.docs) {
      const d = doc.data();
      if (d.chronosSummary !== true) continue;
      const text = temporalSummaryText(d);
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      stats.summaryHits++;
      const snippet = extractRelevantSnippet(text, terms, 1200);
      windows.push({
        excerpt: snippet, snippet: snippet.slice(0, 400),
        matchedTerms: matchedTermsInText(text, terms), score,
        artifactId: `summary:${doc.id}`,
        conversationTitle: `${d.tier || "summary"} summary ${d.dateKey || doc.id}`,
        sourceId: (d.sourceIds || [])[0] || null, type: "summary", startOffset: 0, endOffset: snippet.length
      });
    }
    const tSnap = await projectBase.collection("timelineEvents").limit(250).get();
    stats.timelineCount = tSnap.size;
    for (const doc of tSnap.docs) {
      const d = doc.data();
      const text = [d.title, d.eventType, d.evidenceType, d.conversationId].filter(Boolean).join(" ");
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      stats.timelineHits++;
      const snippet = extractRelevantSnippet(text, terms, 600);
      windows.push({
        excerpt: snippet, snippet: snippet.slice(0, 300),
        matchedTerms: matchedTermsInText(text, terms),
        score: Math.round(score * 0.9 * 10) / 10,
        artifactId: `timeline:${doc.id}`,
        conversationTitle: d.title || `Timeline event ${doc.id}`,
        sourceId: d.sourceId || null, type: "timeline", startOffset: 0, endOffset: snippet.length
      });
    }
    const canonical = await resolveCanonicalInvestigationId(dbx, caseId);
    if (canonical) {
      const decisionSnap = await dbx.collection("investigations").doc(canonical.id)
        .collection("decisions").doc("wiggins_case_structure").get();
      if (decisionSnap.exists) {
        const threads = Array.isArray(decisionSnap.data().metadata?.threads) ? decisionSnap.data().metadata.threads : [];
        if (threads.length) {
          stats.wigginsThreadHits = threads.length;
          windows.push({
            excerpt: `Detected case structure threads: ${threads.slice(0, 6).map((t) => `${t.term} (${t.count})`).join("; ")}.`,
            snippet: `Detected case structure threads: ${threads.slice(0, 6).map((t) => `${t.term} (${t.count})`).join("; ")}.`,
            matchedTerms: threads.slice(0, 6).map((t) => t.term),
            score: 8 + Math.min(threads.length, 6),
            artifactId: "wiggins:structure", conversationTitle: "Agent Wiggins - case structure",
            sourceId: null, type: "structure", startOffset: 0, endOffset: 0
          });
        }
      }
      const synthSnap = await dbx.collection("investigations").doc(canonical.id)
        .collection("synthesis").doc("latest").get().catch(() => null);
      if (synthSnap && synthSnap.exists) {
        const summary = String(synthSnap.data().summary || synthSnap.data().conclusion || "").trim();
        if (summary) {
          const s = summary.slice(0, 1200);
          windows.push({
            excerpt: s, snippet: s.slice(0, 400), matchedTerms: [], score: 6,
            artifactId: "synthesis:latest", conversationTitle: "Investigation synthesis summary",
            sourceId: null, type: "synthesis", startOffset: 0, endOffset: s.length
          });
        }
      }
    }
    return { windows, ...stats };
  }
  async function boundedRawFallback({ uid, projectId, expandedQuery, timeoutMs = 8000 }) {
    let search = null;
    let timedOut = false;
    try {
      search = await Promise.race([
        searchArtifacts({
          uid, projectId,
          query: (expandedQuery.terms || []).join(" "),
          expandedQuery, maxResults: 5, maxContentPerArtifact: 1500
        }),
        new Promise((resolve) => setTimeout(() => resolve(null), timeoutMs))
      ]);
    } catch (_) {
      search = null;
    }
    if (search === null) return { attempted: true, timedOut, hits: 0, windows: [], artifacts: null };
    if (!search.artifacts || search.artifacts.length === 0) return { attempted: true, timedOut, hits: 0, windows: [], artifacts: null };
    const windows = [];
    for (const a of search.artifacts) {
      const content = artifactEvidenceContent(a);
      if (content.length < 50) continue;
      const extracted = extractEvidenceWindows(content, expandedQuery.expandedTerms, {
        contextChars: 300, maxWindows: 2, phrases: expandedQuery.phrases, boostStartHistory: true
      });
      for (const w of extracted) {
        windows.push({ ...w, artifactId: a.artifactId, conversationTitle: a.title || a.displayName || a.fileName || a.artifactId, sourceId: a.sourceId, type: a.type });
      }
    }
    windows.sort((a, b) => b.score - a.score);
    return { attempted: true, timedOut, hits: windows.length, windows: windows.slice(0, 4), artifacts: search.artifacts };
  }

  async function investigate(question) {
    const scope = resolveTemporalScope(question.trim());
    const isHistory = isHistoryQuestion(question.trim()) || Boolean(scope);
    const expandedQuery = expandQueryTerms(question.trim());
    const reads = { summaries: 0, childSummaries: 0, events: 0, artifacts: 0, level: null, descended: false, mode: "standard", windows: 0 };
    let windows = [];
    if (isHistory) {
      if (scope) {
        const scoped = await readSummaryHierarchyAtScope({
          db, uid: UID, projectId: PROJECT_ID, scope, expandedQuery
        });
        reads.summaries = scoped.summariesRead;
        reads.childSummaries = scoped.childSummariesRead;
        reads.level = scoped.level;
        reads.descended = scoped.descended;
        reads.mode = "temporal_hierarchy";
        windows = scoped.windows;
        reads.windows = windows.length;
      }
      if (!windows.length) {
        const sfr = await summaryFirstRetrieval({ dbx: db, uid: UID, projectId: PROJECT_ID, expandedQuery, caseId: CASE_ID });
        reads.summaries += sfr.summaryCount;
        reads.childSummaries += sfr.summaryHits;
        reads.events = sfr.timelineCount;
        reads.level = reads.level || "summary_first";
        reads.mode = "summary_first";
        windows = sfr.windows;
        reads.windows = windows.length;
      }
      if (!windows.length) {
        const fb = await boundedRawFallback({ uid: UID, projectId: PROJECT_ID, expandedQuery });
        reads.mode = "bounded_raw_fallback";
        windows = fb.windows;
        reads.windows = windows.length;
        reads.artifacts = fb.artifacts?.length || 0;
      }
    }
    reads.artifactReads = windows.reduce((s, w) => s + (w.artifactId?.startsWith("summary:") || w.artifactId?.startsWith("timeline:") || w.artifactId?.startsWith("wiggins:") || w.artifactId?.startsWith("synthesis:") ? 0 : 1), 0);
    console.log(`Q: "${question}"`);
    console.log("  reads:", JSON.stringify(reads));
    return { question, reads, windows, expandedQuery };
  }

  const broad = await investigate("What happened in 2026?");
  const descent = await investigate("What happened on 2026-02-10?");
  const absence = await investigate("What happened on 2026-04-06?");
  report.investigations = { broad: broad.reads, descent: descent.reads, absence: absence.reads };

  // Model call: one bounded Gemini generation per question (same model as the
  // deployed handler), fed with the retrieved windows.
  const { generateGemini, modelFor } = require("D:/Sherlock/functions/geminiRouter");
  async function answer(q, reads, windows) {
    const plan = { purpose: "chat", agent: "sherlock", temperature: 0.3, maxOutputTokens: 600 };
    const excerpts = windows.slice(0, 6).map((w, i) => `[WINDOW ${i + 1}] ${w.artifactId}: ${(w.excerpt || "").slice(0, 600)}`).join("\n\n");
    const prompt = `Answer the question from the provided SHERLOCK evidence windows only. Do not invent facts. If the windows are insufficient, say so.\n\nQuestion: ${q}\n\n${excerpts || "(no windows retrieved)"}`;
    const started = Date.now();
    const gen = await generateGemini(plan, prompt, { systemInstruction: "You answer from supplied evidence only.", temperature: 0.3, maxOutputTokens: 600 });
    return { answer: gen.text.slice(0, 900), ms: Date.now() - started, tokens: gen.usage?.totalTokens };
  }

  const ans1 = await answer(broad.question, broad.reads, broad.windows);
  console.log("BROAD ANSWER:", ans1.answer.slice(0, 400));
  const ans2 = await answer(descent.question, descent.reads, descent.windows);
  console.log("DESCENT ANSWER:", ans2.answer.slice(0, 400));
  const ans3 = await answer(absence.question, absence.reads, absence.windows);
  console.log("ABSENCE ANSWER:", ans3.answer.slice(0, 400));
  report.modelCalls = [ans1, ans2, ans3].map((a) => ({ ms: a.ms, tokens: a.tokens }));
  report.answers = { broad: ans1.answer.slice(0, 400), descent: ans2.answer.slice(0, 400), absence: ans3.answer.slice(0, 400) };

  require("fs").writeFileSync(process.env.TEMP + "\\fresh-ingest-report.json", JSON.stringify(report, null, 2));
  console.log("=== DONE ===");
  process.exit(0);
})().catch((e) => { console.error("FRESH FAILED", e); process.exit(1); });