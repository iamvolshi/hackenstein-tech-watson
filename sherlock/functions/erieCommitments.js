/**
 * SHERLOCK ERIE PROTOTYPE — commitments, obligations, fulfillment.
 *
 * The next cognitive progression: WHAT DID SOMEONE COMMIT TO (commitment),
 * WHAT ACTION DOES IT REQUIRE (obligation), and whether canonical evidence
 * establishes fulfillment. Deterministic, precision-first, evidence-backed.
 *
 * BOUNDARIES (hard rules):
 *   INTENT IS NOT OBLIGATION. TARGET IS NOT COMMITMENT.
 *   CRITERION IS NOT COMMITMENT. EVENT IS NOT COMMITMENT.
 *   An action never retroactively manufactures an obligation.
 *   No commitment without evidence. No actor without evidence.
 *   No fulfillment without evidence. No non-fulfillment without evidence.
 *   ABSENCE OF OBSERVED FULFILLMENT IS NOT PROOF OF VIOLATION.
 *   LATE FULFILLMENT IS STILL FULFILLMENT.
 *
 * States: open | fulfilled | unfulfilled | conflicted | unknown.
 *   open       — commitment exists, fulfillment pending/unresolved
 *   unknown    — the system cannot reliably evaluate fulfillment (e.g. the
 *                obligation maps to no fulfillment-capable event class)
 *   fulfilled  — canonical evidence establishes the obligation occurred
 *                (correct actor, matching object, recipient when material)
 *   unfulfilled— explicit non-delivery/failure evidence
 *   conflicted — incompatible fulfillment evidence without resolvable
 *                chronology
 * Deadline performance is SEPARATE: unknown | on_time | late (weekday
 * ordering only, never system time).
 */

const crypto = require("crypto");
const { getFirestore } = require("firebase-admin/firestore");

function contentHash(value) {
  return crypto.createHash("sha256").update(JSON.stringify(value)).digest("hex").slice(0, 24);
}

const TEMPORAL_STRENGTH = { current: 3, late: 2, none: 1, early: 0 };
const WEEKDAYS = { monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6, sunday: 7 };

const STATE_OPEN = "open";
const STATE_FULFILLED = "fulfilled";
const STATE_UNFULFILLED = "unfulfilled";
const STATE_CONFLICTED = "conflicted";
const STATE_UNKNOWN = "unknown";

const DEADLINE_UNKNOWN = "unknown";
const DEADLINE_ON_TIME = "on_time";
const DEADLINE_LATE = "late";

const TYPE = "sherlock_erie_prototype";
const COMMITMENT_SCHEMA_VERSION = 1;

