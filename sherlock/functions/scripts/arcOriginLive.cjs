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
const { readCaseCognition } = require("D:/Sherlock/functions/caseCognitionReadiness");
const { detectTemporalOriginIntent } = require("D:/Sherlock/functions/temporalOriginIntent");
const { lookupEarliestOccurrence, classifyOriginContext } = require("D:/Sherlock/functions/earliestOccurrenceSearch");
const { generateGemini } = require("D:/Sherlock/functions/geminiRouter");

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
function fmt(iso) {
  const ms = Date.parse(String(iso || ""));
  if (!Number.isFinite(ms)) return String(iso || "unknown");
  const d = new Date(ms);
  return `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}

async function originAnswer(question) {
  const t0 = Date.now();
  const cognition = await readCaseCognition({ db, uid: UID, projectId: PID });
  const intent = detectTemporalOriginIntent(question);
  console.log("intent:", JSON.stringify(intent));
  const result = await lookupEarliestOccurrence({
    db, uid: UID, projectId: PID,
    terms: intent.subjectTerms, aliases: intent.aliases, intent: intent.intent
  });
  const searchMs = Date.now() - t0;
  console.log("FULL REPORT:", JSON.stringify({
    surface: result.surface,
    lexical: result.lexicalOccurrenceCount,
    relevant: result.relevantOccurrenceCount,
    rejected: result.rejectedOccurrenceCount,
    ambiguous: result.ambiguousOccurrenceCount,
    disambigCalls: result.disambiguationModelCalls,
    earliestLexical: result.earliestLexicalEvidenceId,
    earliestRelevant: result.earliestRelevantEvidenceId,
    earliestRelevantTs: result.earliestRelevantTimestamp,
    rejectedCandidates: result.rejectedCandidates,
    hydrations: result.hydrations
  }));
  console.log("surface:", result.surface, "| candidates:", result.candidateCount, "| dated:", result.occurrences.dated.length, "| undated:", result.occurrences.undated.length, "| search ms:", searchMs);
  if (!result.occurrences.dated.length) {
    console.log("occurrenceCount: 0 -> fall through to existing retrieval");
    return;
  }
  const earliest = result.occurrences.dated[0];
  console.log("EARLIEST:", earliest.artifactId, "|", earliest.timestamp, "| term:", earliest.matchedTerm, "| field:", earliest.timestampField);
  console.log("CONTEXT:", earliest.context.replace(/\n/g, " ").slice(0, 300));
  const cls = classifyOriginContext(earliest.context);
  console.log("CLASSIFICATION:", cls);
  const second = result.occurrences.dated[1] || null;
  const backwards = intent.intent === "origin" && cls !== "START_SUPPORTED" && second;
  console.log("backward expansion used:", Boolean(backwards), second ? "| second: " + second.artifactId + " " + second.timestamp : "");

  if (intent.intent === "first_mention") {
    console.log("DETERMINISTIC ANSWER: The earliest arc mention I found is from " + fmt(earliest.timestamp) + ".");
  } else {
    // Mirrors the deployed sherlockChat origin answer contract.
    const qualification = cls === "PRIOR_ACTIVITY_REFERENCED"
      ? " That evidence indicates the work may have begun earlier, but this is the earliest evidence in this case."
      : "";
    console.log("DETERMINISTIC ORIGIN ANSWER: The earliest evidence I found of you working on " + intent.subject + " is from " + fmt(earliest.timestamp) + "." + qualification);
  }
}

(async () => {
  const cognition = await readCaseCognition({ db, uid: UID, projectId: PID });
  console.log("cognition:", JSON.stringify(cognition.components), "summaryFirst:", cognition.summaryFirst);
  console.log("=== Q1: when did i start working on the arc? ===");
  await originAnswer("when did i start working on the arc?");
  console.log("=== Q2: when did i first mention arc? ===");
  await originAnswer("when did i first mention arc?");
  process.exit(0);
})().catch((e) => { console.error("LIVE FAILED", e); process.exit(1); });
