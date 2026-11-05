import test from "node:test";
import assert from "node:assert/strict";
import { STATES, projectCaseCognition, buildCognitionNote, cognitionStateLabel } from "../src/caseCognitionModel.js";

const READY_NOUNS = { status: "ready", discoveredNounCount: 86, existenceNounCount: 86, materializedNounCount: 23 };
const READY_ERIE = { status: "ready", eventsDiscovered: 5, projectionsCreated: 2, currentKnownUnknownCount: 1 };
const READY_SUMMARIES = { status: "complete", counts: { day: 6, week: 6, month: 6, year: 2 } };
const READY_SOURCES = [{ status: "text_extracted" }];
const READY_SIGNALS = [{ chronosStatus: "complete" }];

function readyState(overrides = {}) {
  return {
    sources: READY_SOURCES,
    signals: READY_SIGNALS,
    nounState: READY_NOUNS,
    erieState: READY_ERIE,
    summaryState: READY_SUMMARIES,
    ...overrides
  };
}

test("empty state projects everything WAITING — never READY from nothing", () => {
  const p = projectCaseCognition({});
  assert.deepEqual(p.components, {
    ingestion: STATES.WAITING,
    chronos: STATES.WAITING,
    nouns: STATES.WAITING,
    erie: STATES.WAITING,
    summaries: STATES.WAITING
  });
  assert.equal(p.caseCognition, STATES.WAITING);
  assert.equal(p.summaryFirst, STATES.WAITING);
});

test("all components ready -> CASE COGNITION READY and summary-first READY", () => {
  const p = projectCaseCognition(readyState());
  assert.deepEqual(p.components, {
    ingestion: STATES.READY,
    chronos: STATES.READY,
    nouns: STATES.READY,
    erie: STATES.READY,
    summaries: STATES.READY
  });
  assert.equal(p.caseCognition, STATES.READY);
  assert.equal(p.summaryFirst, STATES.READY);
});

test("ingestion processing -> INGESTION BUILDING, case BUILDING", () => {
  const p = projectCaseCognition(readyState({ sources: [{ status: "queued" }] }));
  assert.equal(p.components.ingestion, STATES.BUILDING);
  assert.equal(p.caseCognition, STATES.BUILDING);
});

test("ingestion failure -> INGESTION FAILED, case FAILED", () => {
  const p = projectCaseCognition(readyState({ sources: [{ status: "extraction_failed" }] }));
  assert.equal(p.components.ingestion, STATES.FAILED);
  assert.equal(p.caseCognition, STATES.FAILED);
});

test("chronos signal building -> CHRONOS BUILDING; READY never manufactured", () => {
  const p = projectCaseCognition(readyState({ signals: [{ chronosStatus: "building" }] }));
  assert.equal(p.components.chronos, STATES.BUILDING);
  assert.equal(p.caseCognition, STATES.BUILDING);
  assert.equal(p.summaryFirst, STATES.BUILDING);
});

test("chronos signal failed -> CHRONOS FAILED, summary-first FAILED", () => {
  const p = projectCaseCognition(readyState({ signals: [{ chronosStatus: "failed" }] }));
  assert.equal(p.components.chronos, STATES.FAILED);
  assert.equal(p.summaryFirst, STATES.FAILED);
});

test("nouns building -> NOUNS BUILDING visible; counts still exposed", () => {
  const p = projectCaseCognition(readyState({ nounState: { status: "building", discoveredNounCount: 86 } }));
  assert.equal(p.components.nouns, STATES.BUILDING);
  assert.equal(p.counts.nouns.discovered, 86);
});

test("ERIE building -> ERIE BUILDING, case not ready", () => {
  const p = projectCaseCognition(readyState({ erieState: { status: "building" } }));
  assert.equal(p.components.erie, STATES.BUILDING);
  assert.equal(p.caseCognition, STATES.BUILDING);
});