// Commitment vocabulary (narrow, precision-first). Speculation is never a
// commitment; targets/criteria/events are never commitments.
const SPECULATION_RE = /\b(maybe|could|might|would be nice|ideally|if we|hypothetic|speculat|suggest|possibly|perhaps|should we)\b/i;
// First-person commitment with an explicit speaker prefix ("Alice: I'll...").
const SPEAKER_COMMIT_RE = /^([A-Z][A-Za-z']*(?::|：))\s*(?:I'?ll|I will|I am going to|I'm going to|I promise|I'll make sure)\s+(.+)$/i;
// Named third-party commitment. Case-sensitive entity group: the actor must be
// uppercase-initial and never a pronoun/determiner ("they agreed to…",
// "I'm committed to…" must not admit a fabricated actor).
const NAMED_COMMIT_RE = /^([A-Z][A-Za-z'-]*(?:\s+[A-Z][A-Za-z'-]*){0,1})\s+(?:agreed to|committed to|promised to|volunteered to)\s+(.+)$/;
const RECIPIENT_RE = /\bto\s+([A-Z][A-Za-z'-]*(?:\s+[A-Z][A-Za-z'-]*){0,1})\b/i;
// Indirect recipient: "send Bob the contract" -> Bob (a capitalized noun
// directly after send/deliver, followed by "the").
const RECIPIENT_INDIRECT_RE = /\b(?:send|sent|deliver|delivered|submit|submitted)\s+([A-Z][A-Za-z'-]*)\s+(?:the\s+)/i;
const DEADLINE_RE = /\b(?:by|before|no later than)\s+((?:Friday|Monday|Tuesday|Wednesday|Thursday|Saturday|Sunday)|[0-9]{1,2}\s*(?:am|pm|AM|PM)|[0-9]{1,2}:[0-9]{2})\b/i;

function normalize(text) {
  return String(text || "").trim().replace(/\s+/g, " ").toLowerCase().replace(/[.!?]+$/, "").slice(0, 140);
}

function significantWords(text) {
  return normalize(text).split(/\s+/).filter((w) => w.length >= 3).slice(0, 6);
}

function commitmentId(caseId, actorNormalized, obligationNormalized, artifactId, occurrenceIndex) {
  return `cmmt_${contentHash({ caseId, actor: actorNormalized, obligation: obligationNormalized, artifactId, occurrence: occurrenceIndex })}`;
}

function toSentence(text) {
  return String(text || "").trim().replace(/\s+/g, " ").slice(0, 400);
}

/**
 * Pure commitment extraction from one artifact's lines.
 * Returns { commitments, fulfillmentEvents } — the artifact's evidence lines
 * also carry fulfillment-capable events (sending/completion/non_delivery).
 */
function extractCommitmentsFromRecord(record, recordIndex) {
  const data = record.data || {};
  const artifactId = record.id;
  const content = data.extractedContent || data.searchableContent || data.preview || "";
  const commitments = [];
  const fulfillmentLines = [];
  if (!content.trim()) return { commitments, fulfillmentLines };

  const { admitCommitment } = require("./erieCommitmentAdmission");
  const lines = content.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  lines.forEach((line, occurrenceIndex) => {
    if (SPECULATION_RE.test(line)) return;
    const sentence = toSentence(line);

    let match = SPEAKER_COMMIT_RE.exec(sentence);
    if (match) {
      const actor = { noun: cleanEntity(match[1].replace(/[:：]/, "")), normalizedNoun: cleanEntity(match[1].replace(/[:：]/, "")).toLowerCase() };
      const obligation = match[2].trim();
      const decision = admitCommitment({ actor, obligation, line: sentence, pattern: "speaker" });
      if (decision.admitted) commitments.push(buildCommitment(artifactId, recordIndex, occurrenceIndex, sentence, actor, obligation));
      return;
    }
    match = NAMED_COMMIT_RE.exec(sentence);
    if (match) {
      const actor = { noun: cleanEntity(match[1]), normalizedNoun: cleanEntity(match[1]).toLowerCase() };
      const obligation = match[2].trim();
      const decision = admitCommitment({ actor, obligation, line: sentence, pattern: "named" });
      if (decision.admitted) commitments.push(buildCommitment(artifactId, recordIndex, occurrenceIndex, sentence, actor, obligation));
    }
  });
  return { commitments, fulfillmentLines: lines };
}

function buildCommitment(artifactId, recordIndex, occurrenceIndex, sentence, actor, obligation) {
  const recipientMatch = RECIPIENT_RE.exec(sentence) || RECIPIENT_INDIRECT_RE.exec(sentence);
  const deadlineMatch = DEADLINE_RE.exec(sentence);
  const recipient = recipientMatch
    ? { noun: cleanEntity(recipientMatch[1]), normalizedNoun: cleanEntity(recipientMatch[1]).toLowerCase() }
    : null;
  const deadlineRaw = deadlineMatch ? deadlineMatch[1].trim() : null;
  return {
    artifactId,
    recordIndex,
    occurrenceIndex,
    sentence,
    actor,
    obligation: obligation,
    normalizedObligation: normalize(obligation),
    recipient,
    deadlineRaw,
    commitmentEvidenceRefs: [{ artifactId, line: sentence }]
  };
}

function cleanEntity(raw) {
  return String(raw || "").trim().replace(/^(?:The|A|An)\s+/i, "").trim();
}

function stem4(word) {
  return String(word || "").toLowerCase().slice(0, 4);
}

function objectStemOverlap(commitmentObligation, eventObjectNoun) {
  const obligationStems = new Set(significantWords(commitmentObligation).map(stem4));
  const objectStems = new Set(significantWords(eventObjectNoun).map(stem4));
  for (const s of obligationStems) if (objectStems.has(s)) return true;
  // The obligation verb itself is a valid stem anchor.
  return false;
}

/**
 * Deterministic fulfillment evaluation for a commitment against the case's
 * fulfillment-capable events (sending/completion/non_delivery).
 */
function evaluateFulfillment(commitment, events) {
  const obligationKeys = significantWords(commitment.normalizedObligation);
  const isSending = /\b(send|sent|deliver|delivered|submit)\b/.test(commitment.normalizedObligation);
  const isCompletion = /\b(complete|completed|finish|finishing)\b/.test(commitment.normalizedObligation);
  const evaluable = isSending || isCompletion;
  if (!evaluable) return { state: STATE_UNKNOWN, evaluationReason: "unsupported_event_class", fulfillmentEvents: [], deadlineState: DEADLINE_UNKNOWN };

  const fulfilledEvents = [];
  const failureEvents = [];
  for (const event of events) {
    if (!commitment.actor || !event.subject) continue;
    if (event.subject.normalizedNoun !== commitment.actor.normalizedNoun) continue; // actor mismatch: no substitution
    const objectValue = (event.values || []).find((v) => v.role !== "recipient");
    const eventIsSending = event.eventClass === "sending";
    const eventIsCompletion = event.eventClass === "completion";
    if ((isSending && eventIsSending) || (isCompletion && eventIsCompletion)) {
      if (!objectValue || !objectStemOverlap(commitment.normalizedObligation, objectValue.noun)) continue; // object mismatch
      const commitmentRecipient = commitment.recipient;
      const eventRecipient = (event.values || []).find((v) => v.role === "recipient");
      if (commitmentRecipient && eventRecipient && eventRecipient.normalizedNoun !== commitmentRecipient.normalizedNoun) continue; // recipient mismatch
      fulfilledEvents.push(event);
    } else if (event.eventClass === "non_delivery" && (isSending || isCompletion)) {
      if (!objectValue || !objectStemOverlap(commitment.normalizedObligation, objectValue.noun)) continue;
      failureEvents.push(event);
    }
  }

  const deadlineWeekday = commitment.deadlineRaw ? WEEKDAYS[commitment.deadlineRaw.toLowerCase()] : null;
  let deadlineState = DEADLINE_UNKNOWN;
  if (fulfilledEvents.length) {
    const eventWeekday = fulfilledEvents[0].weekday;
    if (deadlineWeekday && eventWeekday && WEEKDAYS[eventWeekday]) {
      deadlineState = WEEKDAYS[eventWeekday] <= deadlineWeekday ? DEADLINE_ON_TIME : DEADLINE_LATE;
    }
  }

  if (fulfilledEvents.length && failureEvents.length) {
    // Chronology via temporal markers on the event lines.
    const strengthOf = (e) => (e.temporalSignal ? TEMPORAL_STRENGTH[e.temporalSignal] ?? TEMPORAL_STRENGTH.none : TEMPORAL_STRENGTH.none);
    const sMax = Math.max(...fulfilledEvents.map(strengthOf));
    const fMax = Math.max(...failureEvents.map(strengthOf));
    if (sMax !== fMax) {
      const current = sMax > fMax ? STATE_FULFILLED : STATE_UNFULFILLED;
      return {
        state: current,
        evaluationReason: current === STATE_FULFILLED ? "explicit_fulfillment" : "explicit_non_fulfillment",
        fulfillmentEvents: sMax > fMax ? fulfilledEvents : failureEvents,
        deadlineState,
        conflict: true
      };
    }
    return { state: STATE_CONFLICTED, evaluationReason: "conflicting_outcomes", fulfillmentEvents: [...fulfilledEvents, ...failureEvents], deadlineState };
  }
  if (fulfilledEvents.length) {
    return { state: STATE_FULFILLED, evaluationReason: "explicit_fulfillment", fulfillmentEvents: fulfilledEvents, deadlineState };
  }
  if (failureEvents.length) {
    return { state: STATE_UNFULFILLED, evaluationReason: "explicit_non_fulfillment", fulfillmentEvents: failureEvents, deadlineState };
  }
  return { state: STATE_OPEN, evaluationReason: "no_outcome_observed", fulfillmentEvents: [], deadlineState };
}

/**
 * Pure assembly: ordered artifact records + the case's fulfillment-capable
 * events -> commitments with states, history, and counts.
 */
function assembleCommitments(orderedRecords, events) {
  const commitments = new Map();
  const fulfillmentEvents = events.filter((e) =>
    e.eventClass === "sending" || e.eventClass === "completion" || e.eventClass === "non_delivery"
  );

  for (const record of orderedRecords) {
    const recordIndex = 0;
    const { commitments: extracted } = extractCommitmentsFromRecord(record, recordIndex);
    for (const c of extracted) {
      const id = commitmentId("case", c.actor.normalizedNoun, c.normalizedObligation, c.artifactId, c.occurrenceIndex);
      if (!commitments.has(id)) {
        const evaluation = evaluateFulfillment(c, fulfillmentEvents);
        commitments.set(id, {
          commitmentId: id,
          caseId: "case",
          actor: c.actor,
          obligation: c.obligation,
          normalizedObligation: c.normalizedObligation,
          recipient: c.recipient,
          deadlineRaw: c.deadlineRaw,
          deadlineResolved: null, // only weekday ordering is deterministic
          state: evaluation.state,
          evaluationReason: evaluation.evaluationReason || "unsupported_event_class",
          deadlineState: evaluation.deadlineState,
          commitmentEvidenceRefs: c.commitmentEvidenceRefs,
          fulfillmentEvidenceRefs: evaluation.fulfillmentEvents.map((e) => ({ artifactId: e.evidenceRefs[0]?.artifactId, line: e.evidenceRefs[0]?.sentence, eventId: e.eventId })),
          supportingEventIds: evaluation.fulfillmentEvents.map((e) => e.eventId),
          fulfillmentHistory: [{ stage: evaluation.state }]
        });
      }
    }
  }
  return [...commitments.values()];
}

module.exports = {
  TYPE,
  COMMITMENT_SCHEMA_VERSION,
  STATE_OPEN,
  STATE_FULFILLED,
  STATE_UNFULFILLED,
  STATE_CONFLICTED,
  STATE_UNKNOWN,
  DEADLINE_UNKNOWN,
  DEADLINE_ON_TIME,
  DEADLINE_LATE,
  commitmentId,
  extractCommitmentsFromRecord,
  evaluateFulfillment,
  assembleCommitments,
  contentHash
};
