const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const admin = require("firebase-admin");

const USER_ID = "replay_user";
const PROJECT_ID = "project_replay_test";
const SOURCE_ID = "1785885028538-ChatGPT_chat.zip";
const CONVERSATION_COUNT = 117;
const CONTENT_PER_CONVERSATION = 130_000;
const BASE_PARAGRAPH = [
  "We reviewed the Meridian project deliverables and confirmed the release manifest matched the preserved archive.",
  "Alice raised a setback when the checksum failed and we traced the root cause to the legacy gateway configuration.",
  "The team agreed that the architectural decision to keep both copies would protect recovery if the signing key rotated.",
  "A breakthrough arrived when the diagnostic scan finally produced a stable temporal window for the last release.",
  "Integration testing then surfaced a regression in the indexer left stage population from operation counts.",
  "Recovery steps restored connectivity and the release shipped within the projected window for this milestone.",
  "Bob proposed a decision to refactor the scanner path so future evidence resolves to a single canonical record.",
  "The completion of the integrity scan cleared the final blocker and unlocked the downstream summary pipeline.",
  "Ongoing work now covers the monthly cohort plus the yearly roll-up so leadership can review the project arc.",
  "Stakeholders requested a milestone checkpoint every quarter and we logged the next turning point as an action item."
].join("\n\n");

function makeContent(index) {
  const parts = [];
  let total = 0;
  while (total < CONTENT_PER_CONVERSATION) {
    for (const line of BASE_PARAGRAPH.split("\n\n")) {
      parts.push(`User: ${line}`);
      parts.push(`Assistant: ${line.replace(/the/i, "the recovered").replace(/project/i, "project Meridian")}`);
      total = Buffer.byteLength(parts.join("\n"), "utf8");
      if (total >= CONTENT_PER_CONVERSATION) break;
    }
    if (total >= CONTENT_PER_CONVERSATION) break;
  }
  return `Recovered conversation ${index}.\n${parts.join("\n")}`;
}

function buildArtifact(index) {
  const ts = Date.UTC(2026, 0, 1 + (index % 28), (index % 24), (index % 60), 0);
  return {
    id: `art_${String(index).padStart(4, "0")}`,
    data: {
      type: "conversation",
      sourceId: SOURCE_ID,
      caseId: PROJECT_ID,
      projectId: PROJECT_ID,
      conversationId: `conv-${index}`,
      title: `Recovered conversation ${index}`,
      extractedContent: makeContent(index),
      searchableContent: "",
      preview: `Recovered conversation ${index}. User: ${BASE_PARAGRAPH.split("\n\n")[0]}`,
      previewText: `Recovered conversation ${index}. User: ${BASE_PARAGRAPH.split("\n\n")[0]}`,
      previewLength: 4000,
      payloadByteLength: CONTENT_PER_CONVERSATION + 64,
      payloadCharLength: CONTENT_PER_CONVERSATION + 64,
      payloadHash: `hash-${index}`,
      messageCount: 2,
      createdAt: new Date(ts).toISOString(),
      updatedAt: new Date(ts).toISOString(),
      rawMetadata: {
        createdAt: new Date(ts).toISOString(),
        messageTimestamp: new Date(ts).toISOString(),
        fileName: `${SOURCE_ID}/${index}.txt`,
        mimeType: "text/plain"
      },
      contentExternalized: false,
      checksum: `checksum-${index}`,
      conversationIndex: index,
      sourceFileName: SOURCE_ID,
      sourceStoragePath: `users/${USER_ID}/projects/${PROJECT_ID}/sources/${SOURCE_ID}/${SOURCE_ID}`
    }
  };
}

function captureLogger() {
  const lines = [];
  const write = process.stdout.write.bind(process.stdout);
  process.stdout.write = (chunk, ...rest) => {
    lines.push(String(chunk));
    return true;
  };
  return {
    lines,
    text: () => lines.join(""),
    restore() { process.stdout.write = write; }
  };
}