test("summaries partial -> SUMMARIES FAILED (failed children never falsely ready)", () => {
  const p = projectCaseCognition(readyState({ summaryState: { status: "partial", counts: { day: 6, week: 6, month: 6, year: 2 }, failedPeriods: [{ tier: "day", dateKey: "2026-08-14" }] } }));
  assert.equal(p.components.summaries, STATES.FAILED);
  assert.equal(p.counts.summaryFailedPeriods, 1);
  assert.equal(p.caseCognition, STATES.FAILED);
});

test("summaries building -> SUMMARIES BUILDING; missing summaries -> WAITING", () => {
  assert.equal(projectCaseCognition(readyState({ summaryState: { status: "building" } })).components.summaries, STATES.BUILDING);
  assert.equal(projectCaseCognition(readyState({ summaryState: null })).components.summaries, STATES.WAITING);
});

test("projection is deterministic: identical input -> identical output", () => {
  const a = projectCaseCognition(readyState());
  const b = projectCaseCognition(readyState());
  assert.deepEqual(a, b);
});

test("summary-first AVAILABLE only when Chronos AND summaries READY", () => {
  assert.equal(projectCaseCognition(readyState()).summaryFirst, STATES.READY);
  // Nothing at all -> unavailable/waiting.
  assert.equal(projectCaseCognition({}).summaryFirst, STATES.WAITING);
  // Chronos ready but summaries absent -> partial availability (BUILDING).
  assert.equal(projectCaseCognition(readyState({ summaryState: null })).summaryFirst, STATES.BUILDING);
  const partial = projectCaseCognition(readyState({ summaryState: { status: "building" } }));
  assert.equal(partial.summaryFirst, STATES.BUILDING);
});

test("buildCognitionNote: temporal question + building cognition discloses incompleteness", () => {
  const note = buildCognitionNote({
    cognition: projectCaseCognition(readyState({ signals: [{ chronosStatus: "building" }] })),
    isTemporalQuestion: true
  });
  assert.match(note, /still processing this case/);
});

test("buildCognitionNote: temporal question + failed summaries distinguishes failure from absence", () => {
  const note = buildCognitionNote({
    cognition: projectCaseCognition(readyState({ summaryState: { status: "failed" } })),
    isTemporalQuestion: true
  });
  assert.match(note, /temporal index required .* has not completed/);
});

test("buildCognitionNote: ready cognition -> no disclosure (normal investigation)", () => {
  assert.equal(buildCognitionNote({ cognition: projectCaseCognition(readyState()), isTemporalQuestion: true }), null);
  assert.equal(buildCognitionNote({ cognition: projectCaseCognition(readyState()), isTemporalQuestion: false }), null);
});

test("buildCognitionNote: non-temporal + failed cognition still disclosed; building alone is not", () => {
  const failed = buildCognitionNote({ cognition: projectCaseCognition(readyState({ erieState: { status: "failed" } })), isTemporalQuestion: false });
  assert.match(failed, /failed to complete/);
  const building = buildCognitionNote({ cognition: projectCaseCognition(readyState({ erieState: { status: "building" } })), isTemporalQuestion: false });
  assert.equal(building, null);
});

test("cognitionStateLabel maps the authoritative projection to product vocabulary", () => {
  assert.equal(cognitionStateLabel(STATES.WAITING), "Waiting");
  assert.equal(cognitionStateLabel(STATES.BUILDING), "Processing");
  assert.equal(cognitionStateLabel(STATES.READY), "Ready for review");
  assert.equal(cognitionStateLabel(STATES.FAILED), "Processing issue");
});

test("CURRENT STATE never derives from historical decisions: label follows the projection", () => {
  // A historical "ready" decision exists in the case data, but the current
  // projection is BUILDING — the terminal label must say Processing.
  const projection = projectCaseCognition(readyState({ signals: [{ chronosStatus: "building" }] }));
  assert.equal(cognitionStateLabel(projection.caseCognition), "Processing");
  assert.notEqual(projection.caseCognition, STATES.READY);
});