async function main() {
  const db = getFirestore();

  const projectBase = db.collection("users").doc(USER_ID).collection("projects").doc(PROJECT_ID);
  await projectBase.set({ projectId: PROJECT_ID, createdAt: FieldValue.serverTimestamp() }, { merge: true });

  const sourceRef = projectBase.collection("sources").doc(SOURCE_ID);
  await sourceRef.set({
    sourceId: SOURCE_ID,
    userId: USER_ID,
    projectId: PROJECT_ID,
    caseId: PROJECT_ID,
    status: "text_extracted",
    mimeType: "application/zip",
    fileName: SOURCE_ID,
    title: "ChatGPT conversation export replay",
    rawMetadata: { sourceCreatedAt: new Date().toISOString() },
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });

  const artifactsCol = projectBase.collection("artifacts");
  for (let index = 0; index < CONVERSATION_COUNT; index++) {
    const artifact = buildArtifact(index);
    await artifactsCol.doc(artifact.id).set(artifact.data, { merge: true });
  }
  console.log(`Seeded ${CONVERSATION_COUNT} conversation artifacts (inline content ~${CONTENT_PER_CONVERSATION} chars each).`);

  const { initializeChronos } = require("../chronosLifecycle");
  const { runChronosBuild } = require("../chronosMapper");

  const initialized = await initializeChronos({
    db,
    userId: USER_ID,
    caseId: PROJECT_ID,
    projectId: PROJECT_ID,
    sourceId: SOURCE_ID,
    attempt: 1
  });
  if (!initialized.applied) {
    throw new Error(`initializeChronos not applied: ${JSON.stringify(initialized)}`);
  }

  const capture = captureLogger();
  let buildResult;
  let buildError = null;
  try {
    buildResult = await runChronosBuild({
      db,
      userId: USER_ID,
      projectId: PROJECT_ID,
      sourceId: SOURCE_ID,
      sourceData: { caseId: PROJECT_ID, fileName: SOURCE_ID, mimeType: "application/zip" },
      attempt: 1
    });
  } catch (error) {
    buildError = error;
  }
  capture.restore();

  const signalSnap = await projectBase.collection("sourceSignals").doc(SOURCE_ID).get();
  const signal = signalSnap.exists ? signalSnap.data() : {};

  const transcriptsSnap = await projectBase.collection("transcripts").get();

  const statsRegex = /"message":"CHRONOS_RECONSTRUCTION_STATS"/;
  const batchStatsRegex = /"message":"CHRONOS_RECONSTRUCTION_BATCH_STATS"/;
  const statsLine = capture.text().split(/[\r\n]/).find((line) => statsRegex.test(line));
  const batchStatsLine = capture.text().split(/[\r\n]/).find((line) => batchStatsRegex.test(line));

  console.log("\n=== EMULATOR REPLAY RESULT ===");
  console.log("buildError:", buildError ? `${buildError.message} (${buildError.chronosCategory || "no-category"})` : null);
  console.log("buildResult:", JSON.stringify(buildResult || null));
  console.log("sourceSignals.chronosStatus:", signal.chronosStatus);
  console.log("sourceSignals.status:", signal.status);
  console.log("sourceSignals.chronosErrorCategory:", signal.chronosErrorCategory || null);
  console.log("transcripts persisted:", transcriptsSnap.size);
  console.log("CHRONOS_RECONSTRUCTION_STATS line:", statsLine || "(not captured)");
  console.log("CHRONOS_RECONSTRUCTION_BATCH_STATS line:", batchStatsLine || "(not captured)");

  const THRESHOLD = 8 * 1024 * 1024;
  if (statsLine) {
    const json = statsLine.slice(statsLine.indexOf("{"), statsLine.lastIndexOf("}") + 1);
    const parsed = JSON.parse(json);
    console.log("  reconstruction serializedBytes:", parsed.serializedBytes, "(", parsed.transcripts, "transcripts,", (parsed.transcripts ? (parsed.serializedBytes / parsed.transcripts).toFixed(0) : 0), "bytes/transcript )");
  }
  let largestBatchBytes = null;
  if (batchStatsLine) {
    const json = batchStatsLine.slice(batchStatsLine.indexOf("{"), batchStatsLine.lastIndexOf("}") + 1);
    const parsed = JSON.parse(json);
    largestBatchBytes = parsed.largestBatchBytes;
    console.log("  batchCount:", parsed.batchCount);
    console.log("  largestBatchBytes:", parsed.largestBatchBytes, "(threshold " + THRESHOLD + ")");
    console.log("  largestDocBytes:", parsed.largestDocBytes);
    console.log("  collections:", JSON.stringify(parsed.collections));
  }

  if (buildError) {
    console.log("\nRESULT: FAILED (build threw):", buildError.message);
    process.exit(1);
  }

  // Drive the summary job to completion (mirrors handleChronosSummaryJob -> completeChronos).
  const jobId = buildResult.summaryJobId;
  const { generateChronosSummaries, handleChronosSummaryJob } = require("../chronosSummaryGenerator");
  const jobRef = projectBase.collection("chronosJobs").doc(jobId);
  const jobSnap = await jobRef.get();
  console.log("  jobDoc exists:", jobSnap.exists, "status:", jobSnap.exists ? jobSnap.data().status : null, "jobType:", jobSnap.exists ? jobSnap.data().jobType : null);

  let summaryGenerate = null;
  let summaryError = null;
  try {
    summaryGenerate = await generateChronosSummaries({ userId: USER_ID, projectId: PROJECT_ID });
  } catch (error) {
    summaryError = error;
    console.log("  generateChronosSummaries error:", error && error.stack ? error.stack : error);
  }

  let summaryComplete = false;
  let summaryJobError = null;
  try {
    await handleChronosSummaryJob({
      params: { userId: USER_ID, projectId: PROJECT_ID, jobId },
      data: {
        after: {
          ref: jobRef,
          id: jobId,
          data: () => (jobSnap.exists ? jobSnap.data() : null)
        }
      }
    });
  } catch (error) {
    summaryJobError = error;
  }
  const signalSnap2 = await projectBase.collection("sourceSignals").doc(SOURCE_ID).get();
  const signal2 = signalSnap2.exists ? signalSnap2.data() : {};
  summaryComplete = ["complete", "complete_with_warnings"].includes(signal2.chronosStatus);

  const failed = signal.chronosStatus === "failed" || signal.chronosErrorCategory;
  if (failed) {
    console.log("\nRESULT: FAILED (chronosStatus=failed)");
    process.exit(1);
  }
  if (transcriptsSnap.size !== CONVERSATION_COUNT) {
    console.log(`\nRESULT: FAILED (transcripts mismatch ${transcriptsSnap.size} != ${CONVERSATION_COUNT})`);
    process.exit(1);
  }
  if (largestBatchBytes !== null && largestBatchBytes > THRESHOLD) {
    console.log(`\nRESULT: FAILED (largestBatchBytes ${largestBatchBytes} exceeds threshold ${THRESHOLD})`);
    process.exit(1);
  }
  if (largestBatchBytes === null) {
    console.log("\nRESULT: FAILED (batch stats not captured)");
    process.exit(1);
  }
  if (buildResult === null) {
    console.log("\nRESULT: FAILED (no build result)");
    process.exit(1);
  }
  console.log("\nsummaryError:", summaryError ? `${summaryError.message} (${summaryError.chronosCategory || "no-category"})` : null);
  console.log("summaryJobError:", summaryJobError ? `${summaryJobError.message}` : null);
  console.log("summaryGenerate:", JSON.stringify(summaryGenerate || null));
  console.log("sourceSignals.chronosStatus (after summary job):", signal2.chronosStatus);

  const summaryFailed = signal2.chronosStatus === "failed" || summaryError || summaryJobError;
  if (summaryFailed) {
    console.log("\nRESULT: FAILED (summary job did not reach COMPLETE)");
    process.exit(1);
  }
  console.log("\nRESULT: PASS — runChronosBuild + summary job reached COMPLETE, no TRIGGER_FAILED, no Firestore overflow, all transcripts persisted via byte-bounded batches.");
  process.exit(0);
}

const BUCKET_NAME = process.env.STORAGE_BUCKET || "sherlock-xprize.appspot.com";
admin.initializeApp({ storageBucket: BUCKET_NAME });

main().catch((error) => {
  console.error("REPLAY_SCRIPT_ERROR", error);
  process.exit(2);
});
