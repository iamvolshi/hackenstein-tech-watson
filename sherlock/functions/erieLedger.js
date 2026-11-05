/**
 * SHERLOCK ERIE PROTOTYPE — Event Ledger, projections, known unknowns.
 *
 * Demonstrates one cognitive progression on canonical evidence:
 *   existence (noun ledger) -> event evidence -> partial knowledge ->
 *   known unknown -> new evidence -> resolution -> same identity, richer
 *   understanding, history preserved.
 *
 * This is a SHERLOCK prototype of ERIE/Chronos concepts, NOT Chronos.
 * Permanent implementation belongs in ERIE. Bounded, deterministic, and
 * isolated so it can be replaced wholesale later.
 *
 * CORE RULES:
 *   EVENTS ARE EVIDENCE. A relationship is a PROJECTION of current
 *   understanding derived from the Event Ledger — never canonical truth.
 *   NO EVENT WITHOUT CANONICAL EVIDENCE.
 *   PARTIAL KNOWLEDGE IS VALID: a missing value is explicit machine state
 *   (known_unknown), never null-garbage or a fabrication opportunity.
 *   RESOLUTION REQUIRES EVIDENCE: placeholders are never guessed, never
 *   filled by Gemini, never resolved by semantic plausibility.
 *   CONTRADICTION IS VALID KNOWLEDGE: incompatible evidence-backed values
 *   are preserved as an explicit conflicted state with all candidates —
 *   never a forced winner, never a discarded claim.
 *   SUPERSESSION REQUIRES ORDERING EVIDENCE: current value may change only
 *   when deterministic evidence (temporal language in the source, never
 *   ingestion order or system discovery time) establishes chronology.
 *   UNDERSTANDING MAY CHANGE. IDENTITY DOES NOT. Projection identity is
 *   stable across maturation; event documents are immutable; transition
 *   history is preserved on the projection.
 *
 * PROJECTION STATES:
 *   known_unknown — a value exists conceptually but is not established.
 *   known         — available evidence supports one current value.
 *   conflicted    — available evidence supports multiple incompatible
 *                   values and deterministic ordering does not establish
 *                   which is current.
 *   Supersession is HISTORY, not a current state: the current projection
 *   remains `known` while the previous value is recorded as superseded.
 *
 * RELATION / CARDINALITY SEMANTICS (this prototype):
 *   Single-valued relations where conflict detection is scoped:
 *     works_for (hiring/joining/employment events assert a transition to a
 *       current employer), decided, selected (a decision/selection asserts
 *       THE choice).
 *   Multi-valued by nature — never conflicted:
 *     rejected (multiple rejections coexist; a rejection is not a current
 *       state candidate).
 *   Rejected vs selected/decided are DIFFERENT relations — never false
 *   conflicts.
 *
 * TEMPORAL ORDERING SOURCE:
 *   Explicit temporal language inside the event's own evidence sentence:
 *     early   -> "first", "initially", "originally", "at first"
 *     late    -> "later", "then", "afterwards", "after that", "eventually",
 *                "subsequently", "finally", "next", "following that"
 *     current -> "now", "currently", "these days", "at present", "still"
 *   Ordering rule (deterministic, evidence-language only):
 *     current > late > (no marker) > early
 *   A unique strongest class establishes the current value (supersession).
 *   A tie at the strongest class, or any marker-free pair, leaves the
 *   projection conflicted. System discovery time is NEVER chronology.
 *
 * NO LLM anywhere in extraction, projection, contradiction detection,
 * temporal ordering, or resolution.
 */

const crypto = require("crypto");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { readProjectArtifacts } = require("./artifactReader");
const { writeBatchesBySize } = require("./firestoreBatch");
const { evaluateSourceSignals } = require("./sherlockReadiness");
const { extractNouns } = require("./nounSummary");
const { assembleTargetCognition } = require("./erieTargets");

const TYPE = "sherlock_erie_prototype";
const ERIE_SCHEMA_VERSION = 2;
const EVENT_SCHEMA_VERSION = 2;
const PROJECTION_SCHEMA_VERSION = 2;

const STATUS_NOT_STARTED = "not_started";
const STATUS_BUILDING = "building";
const STATUS_READY = "ready";
const STATUS_FAILED = "failed";

const VALUE_KNOWN = "known";
const VALUE_KNOWN_UNKNOWN = "known_unknown";
const VALUE_CONFLICTED = "conflicted";

// Temporal ordering signals detected in the event's own evidence sentence.
const TEMPORAL_EARLY = "early";
const TEMPORAL_LATE = "late";
const TEMPORAL_CURRENT = "current";
const TEMPORAL_EARLY_RE = /\b(first|initially|originally|at first)\b/i;
const TEMPORAL_LATE_RE = /\b(later|then|afterwards|after that|eventually|subsequently|finally|next|following that|soon after)\b/i;
const TEMPORAL_CURRENT_RE = /\b(now|currently|these days|at present|still|today)\b/i;
// Strongest-to-weakest: current > late > none > early.
const TEMPORAL_STRENGTH = { current: 3, late: 2, none: 1, early: 0 };

// Relation classes derived from event classes (projections, not ledgers).
const RELATION_WORKS_FOR = "works_for";
const RELATION_DECIDED = "decided";
const RELATION_SELECTED = "selected";
const RELATION_REJECTED = "rejected";

// Relations where conflict detection is scoped (single-valued prototype).
const CONFLICT_SCOPED_RELATIONS = new Set([RELATION_WORKS_FOR, RELATION_DECIDED, RELATION_SELECTED]);

const EVENT_CLASS_HIRING = "hiring";
const EVENT_CLASS_JOINING = "joining";
const EVENT_CLASS_EMPLOYMENT = "employment";
const EVENT_CLASS_DECISION = "decision";
const EVENT_CLASS_SELECTION = "selection";
const EVENT_CLASS_REJECTION = "rejection";
// Dependency-participating event classes (no relationship projections —
// they exist in the Event Ledger and participate in dependency projections).
const EVENT_CLASS_ACCEPTANCE = "acceptance";
const EVENT_CLASS_DEPARTURE = "departure";
const EVENT_CLASS_CLOSURE = "closure";
const EVENT_CLASS_OUTAGE = "outage";
const EVENT_CLASS_DELAY = "delay";
const EVENT_CLASS_SHUTDOWN = "shutdown";
const EVENT_CLASS_FORMATION = "formation";
const EVENT_CLASS_FAILURE = "failure";
// Fulfillment-capable event classes (commitment cognition): sending/delivery,
// completion, and explicit non-delivery.
const EVENT_CLASS_SENDING = "sending";
const EVENT_CLASS_COMPLETION = "completion";
const EVENT_CLASS_NON_DELIVERY = "non_delivery";

// Weekday order for deterministic deadline-performance comparison (Mon..Sun).
const WEEKDAYS = { monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6, sunday: 7 };
const WEEKDAY_RE = /\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b/i;

function weekdayIn(text) {
  const match = WEEKDAY_RE.exec(String(text || ""));
  return match ? match[1].toLowerCase() : null;
}

// Upper bounds.
const MAX_EVENTS_PER_ARTIFACT = 200;
const MAX_PARTICIPANTS = 4;
const MAX_EVIDENCE_REFS = 10;
const LOOKUP_PROJECTION_CAP = 8;

// Speaker-prefix pattern: "Alex: Okay, decided: Second Rise it is."
const SPEAKER_PREFIX_RE = /^\s*([A-Z][A-Za-z']*(?:\s+[A-Z][A-Za-z']*)?)\s*[:：]\s*/;

// Capitalized noun phrase inside a sentence (display form kept).
const CAP_PHRASE_RE = /([A-Z][A-Za-z'-]*(?:\s+[A-Z][A-Za-z'-]*){0,2})/g;

// Entity token: uppercase-initial word. Patterns are case-sensitive (no /i —
// with /i a lowercase lookahead would match uppercase too), so entity groups
// can never capture lowercase filler ("Alice was" or "Second Rise it").
const ENTITY_WORD = "[A-Z][A-Za-z'-]*";
const ENTITY_PHRASE = `${ENTITY_WORD}(?:\\s+${ENTITY_WORD}){0,2}`;

// Adverbs that may sit between the subject and the verb (evidence-language
// temporal markers, e.g. "Alice later joined Beta").
const TEMPORAL_ADVERB = "(?:later|then|afterwards|eventually|subsequently|finally|next|soon|now|currently|still|today|initially|originally|first|at first)?\\s*";

// High-precision event patterns. Precision over coverage: false negatives
// are acceptable; fabricated events are not. Keywords carry sentence-initial
// case variants where needed.
const PATTERNS = [
  {
    // "Alice was hired by Acme." / "Alice hired by Acme." / "has been hired by"
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+(?:was|were|is|has been|had been|got)?\\s*${TEMPORAL_ADVERB}?\\s*hired\\s+by\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_HIRING,
    subjectIndex: 1,
    valueRole: "employer",
    valueIndex: 2
  },
  {
    // "Alice was hired." — employer genuinely unknown; creates the known
    // unknown when evidence supports only that a hire happened.
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+(?:was|were|is|has been|had been|got)?\\s*${TEMPORAL_ADVERB}?\\s*hired\\b(?!\\s+by\\b)`),
    eventClass: EVENT_CLASS_HIRING,
    subjectIndex: 1,
    valueRole: "employer",
    valueIndex: null
  },
  {
    // "Alice joined Acme." / "Alice later joined Beta."
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+${TEMPORAL_ADVERB}?\\s*joined\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_JOINING,
    subjectIndex: 1,
    valueRole: "organization",
    valueIndex: 2
  },
  {
    // "Alice works for Acme." / "Alice now works for Beta." / "works at"
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+${TEMPORAL_ADVERB}?\\s*works\\s+(?:for|at)\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_EMPLOYMENT,
    subjectIndex: 1,
    valueRole: "employer",
    valueIndex: 2
  },
  {
    // "decided: Second Rise it is" / "Okay, decided: X it is"
    re: new RegExp(`(?:Decided|decided)\\s*[:：]?\\s*(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_DECISION,
    subjectIndex: null,
    valueRole: "choice",
    valueIndex: 1
  },
  {
    // "decided on X" / "decided to go with X"
    re: new RegExp(`(?:Decided|decided)\\s+(?:on|to go with|upon)\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_DECISION,
    subjectIndex: null,
    valueRole: "choice",
    valueIndex: 1
  },
  {
    // "Going with the Sellwood spot." / "went with the X"
    re: new RegExp(`\\b(?:Going|going|Went|went|Go|go)\\s+with\\s+the\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_SELECTION,
    subjectIndex: null,
    valueRole: "selection",
    valueIndex: 1
  },
  {
    // "selected X" / "chose X" / "picked X" / "settled on X"
    re: new RegExp(`\\b(?:Selected|selected|Chose|chose|Chosen|chosen|Picked|picked|Settled|settled)\\s+(?:the\\s+)?(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_SELECTION,
    subjectIndex: null,
    valueRole: "selection",
    valueIndex: 1
  },
  {
    // "rejected X" — requires exactly one other capitalized phrase in the
    // sentence (the rejected target); otherwise skip (precision first).
    re: new RegExp(`\\b(?:Rejected|rejected)\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_REJECTION,
    subjectIndex: null,
    valueRole: "rejected",
    valueIndex: 1
  },
  {
    // "she rejected it hard" — the pronoun target resolves deterministically
    // to the sentence's sole other capitalized phrase (Crumb Together in the
    // Bret fixture); with zero or multiple candidates the event is skipped.
    re: /\b(?:Rejected|rejected)\s+it\b/,
    eventClass: EVENT_CLASS_REJECTION,
    subjectIndex: null,
    valueRole: "rejected",
    valueIndex: null,
    pronounTarget: true
  },
  {
    // "Alice accepted the Offer." / "she accepted the Offer." — acceptance
    // event (dependency-participating). The subject may be a lowercase
    // pronoun ("she accepted the Offer").
    re: /(\b[A-Za-z][A-Za-z'-]*(?:\s+[A-Za-z][A-Za-z'-]*){0,1})\s+accepted\s+the\s+([A-Z][A-Za-z'-]*(?:\s+[A-Z][A-Za-z'-]*){0,2})/,
    eventClass: EVENT_CLASS_ACCEPTANCE,
    subjectIndex: 1,
    valueRole: "accepted",
    valueIndex: 2,
    looseSubject: true
  },
  {
    // "Alice left Acme." — departure event (dependency-participating).
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+left\\s+(${ENTITY_PHRASE})`),
    eventClass: EVENT_CLASS_DEPARTURE,
    subjectIndex: 1,
    valueRole: "departed",
    valueIndex: 2
  },
  {
    // "The Office closed." — closure event (dependency-participating).
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+closed\\b`),
    eventClass: EVENT_CLASS_CLOSURE,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "The Network outage …" — outage event (dependency-participating).
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+outage\\b`),
    eventClass: EVENT_CLASS_OUTAGE,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "The Deployment was delayed." / "the Deployment delay" — delay event.
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+(?:was|got)?\\s*(?:delay|delayed)\\b`),
    eventClass: EVENT_CLASS_DELAY,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "The Server shut down." / "the Server shutdown" — shutdown event.
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+(?:shut down|went down|shutdown)\\b`),
    eventClass: EVENT_CLASS_SHUTDOWN,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "The Storm formed." — formation event (dependency-participating).
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+formed\\b`),
    eventClass: EVENT_CLASS_FORMATION,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "The Power failed." — failure event (dependency-participating).
    re: new RegExp(`(\\b${ENTITY_PHRASE})\\s+failed\\b`),
    eventClass: EVENT_CLASS_FAILURE,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: null
  },
  {
    // "Alice sent the contract to Bob Thursday." / "Alice has now sent the
    // contract." / "delivered the report" — sending/delivery event
    // (fulfillment-capable). Subject, optional auxiliary chain, object,
    // optional recipient, optional weekday.
    re: /\b([A-Z][A-Za-z'-]*)\s+(?:(?:has|have|had|is|was|will|did)\s+)?(?:now|already|just|finally)?\s*(?:sent|delivered)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9'-]*(?:\s+(?!to\b)[A-Za-z][A-Za-z0-9'-]*){0,1})(?:\s+to\s+([A-Z][A-Za-z'-]*))?/,
    eventClass: EVENT_CLASS_SENDING,
    subjectIndex: 1,
    valueRole: "sent",
    valueIndex: 2,
    recipientIndex: 3
  },
  {
    // "Alice completed the migration." — completion event (fulfillment-capable).
    re: /\b([A-Z][A-Za-z'-]*)\s+completed\s+(?:the\s+)?([A-Za-z][A-Za-z0-9'-]*(?:\s+[A-Za-z][A-Za-z0-9'-]*){0,1})/,
    eventClass: EVENT_CLASS_COMPLETION,
    subjectIndex: 1,
    valueRole: "completed",
    valueIndex: 2
  },
  {
    // "Alice never sent the contract." / "Bob failed to complete the migration."
    // — explicit non-delivery event (fulfillment-capable, negative).
    re: /\b([A-Z][A-Za-z'-]*)\s+(?:never|didn't|did not|hasn't|has not|failed to)\s+(?:send|sent|deliver|delivered|submit|complete|completed)\b(?:\s+(?:the\s+)?([A-Za-z][A-Za-z0-9'-]*(?:\s+[A-Za-z][A-Za-z0-9'-]*){0,1}))?/,
    eventClass: EVENT_CLASS_NON_DELIVERY,
    subjectIndex: 1,
    valueRole: null,
    valueIndex: 2
  }
];

function contentHash(value) {
  return crypto.createHash("sha256").update(JSON.stringify(value)).digest("hex").slice(0, 24);
}

function nounPhrases(text) {
  const out = [];
  const seen = new Set();
  let match;
  CAP_PHRASE_RE.lastIndex = 0;
  while ((match = CAP_PHRASE_RE.exec(text)) !== null) {
    const phrase = match[1].trim().replace(/^(?:The|A|An|After|Before|Once|When)\s+/i, "");
    if (phrase.length < 2) continue;
    const normalized = phrase.toLowerCase();
    if (seen.has(normalized)) continue;
    seen.add(normalized);
    out.push({ noun: phrase, normalizedNoun: normalized });
  }
  return out;
}

// Strip leading determiners from captured entity groups: "The Office" -> "Office".
function cleanEntity(raw) {
  return String(raw || "").trim().replace(/^(?:The|A|An)\s+/i, "").trim();
}

function toSentence(text) {
  return String(text || "").trim().replace(/\s+/g, " ").slice(0, 400);
}

/**
 * Temporal ordering signal from the event's own evidence language. Returns
 * "current" | "late" | "early" | null. System discovery time is never used.
 */
function temporalSignal(sentence) {
  if (TEMPORAL_CURRENT_RE.test(sentence)) return TEMPORAL_CURRENT;
  if (TEMPORAL_LATE_RE.test(sentence)) return TEMPORAL_LATE;
  if (TEMPORAL_EARLY_RE.test(sentence)) return TEMPORAL_EARLY;
  return null;
}

/**
 * Deterministic event extraction from one evidence record. Returns events in
 * occurrence order. Every event carries evidenceRefs into canonical evidence.
 */
function extractEventsFromRecord(record, recordIndex) {
  const data = record.data || {};
  const artifactId = record.id;
  // Single content source: identical canonical content must never be scanned
  // twice (extractedContent == searchableContent would duplicate events).
  const content = data.extractedContent || data.searchableContent || data.preview || "";
  const events = [];
  if (!content.trim()) return events;

  const lines = content.split(/\r?\n/);
  let occurrenceIndex = 0;
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const sentence = toSentence(trimmed);
    for (const pattern of PATTERNS) {
      pattern.re.lastIndex = 0;
      const match = pattern.re.exec(sentence);
      if (!match) continue;

      // Case-sensitive entity guard: captured subject/value groups must begin
      // with an uppercase letter — the /i patterns must never swallow
      // lowercase filler ("Alice was hired" -> subject "Alice", never
      // "Alice was").
      const capturedGroups = [pattern.subjectIndex, pattern.recipientIndex].filter((i) => i != null)
        .filter((i) => !(pattern.looseSubject && i === pattern.subjectIndex));
      const entitiesValid = capturedGroups.every((i) => match[i] && /^[A-Z]/.test(match[i].trim()));
      if (!entitiesValid) continue;

      occurrenceIndex++;

      // Subject: explicit match group, else the speaker prefix of the line.
      let subject = null;
      const speaker = SPEAKER_PREFIX_RE.exec(sentence);
      if (pattern.subjectIndex != null && match[pattern.subjectIndex]) {
        subject = { noun: cleanEntity(match[pattern.subjectIndex]), normalizedNoun: cleanEntity(match[pattern.subjectIndex]).toLowerCase() };
      } else if (speaker) {
        subject = { noun: cleanEntity(speaker[1]), normalizedNoun: cleanEntity(speaker[1]).toLowerCase() };
      }

      const phrases = nounPhrases(sentence).filter((p) => p.normalizedNoun !== subject?.normalizedNoun);
      const value = pattern.valueIndex != null && match[pattern.valueIndex]
        ? { noun: cleanEntity(match[pattern.valueIndex]), normalizedNoun: cleanEntity(match[pattern.valueIndex]).toLowerCase(), state: VALUE_KNOWN }
        : null;
      const recipient = pattern.recipientIndex != null && match[pattern.recipientIndex]
        ? { noun: cleanEntity(match[pattern.recipientIndex]), normalizedNoun: cleanEntity(match[pattern.recipientIndex]).toLowerCase(), state: VALUE_KNOWN, role: "recipient" }
        : null;

      // Rejection precision guard: only one other capitalized phrase allowed.
      if (pattern.eventClass === EVENT_CLASS_REJECTION) {
        if (phrases.length !== 1) continue;
        if (!value && pattern.pronounTarget && phrases.length === 1) {
          // "rejected it" — the pronoun resolves to the sole other entity.
          const target = phrases[0];
          const values = [{ role: pattern.valueRole, noun: target.noun, normalizedNoun: target.normalizedNoun, state: VALUE_KNOWN }];
          events.push({
            eventId: null,
            eventClass: pattern.eventClass,
            subject,
            participants: [subject, ...phrases].filter(Boolean).slice(0, MAX_PARTICIPANTS),
            values,
            evidenceRefs: [{ artifactId, recordIndex, occurrenceIndex, sentence }],
            temporalSignal: temporalSignal(sentence),
            weekday: weekdayIn(sentence),
            recordIndex,
            occurrenceIndex
          });
        }
        if (!value) continue;
      }
      // Decision/selection without an explicit value are skipped (precision).
      if (!value && (pattern.eventClass === EVENT_CLASS_DECISION || pattern.eventClass === EVENT_CLASS_SELECTION)) {
        continue;
      }
      // Hired-without-employer: the known-unknown event (employer known to
      // exist conceptually, value not established).
      if (!value && pattern.eventClass === EVENT_CLASS_HIRING && pattern.valueIndex == null) {
        const values = [{ role: pattern.valueRole, state: VALUE_KNOWN_UNKNOWN }];
        events.push({
          eventId: null,
          eventClass: pattern.eventClass,
          subject,
          participants: [subject, ...phrases].filter(Boolean).slice(0, MAX_PARTICIPANTS),
          values,
          evidenceRefs: [{ artifactId, recordIndex, occurrenceIndex, sentence }],
            temporalSignal: temporalSignal(sentence),
            weekday: weekdayIn(sentence),
          recordIndex,
          occurrenceIndex
        });
        continue;
      }
      // Dependency-participating event classes without a value slot (closure,
      // outage, delay, shutdown, formation): the event exists with no values.
      if (!value && pattern.valueIndex == null) {
        events.push({
          eventId: null,
          eventClass: pattern.eventClass,
          subject,
          participants: [subject, ...phrases].filter(Boolean).slice(0, MAX_PARTICIPANTS),
          values: [],
          evidenceRefs: [{ artifactId, recordIndex, occurrenceIndex, sentence }],
            temporalSignal: temporalSignal(sentence),
            weekday: weekdayIn(sentence),
          recordIndex,
          occurrenceIndex
        });
        continue;
      }
      if (!value) continue;

      const values = [
          { role: pattern.valueRole, noun: value.noun, normalizedNoun: value.normalizedNoun, state: VALUE_KNOWN },
          ...(recipient ? [{ role: "recipient", noun: recipient.noun, normalizedNoun: recipient.normalizedNoun, state: VALUE_KNOWN }] : [])
        ];
      events.push({
        eventId: null,
        eventClass: pattern.eventClass,
        subject,
        participants: [subject, ...phrases].filter(Boolean).slice(0, MAX_PARTICIPANTS),
        values,
        evidenceRefs: [{ artifactId, recordIndex, occurrenceIndex, sentence }],
            temporalSignal: temporalSignal(sentence),
            weekday: weekdayIn(sentence),
        recordIndex,
        occurrenceIndex
      });
      // Multiple high-precision events per line are allowed.
    }
    if (events.length >= MAX_EVENTS_PER_ARTIFACT) break;
  }
  return events;
}

/**
 * Deterministic event identity: same canonical evidence -> same eventId.
 * Identity covers case + class + subject + values + evidence location.
 * Never timestamps, never random.
 */
function eventIdentity({ caseId, eventClass, subject, values, artifactId, occurrenceIndex }) {
  const payload = {
    caseId,
    eventClass,
    subject: subject?.normalizedNoun || null,
    values: (values || []).map((v) => ({ role: v.role, value: v.normalizedNoun || null, state: v.state })),
    artifactId,
    occurrenceIndex
  };
  return `ev_${contentHash(payload)}`;
}

function projectionIdentity(caseId, subjectNormalized, relation) {
  return `proj_${contentHash({ caseId, subject: subjectNormalized, relation })}`;
}

// Dependency relation vocabulary (smallest useful set, increasing strength).
const DEP_PRECEDES = "precedes";
const DEP_CONNECTED = "connected_to";
const DEP_CONTRIBUTES = "contributes_to";
const DEP_CAUSES = "causes";

// Causal markers: the clause AFTER the marker holds the cause (because-style)
// or the pre-marker clause holds it (caused/contributed-style).
const CAUSAL_MARKER_BECAUSE_RE = /\b(because|because of|due to)\b/i;
const CAUSAL_MARKER_DIRECT_RE = /\b(caused|resulted in|led to|prompted|triggered)\b/i;
const CAUSAL_MARKER_CONTRIBUTES_RE = /\b(contributed to|helped cause|partly because)\b/i;
// "as a result" connects the current sentence to the PREVIOUS sentence.
const CAUSAL_MARKER_RESULT_RE = /\bas a result\b/i;
// Temporal connectors: after-clause events precede main-clause events.
const TEMPORAL_CONNECTOR_AFTER_RE = /\b(after|following)\b/i;
// Explicit same-sentence connectives for connected_to (no direction).
const CONNECTED_CONNECTOR_RE = /\b(and|while|along with|during)\b/i;

function dependencyIdentity(caseId, sourceEventId, relation, targetEventId) {
  return `dep_${contentHash({ caseId, sourceEventId, relation, targetEventId })}`;
}

/**
 * Deterministic dependency extraction within one artifact (LOCAL evidence
 * regions only — never all-pairs across the corpus):
 *   1. "Y because X" / "Y due to X"   -> X causes Y (post-marker = cause)
 *   2. "X caused Y" / "X led to Y"    -> X causes Y (pre-marker = cause)
 *   3. "X contributed to Y"           -> X contributes_to Y
 *   4. "X. As a result, Y."           -> X causes Y (previous line -> current)
 *   5. "Y after X"                    -> X precedes Y (after-clause earlier)
 *   6. temporal ordering within the artifact (late/current vs none/early)
 *      -> precedes, when both events live in the same artifact
 *   7. same-sentence explicit connective (and/while/during) with exactly two
 *      events -> connected_to (direction not established)
 * Sequence is never cause: connectors establish order only unless causal
 * language is present.
 */
function extractDependenciesFromArtifact(eventsByArtifact, artifactId) {
  const events = (eventsByArtifact.get(artifactId) || []).slice();
  const dependencies = [];

  const bySentence = new Map();
  for (const event of events) {
    const sentence = event.evidenceRefs[0]?.sentence;
    if (!sentence) continue;
    if (!bySentence.has(sentence)) bySentence.set(sentence, []);
    bySentence.get(sentence).push(event);
  }
  const sentences = [...bySentence.keys()];

  const add = (sourceEvent, targetEvent, relation, basis) => {
    if (!sourceEvent || !targetEvent || sourceEvent.eventId === targetEvent.eventId) return;
    dependencies.push({
      sourceEventId: sourceEvent.eventId,
      targetEventId: targetEvent.eventId,
      relation,
      evidenceRefs: [{ artifactId, sentence: sourceEvent.evidenceRefs[0].sentence }],
      ...basis
    });
  };

  // An event belongs to a clause when its own noun identities appear there.
  // Resolution is artifact-local (never corpus-wide): a causal sentence may
  // reference an event established in a neighboring line of the same
  // artifact ("The Storm formed." + "The Storm caused ...").
  const eventsByNoun = new Map();
  for (const event of events) {
    const nouns = [event.subject?.noun, ...(event.values || []).map((v) => v.noun)].filter(Boolean);
    for (const noun of nouns) {
      if (!eventsByNoun.has(noun)) eventsByNoun.set(noun, []);
      eventsByNoun.get(noun).push(event);
    }
  }
  const inClause = (clause) => {
    const found = new Map();
    for (const [noun, candidates] of eventsByNoun) {
      if (!clause.includes(noun)) continue;
      for (const event of candidates) found.set(event.eventId, event);
    }
    return [...found.values()];
  };

  for (const sentence of sentences) {
    const sentenceEvents = bySentence.get(sentence);

    if (CAUSAL_MARKER_BECAUSE_RE.test(sentence)) {
      // "Y because X": post-marker segment events are the causes.
      const split = sentence.split(/\b(because|because of|due to)\b/i);
      const post = split.slice(2).join(" ");
      const pre = split.slice(0, 2).join(" ");
      const postEvents = inClause(post);
      const preEvents = inClause(pre);
      for (const cause of postEvents) {
        for (const effect of preEvents) {
          add(cause, effect, DEP_CAUSES, { causalBasis: { type: "explicit_phrase", normalizedMarker: "because" } });
        }
      }
    } else if (CAUSAL_MARKER_DIRECT_RE.test(sentence)) {
      const marker = (sentence.match(CAUSAL_MARKER_DIRECT_RE) || [])[0].toLowerCase();
      const split = sentence.split(/\b(?:caused|resulted in|led to|prompted|triggered)\b/i);
      const pre = split[0];
      const post = split.slice(1).join(" ");
      const preEvents = inClause(pre);
      const postEvents = inClause(post);
      for (const cause of preEvents) {
        for (const effect of postEvents) {
          add(cause, effect, DEP_CAUSES, { causalBasis: { type: "explicit_phrase", normalizedMarker: marker } });
        }
      }
    } else if (CAUSAL_MARKER_CONTRIBUTES_RE.test(sentence)) {
      const split = sentence.split(/\b(contributed to|helped cause|partly because)\b/i);
      const pre = split[0];
      const post = split.slice(1).join(" ");
      const preEvents = inClause(pre);
      const postEvents = inClause(post);
      for (const source of preEvents) {
        for (const target of postEvents) {
          add(source, target, DEP_CONTRIBUTES, { causalBasis: { type: "explicit_phrase", normalizedMarker: "contributed to" } });
        }
      }
    } else if (TEMPORAL_CONNECTOR_AFTER_RE.test(sentence) && sentenceEvents.length === 2) {
      // "Y after X": the after-clause event is earlier.
      const split = sentence.split(/\b(after|following)\b/i);
      const afterClause = split.slice(1).join(" ");
      const mainClause = split[0];
      const afterEvents = inClause(afterClause);
      const mainEvents = inClause(mainClause);
      for (const earlier of afterEvents) {
        for (const later of mainEvents) {
          add(earlier, later, DEP_PRECEDES, { temporalBasis: { type: "explicit_phrase", normalizedMarker: "after" } });
        }
      }
    } else if (CONNECTED_CONNECTOR_RE.test(sentence) && sentenceEvents.length === 2 && !CAUSAL_MARKER_BECAUSE_RE.test(sentence) && !CAUSAL_MARKER_DIRECT_RE.test(sentence) && !CAUSAL_MARKER_CONTRIBUTES_RE.test(sentence) && !TEMPORAL_CONNECTOR_AFTER_RE.test(sentence)) {
      // Explicit connective, no causal/temporal language, exactly two events:
      // connected_to — the sentence connects them; direction is not established.
      add(sentenceEvents[0], sentenceEvents[1], DEP_CONNECTED, { temporalBasis: { type: "explicit_connective", normalizedMarker: "and" } });
    }

    // "X. As a result, Y." — previous sentence's events cause this sentence's.
    if (CAUSAL_MARKER_RESULT_RE.test(sentence)) {
      const idx = sentences.indexOf(sentence);
      const prevSentence = idx > 0 ? sentences[idx - 1] : null;
      const prevEvents = prevSentence ? inClause(prevSentence) : [];
      for (const cause of prevEvents) {
        for (const effect of sentenceEvents) {
          add(cause, effect, DEP_CAUSES, { causalBasis: { type: "explicit_phrase", normalizedMarker: "as a result" } });
        }
      }
    }
  }

  // Temporal ordering within the artifact (legitimate chronology only):
  // events with late/current temporal language succeed events with none/early.
  const sorted = [...events].sort((a, b) => a.recordIndex - b.recordIndex || a.occurrenceIndex - b.occurrenceIndex);
  const strengthOf = (event) => {
    const signal = event.temporalSignal;
    return signal ? TEMPORAL_STRENGTH[signal] ?? TEMPORAL_STRENGTH.none : TEMPORAL_STRENGTH.none;
  };
  for (let i = 0; i < sorted.length; i++) {
    for (let j = i + 1; j < sorted.length; j++) {
      const a = sorted[i];
      const b = sorted[j];
      const sa = strengthOf(a);
      const sb = strengthOf(b);
      if (sa === sb) continue;
      const later = sb > sa ? b : a;
      const earlier = sb > sa ? a : b;
      const already = dependencies.some((d) =>
        d.sourceEventId === earlier.eventId && d.targetEventId === later.eventId && d.relation === DEP_PRECEDES
      );
      if (already) continue;
      add(earlier, later, DEP_PRECEDES, {
        temporalBasis: { type: "temporal_language", normalizedMarker: later.temporalSignal || "late" }
      });
    }
  }
  return dependencies;
}

function relationForEvent(eventClass) {
  switch (eventClass) {
    case EVENT_CLASS_HIRING:
    case EVENT_CLASS_JOINING:
    case EVENT_CLASS_EMPLOYMENT:
      return RELATION_WORKS_FOR;
    case EVENT_CLASS_DECISION:
      return RELATION_DECIDED;
    case EVENT_CLASS_SELECTION:
      return RELATION_SELECTED;
    case EVENT_CLASS_REJECTION:
      return RELATION_REJECTED;
    default:
      return null;
  }
}

function stateRef(db, uid, projectId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("state").doc("erieLedger");
}

function eventRef(db, uid, projectId, eventId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieEvents").doc(eventId);
}

function projectionRef(db, uid, projectId, projectionId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieProjections").doc(projectionId);
}

function dependencyRef(db, uid, projectId, dependencyId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieEventDependencies").doc(dependencyId);
}

function targetRef(db, uid, projectId, targetIdValue) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieTargets").doc(targetIdValue);
}

function commitmentRef(db, uid, projectId, commitmentIdValue) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieCommitments").doc(commitmentIdValue);
}

function criterionRef(db, uid, projectId, criterionIdValue) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieCriteria").doc(criterionIdValue);
}

/**
 * Pure projection assembly over ordered events (deterministic discovery
 * order: recordIndex, occurrenceIndex). Per projection:
 *   - known-unknown events create explicit known_unknown state
 *   - distinct KNOWN values are collected per (subject, relation)
 *   - repeated evidence for the SAME value never creates conflict
 *   - conflict detection is scoped to single-valued relations
 *   - ordering evidence (temporal language in the event sentence) can
 *     establish supersession; a unique strongest class wins
 *   - no ordering evidence -> conflicted with all candidates preserved
 *   - every state transition is recorded in resolutionHistory with the
 *     events that caused it; event docs are never mutated
 *
 * Events must be passed in deterministic discovery order for rebuild
 * reproducibility.
 */
function assembleProjections(events) {
  const projections = new Map(); // projectionId -> working projection
  const ordered = [...events].sort((a, b) =>
    (a.recordIndex - b.recordIndex) || (a.occurrenceIndex - b.occurrenceIndex)
  );

  for (const event of ordered) {
    const relation = relationForEvent(event.eventClass);
    if (!relation || !event.subject) continue;
    const projectionId = projectionIdentity(event.caseId, event.subject.normalizedNoun, relation);
    let projection = projections.get(projectionId);
    if (!projection) {
      projection = {
        projectionId,
        caseId: event.caseId,
        subject: event.subject,
        relation,
        object: { state: VALUE_KNOWN_UNKNOWN },
        supportingEventIds: [],
        resolutionHistory: [],
        // value -> { noun, normalizedNoun, eventIds: [], signals: [] }
        values: new Map(),
        unknownEventIds: [],
        events: [],
        recordIndex: event.recordIndex,
        occurrenceIndex: event.occurrenceIndex
      };
      projections.set(projectionId, projection);
    }
    projection.supportingEventIds.push(event.eventId);
    projection.events.push(event);
    projection.recordIndex = Math.min(projection.recordIndex, event.recordIndex);
    projection.occurrenceIndex = Math.min(projection.occurrenceIndex, event.occurrenceIndex);

    const knownValue = event.values.find((v) => v.state === VALUE_KNOWN && v.noun);
    if (knownValue) {
      let entry = projection.values.get(knownValue.normalizedNoun);
      if (!entry) {
        entry = { noun: knownValue.noun, normalizedNoun: knownValue.normalizedNoun, eventIds: [], signals: [] };
        projection.values.set(knownValue.normalizedNoun, entry);
      }
      entry.eventIds.push(event.eventId);
      if (event.temporalSignal) entry.signals.push(event.temporalSignal);
    } else if (event.values.some((v) => v.state === VALUE_KNOWN_UNKNOWN)) {
      projection.unknownEventIds.push(event.eventId);
    }
  }

  for (const projection of projections.values()) {
    finalizeProjection(projection);
  }
  return [...projections.values()];
}

/**
 * Deterministic finalization of one projection: current state + history.
 * The ordering decision is evaluated INCREMENTALLY over discovery order, so
 * an intermediate conflict (two incomparable values) is recorded in history
 * even when later ordering evidence resolves it.
 */
function finalizeProjection(projection) {
  const relation = projection.relation;
  const conflictScoped = CONFLICT_SCOPED_RELATIONS.has(relation);
  const knownEntries = [...projection.values.values()];

  // History: explicit known unknown stage when evidence established only
  // that a value exists.
  if (projection.unknownEventIds.length) {
    projection.resolutionHistory.push({
      stage: "known_unknown",
      sourceEventId: projection.unknownEventIds[0],
      role: "value"
    });
  }

  if (!conflictScoped || knownEntries.length === 0) {
    if (knownEntries.length === 1) {
      // Unscoped (rejected) or single value: plain known state.
      const entry = knownEntries[0];
      projection.object = { state: VALUE_KNOWN, noun: entry.noun, normalizedNoun: entry.normalizedNoun };
      if (!projection.resolutionHistory.some((h) => h.stage === "resolved")) {
        projection.resolutionHistory.push({
          stage: "resolved",
          resolvingEventId: entry.eventIds[0],
          resolvedValue: entry.normalizedNoun,
          resolvedDisplay: entry.noun
        });
      }
    } else if (knownEntries.length > 1) {
      // Unscoped relation with multiple values (e.g. rejections): multi-
      // valued by nature — not a conflict, not a single current value.
      projection.object = { state: VALUE_KNOWN, multiValued: true, values: knownEntries.map((e) => ({ noun: e.noun, normalizedNoun: e.normalizedNoun, supportingEventIds: e.eventIds })) };
      for (const entry of knownEntries) {
        if (!projection.resolutionHistory.some((h) => h.stage === "resolved" && h.resolvedValue === entry.normalizedNoun)) {
          projection.resolutionHistory.push({
            stage: "resolved",
            resolvingEventId: entry.eventIds[0],
            resolvedValue: entry.normalizedNoun,
            resolvedDisplay: entry.noun
          });
        }
      }
    }
    return;
  }

  const strongest = (entry) => {
    let best = TEMPORAL_STRENGTH.none;
    for (const signal of entry.signals) {
      best = Math.max(best, TEMPORAL_STRENGTH[signal] ?? TEMPORAL_STRENGTH.none);
    }
    return best;
  };
  const winnerOf = (valueMap) => {
    const ranked = [...valueMap.values()]
      .map((entry) => ({ entry, strength: strongest(entry) }))
      .sort((a, b) => b.strength - a.strength || (a.entry.normalizedNoun < b.entry.normalizedNoun ? -1 : 1));
    if (ranked.length === 0) return { winner: null, ranked };
    const uniqueTop = ranked.filter((r) => r.strength === ranked[0].strength).length === 1;
    return { winner: uniqueTop ? ranked[0].entry : null, ranked };
  };

  // Incremental evaluation over discovery order: every transition caused by
  // an event is recorded exactly once; the final object reflects the last
  // state.
  let currentKnown = null;
  let conflictedRecorded = false;
  let lastTransitionKnown = null;
  const valueMap = new Map();

  for (const event of projection.events) {
    const knownValue = event.values.find((v) => v.state === VALUE_KNOWN && v.noun);
    if (!knownValue) continue;
    let entry = valueMap.get(knownValue.normalizedNoun);
    if (!entry) {
      entry = { noun: knownValue.noun, normalizedNoun: knownValue.normalizedNoun, eventIds: [], signals: [] };
      valueMap.set(knownValue.normalizedNoun, entry);
    }
    entry.eventIds.push(event.eventId);
    if (event.temporalSignal) entry.signals.push(event.temporalSignal);

    if (valueMap.size === 1) {
      if (!currentKnown) {
        currentKnown = entry;
        projection.resolutionHistory.push({
          stage: "resolved",
          resolvingEventId: entry.eventIds[0],
          resolvedValue: entry.normalizedNoun,
          resolvedDisplay: entry.noun
        });
        lastTransitionKnown = entry.normalizedNoun;
      }
      continue;
    }

    const { winner } = winnerOf(valueMap);
    if (winner) {
      if (winner.normalizedNoun !== lastTransitionKnown) {
        // SUPERSESSION: ordering evidence establishes a new current value.
        for (const old of valueMap.values()) {
          if (old.normalizedNoun === winner.normalizedNoun) continue;
          const signalLabel = winner.signals.includes(TEMPORAL_CURRENT) ? TEMPORAL_CURRENT : winner.signals.includes(TEMPORAL_LATE) ? TEMPORAL_LATE : TEMPORAL_EARLY;
          projection.resolutionHistory.push({
            stage: "superseded",
            previousValue: old.normalizedNoun,
            previousDisplay: old.noun,
            supersededBy: winner.normalizedNoun,
            supersededByDisplay: winner.noun,
            earlierEventId: old.eventIds[0],
            laterEventId: winner.eventIds[0],
            orderingSource: `temporal_language:${signalLabel}`
          });
        }
        if (conflictedRecorded) {
          projection.resolutionHistory.push({
            stage: "resolved_from_conflict",
            resolvingEventId: winner.eventIds[0],
            resolvedValue: winner.normalizedNoun,
            resolvedDisplay: winner.noun
          });
        }
        currentKnown = winner;
        lastTransitionKnown = winner.normalizedNoun;
      }
    } else {
      // CONFLICT: no deterministic winner among the current candidates.
      if (!conflictedRecorded) {
        conflictedRecorded = true;
        const { ranked } = winnerOf(valueMap);
        projection.resolutionHistory.push({
          stage: "conflicted",
          candidates: ranked.map((r) => r.entry.normalizedNoun),
          eventIds: ranked.flatMap((r) => r.entry.eventIds)
        });
      }
      currentKnown = null;
      lastTransitionKnown = null;
    }
  }

  const { winner, ranked } = winnerOf(valueMap);
  if (winner) {
    projection.object = { state: VALUE_KNOWN, noun: winner.noun, normalizedNoun: winner.normalizedNoun };
  } else if (valueMap.size > 1) {
    projection.object = {
      state: VALUE_CONFLICTED,
      candidates: ranked.map((r) => ({
        noun: r.entry.noun,
        normalizedNoun: r.entry.normalizedNoun,
        supportingEventIds: r.entry.eventIds
      }))
    };
  } else if (valueMap.size === 1) {
    const entry = [...valueMap.values()][0];
    projection.object = { state: VALUE_KNOWN, noun: entry.noun, normalizedNoun: entry.normalizedNoun };
  }
}

/**
 * Deterministic rebuild of the ERIE ledger from canonical evidence.
 * Idempotent: same evidence -> same event ids, same projection ids, same
 * resolved/unresolved state. Stale documents removed. Never fabricates.
 */
async function buildErieLedger({ db = getFirestore(), uid, projectId, caseId = null, signalStatuses = null }) {
  if (!uid || !projectId) {
    throw Object.assign(new Error("A project is required."), { code: "INVALID_PROJECT" });
  }
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const logger = require("firebase-functions").logger;

  let readiness;
  if (signalStatuses) {
    readiness = evaluateSourceSignals(signalStatuses);
  } else {
    const snapshot = await projectBase.collection("sourceSignals").limit(50).get().catch(() => null);
    readiness = evaluateSourceSignals((snapshot?.docs || []).map((doc) => ({ id: doc.id, ...doc.data() })));
  }
  if (!readiness.ready) {
    return { started: false, skipped: "not_ready", state: readiness.state };
  }

  const existing = await stateRef(db, uid, projectId).get().catch(() => null);
  const stateData = existing?.exists ? existing.data() : null;
  const buildingSince = stateData?.status === STATUS_BUILDING && stateData?.updatedAt
    ? (typeof stateData.updatedAt.toMillis === "function" ? stateData.updatedAt.toMillis() : 0)
    : 0;
  // Lease is active only for PAST timestamps within the window: a stale or
  // future-clock "building" marker must never block a rebuild forever.
  const leaseAge = buildingSince ? Date.now() - buildingSince : null;
  if (leaseAge != null && leaseAge > 0 && leaseAge < 120000) {
    return { started: false, skipped: "already_building", state: STATUS_BUILDING };
  }

  const startedAt = Date.now();
  await stateRef(db, uid, projectId).set({
    type: TYPE,
    status: STATUS_BUILDING,
    userId: uid,
    projectId,
    caseId: caseId || null,
    schemaVersion: ERIE_SCHEMA_VERSION,
    startedAt: new Date(),
    updatedAt: new Date()
  }, { merge: true });

  try {
    const artifactRecords = await readProjectArtifacts(projectBase);
    // Deterministic processing order: rebuilds must not reshuffle events.
    const orderedRecords = [...artifactRecords].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));

    const events = [];
    let nounsReferenced = new Set();
    orderedRecords.forEach((record, recordIndex) => {
      const extracted = extractEventsFromRecord(record, recordIndex);
      for (const event of extracted) {
        event.caseId = caseId || projectId;
        event.eventId = eventIdentity({
          caseId: event.caseId,
          eventClass: event.eventClass,
          subject: event.subject,
          values: event.values,
          artifactId: event.evidenceRefs[0]?.artifactId,
          occurrenceIndex: event.occurrenceIndex
        });
        for (const participant of event.participants || []) {
          if (participant?.normalizedNoun) nounsReferenced.add(participant.normalizedNoun);
        }
        for (const value of event.values || []) {
          if (value?.normalizedNoun) nounsReferenced.add(value.normalizedNoun);
        }
        events.push(event);
      }
    });

    logger.info("ERIE_EVENT_BUILD_STARTED", {
      caseId: caseId || null,
      projectId,
      evidenceRecordCount: orderedRecords.length,
      discoveredEvents: events.length
    });

    const projections = assembleProjections(events);
    const knownUnknowns = projections.filter((p) => p.object.state === VALUE_KNOWN_UNKNOWN);
    const known = projections.filter((p) => p.object.state === VALUE_KNOWN);
    const conflicted = projections.filter((p) => p.object.state === VALUE_CONFLICTED);
    const supersessions = projections.reduce((sum, p) => sum + p.resolutionHistory.filter((h) => h.stage === "superseded").length, 0);
    const conflictResolutions = projections.reduce((sum, p) => sum + p.resolutionHistory.filter((h) => h.stage === "resolved_from_conflict").length, 0);

    if (conflicted.length) {
      logger.info("ERIE_CONFLICT_DETECTED", {
        caseId: caseId || null,
        projectId,
        conflictedProjectionCount: conflicted.length,
        projectionIds: conflicted.map((p) => p.projectionId)
      });
      logger.info("ERIE_CONFLICT_PRESERVED", {
        caseId: caseId || null,
        projectId,
        projectionIds: conflicted.map((p) => p.projectionId),
        candidateCounts: conflicted.map((p) => p.object.candidates?.length || 0)
      });
    }
    if (supersessions) {
      logger.info("ERIE_SUPERSESSION_ESTABLISHED", {
        caseId: caseId || null,
        projectId,
        supersessionCount: supersessions
      });
    }
    if (conflictResolutions) {
      logger.info("ERIE_CONFLICT_RESOLVED", {
        caseId: caseId || null,
        projectId,
        conflictResolutionCount: conflictResolutions
      });
    }

    // Dependency projections: local, evidence-backed event connections.
    logger.info("ERIE_DEPENDENCY_BUILD_STARTED", { caseId: caseId || null, projectId, eventCount: events.length });
    const eventsByArtifact = new Map();
    for (const event of events) {
      const artifactId = event.evidenceRefs[0]?.artifactId;
      if (!artifactId) continue;
      if (!eventsByArtifact.has(artifactId)) eventsByArtifact.set(artifactId, []);
      eventsByArtifact.get(artifactId).push(event);
    }
    const dependencies = [];
    for (const artifactId of eventsByArtifact.keys()) {
      dependencies.push(...extractDependenciesFromArtifact(eventsByArtifact, artifactId));
    }
    // Deterministic dependency identity + dedupe (same events+relation -> one).
    const seenDeps = new Set();
    const finalDependencies = [];
    for (const dep of dependencies) {
      dep.caseId = caseId || projectId;
      dep.dependencyId = dependencyIdentity(dep.caseId, dep.sourceEventId, dep.relation, dep.targetEventId);
      if (seenDeps.has(dep.dependencyId)) continue;
      seenDeps.add(dep.dependencyId);
      finalDependencies.push(dep);
    }
    const temporalOnly = finalDependencies.filter((d) => d.relation === DEP_PRECEDES);
    const connected = finalDependencies.filter((d) => d.relation === DEP_CONNECTED);
    const contributes = finalDependencies.filter((d) => d.relation === DEP_CONTRIBUTES);
    const causes = finalDependencies.filter((d) => d.relation === DEP_CAUSES);
    const participatingEvents = new Set(finalDependencies.flatMap((d) => [d.sourceEventId, d.targetEventId]));
    // Causal chains available: events reachable through >= 2 consecutive
    // causes edges (deterministic, bounded by the dependency set).
    const incoming = new Map();
    for (const dep of causes) {
      if (!incoming.has(dep.targetEventId)) incoming.set(dep.targetEventId, []);
      incoming.get(dep.targetEventId).push(dep.sourceEventId);
    }
    let causalChainsAvailable = 0;
    for (const [target, sources] of incoming) {
      if (sources.some((s) => incoming.has(s))) causalChainsAvailable++;
    }
    for (const dep of finalDependencies) {
      if (dep.relation === DEP_CAUSES || dep.relation === DEP_CONTRIBUTES) {
        logger.info("ERIE_CAUSAL_DEPENDENCY_DISCOVERED", {
          caseId: caseId || null,
          projectId,
          dependencyId: dep.dependencyId,
          sourceEventId: dep.sourceEventId,
          targetEventId: dep.targetEventId,
          relation: dep.relation,
          evidenceRefCount: 1,
          extractionBasis: dep.causalBasis?.type || "temporal_language"
        });
      } else {
        logger.info("ERIE_TEMPORAL_DEPENDENCY_DISCOVERED", {
          caseId: caseId || null,
          projectId,
          dependencyId: dep.dependencyId,
          sourceEventId: dep.sourceEventId,
          targetEventId: dep.targetEventId,
          relation: dep.relation,
          evidenceRefCount: 1,
          extractionBasis: dep.temporalBasis?.type || "temporal_language"
        });
      }
    }

    // Stale cleanup + write plan.
    const existingEventsSnap = await projectBase.collection("erieEvents").get().catch(() => null);
    const existingProjectionsSnap = await projectBase.collection("erieProjections").get().catch(() => null);
    const existingEventIds = new Set((existingEventsSnap?.docs || []).map((d) => d.id));
    const existingProjectionIds = new Set((existingProjectionsSnap?.docs || []).map((d) => d.id));

    const operations = [];
    let firestoreWriteCount = 0;
    const now = new Date();
    const queueSet = (ref, data) => { operations.push({ type: "set", ref, data }); firestoreWriteCount++; };
    const queueDelete = (ref) => { operations.push({ type: "delete", ref }); firestoreWriteCount++; };

    const eventIds = new Set();
    for (const event of events) {
      eventIds.add(event.eventId);
      const docData = {
        type: TYPE,
        eventId: event.eventId,
        eventClass: event.eventClass,
        subject: event.subject || null,
        participants: (event.participants || []).slice(0, MAX_PARTICIPANTS),
        values: event.values.map((v) => ({
          role: v.role,
          ...(v.noun ? { noun: v.noun, normalizedNoun: v.normalizedNoun } : {}),
          state: v.state
        })),
        temporalSignal: event.temporalSignal || null,
        weekday: event.weekday || null,
        evidenceRefs: event.evidenceRefs.slice(0, MAX_EVIDENCE_REFS).map((ref) => ({
          artifactId: ref.artifactId,
          recordIndex: ref.recordIndex,
          occurrenceIndex: ref.occurrenceIndex,
          sentence: ref.sentence
        })),
        caseId: caseId || null,
        projectId,
        schemaVersion: EVENT_SCHEMA_VERSION,
        createdAt: now
      };
      queueSet(eventRef(db, uid, projectId, event.eventId), docData);
    }

    const projectionIds = new Set();
    for (const projection of projections) {
      projectionIds.add(projection.projectionId);
      const docData = {
        type: TYPE,
        projectionId: projection.projectionId,
        caseId: caseId || null,
        projectId,
        subject: projection.subject,
        relation: projection.relation,
        object: projection.object,
        supportingEventIds: projection.supportingEventIds,
        resolutionHistory: projection.resolutionHistory,
        schemaVersion: PROJECTION_SCHEMA_VERSION,
        updatedAt: now
      };
      queueSet(projectionRef(db, uid, projectId, projection.projectionId), docData);
    }
    for (const id of existingEventIds) {
      if (!eventIds.has(id)) queueDelete(eventRef(db, uid, projectId, id));
    }
    for (const id of existingProjectionIds) {
      if (!projectionIds.has(id)) queueDelete(projectionRef(db, uid, projectId, id));
    }

    // Dependency projections: write + stale removal.
    const existingDepsSnap = await projectBase.collection("erieEventDependencies").get().catch(() => null);
    const existingDepIds = new Set((existingDepsSnap?.docs || []).map((d) => d.id));
    const dependencyIds = new Set();
    for (const dep of finalDependencies) {
      dependencyIds.add(dep.dependencyId);
      const docData = {
        type: TYPE,
        dependencyId: dep.dependencyId,
        caseId: caseId || null,
        projectId,
        sourceEventId: dep.sourceEventId,
        targetEventId: dep.targetEventId,
        relation: dep.relation,
        evidenceRefs: dep.evidenceRefs.slice(0, MAX_EVIDENCE_REFS).map((ref) => ({ artifactId: ref.artifactId, sentence: ref.sentence })),
        temporalBasis: dep.temporalBasis || null,
        causalBasis: dep.causalBasis || null,
        schemaVersion: EVENT_SCHEMA_VERSION,
        createdAt: now
      };
      queueSet(dependencyRef(db, uid, projectId, dep.dependencyId), docData);
    }
    for (const id of existingDepIds) {
      if (!dependencyIds.has(id)) queueDelete(dependencyRef(db, uid, projectId, id));
    }

    // Target + criteria cognition: deterministic projections over canonical
    // evidence (no Target/Criteria ledgers — projections only).
    const { targets: targetCognition, criteria: criterionCognition } = assembleTargetCognition(orderedRecords);
    const existingTargetsSnap = await projectBase.collection("erieTargets").get().catch(() => null);
    const existingCriteriaSnap = await projectBase.collection("erieCriteria").get().catch(() => null);
    const existingTargetIds = new Set((existingTargetsSnap?.docs || []).map((d) => d.id));
    const existingCriterionIds = new Set((existingCriteriaSnap?.docs || []).map((d) => d.id));
    const targetIdSet = new Set();
    const criterionIdSet = new Set();

    for (const target of targetCognition) {
      targetIdSet.add(target.targetId);
      queueSet(targetRef(db, uid, projectId, target.targetId), {
        type: TYPE,
        targetId: target.targetId,
        caseId: caseId || null,
        projectId,
        target: target.target,
        normalizedTarget: target.normalizedTarget,
        evidenceRefs: target.evidenceRefs,
        criterionIds: target.criterionIds,
        satisfactionState: target.satisfactionState,
        satisfactionHistory: target.satisfactionHistory,
        criteriaCompleteness: target.criteriaCompleteness,
        schemaVersion: 1,
        updatedAt: now
      });
    }
    for (const id of existingTargetIds) {
      if (!targetIdSet.has(id)) queueDelete(targetRef(db, uid, projectId, id));
    }
    for (const criterion of criterionCognition) {
      criterionIdSet.add(criterion.criterionId);
      queueSet(criterionRef(db, uid, projectId, criterion.criterionId), {
        type: TYPE,
        criterionId: criterion.criterionId,
        targetId: criterion.targetId,
        caseId: caseId || null,
        projectId,
        criterion: criterion.criterion,
        normalizedCriterion: criterion.normalizedCriterion,
        requirementStrength: criterion.requirementStrength,
        numeric: criterion.numeric || null,
        criterionEvidenceRefs: criterion.criterionEvidenceRefs,
        state: criterion.state,
        satisfactionEvidenceRefs: criterion.satisfactionEvidenceRefs,
        satisfactionHistory: criterion.satisfactionHistory,
        schemaVersion: 1,
        updatedAt: now
      });
    }
    for (const id of existingCriterionIds) {
      if (!criterionIdSet.has(id)) queueDelete(criterionRef(db, uid, projectId, id));
    }

    const targetCounts = {
      targets: targetCognition.length,
      targetsUnknown: targetCognition.filter((t) => t.satisfactionState === "unknown").length,
      targetsPartial: targetCognition.filter((t) => t.satisfactionState === "partial").length,
      targetsSatisfied: targetCognition.filter((t) => t.satisfactionState === "satisfied").length,
      targetsUnsatisfied: targetCognition.filter((t) => t.satisfactionState === "unsatisfied").length,
      targetsConflicted: targetCognition.filter((t) => t.satisfactionState === "conflicted").length
    };
    const criterionCounts = {
      criteria: criterionCognition.length,
      criteriaRequired: criterionCognition.filter((c) => c.requirementStrength === "required").length,
      criteriaOptional: criterionCognition.filter((c) => c.requirementStrength === "optional").length,
      criteriaUnknown: criterionCognition.filter((c) => c.state === "unknown").length,
      criteriaSatisfied: criterionCognition.filter((c) => c.state === "satisfied").length,
      criteriaUnsatisfied: criterionCognition.filter((c) => c.state === "unsatisfied").length,
      criteriaConflicted: criterionCognition.filter((c) => c.state === "conflicted").length
    };
    for (const target of targetCognition) {
      logger.info("ERIE_TARGET_DISCOVERED", { caseId: caseId || null, projectId, targetId: target.targetId, target: target.normalizedTarget, state: target.satisfactionState });
    }
    for (const criterion of criterionCognition) {
      logger.info("ERIE_CRITERION_DISCOVERED", { caseId: caseId || null, projectId, criterionId: criterion.criterionId, targetId: criterion.targetId, criterion: criterion.normalizedCriterion, state: criterion.state, strength: criterion.requirementStrength });
    }
    logger.info("ERIE_TARGET_BUILD_COMPLETE", { caseId: caseId || null, projectId, ...targetCounts, ...criterionCounts });

    // Commitment cognition: deterministic projections over canonical evidence
    // and fulfillment-capable events (no Commitment Ledger).
    const { assembleCommitments } = require("./erieCommitments");
    const commitmentCognition = assembleCommitments(orderedRecords, events);
    const existingCommitmentsSnap = await projectBase.collection("erieCommitments").get().catch(() => null);
    const existingCommitmentIds = new Set((existingCommitmentsSnap?.docs || []).map((d) => d.id));
    const commitmentIdSet = new Set();
    for (const commitment of commitmentCognition) {
      commitmentIdSet.add(commitment.commitmentId);
      queueSet(commitmentRef(db, uid, projectId, commitment.commitmentId), {
        type: TYPE,
        commitmentId: commitment.commitmentId,
        caseId: caseId || null,
        projectId,
        actor: commitment.actor,
        obligation: commitment.obligation,
        normalizedObligation: commitment.normalizedObligation,
        recipient: commitment.recipient || null,
        deadlineRaw: commitment.deadlineRaw || null,
        deadlineResolved: commitment.deadlineResolved || null,
        state: commitment.state,
        evaluationReason: commitment.evaluationReason || null,
        deadlineState: commitment.deadlineState,
        commitmentEvidenceRefs: commitment.commitmentEvidenceRefs,
        fulfillmentEvidenceRefs: commitment.fulfillmentEvidenceRefs,
        supportingEventIds: commitment.supportingEventIds,
        fulfillmentHistory: commitment.fulfillmentHistory,
        schemaVersion: 1,
        updatedAt: now
      });
    }
    for (const id of existingCommitmentIds) {
      if (!commitmentIdSet.has(id)) queueDelete(commitmentRef(db, uid, projectId, id));
    }
    const commitmentCounts = {
      commitments: commitmentCognition.length,
      commitmentsOpen: commitmentCognition.filter((c) => c.state === "open").length,
      commitmentsFulfilled: commitmentCognition.filter((c) => c.state === "fulfilled").length,
      commitmentsUnfulfilled: commitmentCognition.filter((c) => c.state === "unfulfilled").length,
      commitmentsConflicted: commitmentCognition.filter((c) => c.state === "conflicted").length,
      commitmentsUnknown: commitmentCognition.filter((c) => c.state === "unknown").length,
      commitmentsWithRecipient: commitmentCognition.filter((c) => c.recipient).length,
      commitmentsWithDeadline: commitmentCognition.filter((c) => c.deadlineRaw).length,
      commitmentsWithResolvedDeadline: commitmentCognition.filter((c) => c.deadlineResolved).length,
      commitmentsFulfilledOnTime: commitmentCognition.filter((c) => c.deadlineState === "on_time").length,
      commitmentsFulfilledLate: commitmentCognition.filter((c) => c.deadlineState === "late").length
    };
    for (const commitment of commitmentCognition) {
      logger.info("ERIE_COMMITMENT_DISCOVERED", {
        caseId: caseId || null,
        projectId,
        commitmentId: commitment.commitmentId,
        actor: commitment.actor?.noun || null,
        state: commitment.state,
        deadlineKnown: Boolean(commitment.deadlineRaw),
        fulfillmentEventCount: commitment.supportingEventIds.length
      });
    }
    logger.info("ERIE_COMMITMENT_BUILD_COMPLETE", { caseId: caseId || null, projectId, ...commitmentCounts });

    let loggedBatches = 0;
    const writeStats = await writeBatchesBySize(db, operations, {
      onBatch: (progress) => {
        loggedBatches = progress.batchCount;
      }
    });

    const completedAt = new Date();
    await stateRef(db, uid, projectId).set({
      status: STATUS_READY,
      evidenceRecordsScanned: orderedRecords.length,
      nounsReferenced: nounsReferenced.size,
      eventsDiscovered: events.length,
      projectionsCreated: projections.length,
      knownUnknownsCreated: projections.length,
      knownUnknownsUnresolved: knownUnknowns.length,
      knownUnknownsResolved: known.length,
      evidenceBackedResolutions: known.length,
      conflictedProjectionCount: conflicted.length,
      supersessionCount: supersessions,
      conflictResolutionCount: conflictResolutions,
      currentKnownCount: known.length,
      currentKnownUnknownCount: knownUnknowns.length,
      dependenciesDiscovered: finalDependencies.length,
      temporalOnlyDependencies: temporalOnly.length,
      connectedDependencies: connected.length,
      contributesToDependencies: contributes.length,
      causesDependencies: causes.length,
      eventsParticipatingInDependencies: participatingEvents.size,
      causalChainsAvailable,
      ...targetCounts,
      ...criterionCounts,
      ...commitmentCounts,
      firestoreWriteCount,
      batchCount: writeStats.batchCount,
      buildStartedAt: startedAt ? new Date(startedAt) : null,
      completedAt,
      updatedAt: completedAt,
      durationMs: Date.now() - startedAt
    }, { merge: true });

    logger.info("ERIE_EVENT_BUILD_COMPLETE", {
      projectId,
      evidenceRecordsScanned: orderedRecords.length,
      nounsReferenced: nounsReferenced.size,
      eventsDiscovered: events.length,
      projectionsCreated: projections.length,
      knownUnknownsUnresolved: knownUnknowns.length,
      knownUnknownsResolved: known.length,
      conflictedProjectionCount: conflicted.length,
      supersessionCount: supersessions,
      conflictResolutionCount: conflictResolutions,
      dependenciesDiscovered: finalDependencies.length,
      temporalOnlyDependencies: temporalOnly.length,
      causesDependencies: causes.length,
      firestoreWriteCount,
      batchCount: writeStats.batchCount,
      durationMs: Date.now() - startedAt
    });

    return {
      started: true,
      status: STATUS_READY,
      evidenceRecordsScanned: orderedRecords.length,
      nounsReferenced: nounsReferenced.size,
      eventsDiscovered: events.length,
      projectionsCreated: projections.length,
      knownUnknownsCreated: projections.length,
      knownUnknownsUnresolved: knownUnknowns.length,
      knownUnknownsResolved: known.length,
      evidenceBackedResolutions: known.length,
      conflictedProjectionCount: conflicted.length,
      supersessionCount: supersessions,
      conflictResolutionCount: conflictResolutions,
      currentKnownCount: known.length,
      currentKnownUnknownCount: knownUnknowns.length,
      dependenciesDiscovered: finalDependencies.length,
      temporalOnlyDependencies: temporalOnly.length,
      connectedDependencies: connected.length,
      contributesToDependencies: contributes.length,
      causesDependencies: causes.length,
      eventsParticipatingInDependencies: participatingEvents.size,
      causalChainsAvailable,
      ...targetCounts,
      ...criterionCounts,
      ...commitmentCounts,
      durationMs: Date.now() - startedAt,
      batches: writeStats.batchCount
    };
  } catch (error) {
    await stateRef(db, uid, projectId).set({
      status: STATUS_FAILED,
      failureMessage: String(error.message || error).slice(0, 500),
      failedAt: new Date(),
      updatedAt: new Date()
    }, { merge: true }).catch(() => {});
    logger.error("ERIE_EVENT_BUILD_FAILED", { projectId, error: error.message });
    throw error;
  }
}

/**
 * Ask Sherlock surface: projections matching the question's noun candidates.
 * Returns current understanding (resolved or explicitly known_unknown) with
 * supporting events — never fabricated values.
 */
async function lookupProjectionsForNouns({ db = getFirestore(), uid, projectId, questionNouns = [] }) {
  const stateSnap = await stateRef(db, uid, projectId).get().catch(() => null);
  const state = stateSnap?.exists ? stateSnap.data() : null;
  if (!state || state.status !== STATUS_READY) {
    return { ready: false, status: state?.status || STATUS_NOT_STARTED, projections: [] };
  }
  const matched = [];
  const seen = new Set();
  const candidates = questionNouns.slice(0, LOOKUP_PROJECTION_CAP);
  const snapshot = await db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("erieProjections")
    .where("subject.normalizedNoun", "in", candidates.map((c) => String(c.normalizedNoun || c).toLowerCase()))
    .limit(LOOKUP_PROJECTION_CAP)
    .get()
    .catch(() => null);
  for (const doc of snapshot?.docs || []) {
    const data = doc.data();
    const key = `${data.subject?.normalizedNoun}:${data.relation}`;
    if (seen.has(key)) continue;
    seen.add(key);
    matched.push(data);
  }
  return { ready: true, status: STATUS_READY, projections: matched };
}

/**
 * Dependency query helpers (bounded, deterministic, no generic graph layer).
 */
async function readDependencies({ db = getFirestore(), uid, projectId }) {
  const snap = await db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("erieEventDependencies").get().catch(() => null);
  return (snap?.docs || []).map((d) => d.data());
}

async function dependenciesForEvent({ db = getFirestore(), uid, projectId, eventId }) {
  const deps = await readDependencies({ db, uid, projectId });
  return deps.filter((d) => d.sourceEventId === eventId || d.targetEventId === eventId);
}

async function causesOf({ db = getFirestore(), uid, projectId, eventId }) {
  const deps = await readDependencies({ db, uid, projectId });
  return deps.filter((d) => d.targetEventId === eventId && d.relation === DEP_CAUSES);
}

async function effectsOf({ db = getFirestore(), uid, projectId, eventId }) {
  const deps = await readDependencies({ db, uid, projectId });
  return deps.filter((d) => d.sourceEventId === eventId && d.relation === DEP_CAUSES);
}

/**
 * Bounded chain traversal over CAUSES edges only. Never persists transitive
 * edges; returns the directly supported links discovered along the walk with
 * the hop depth of each, so Ask Sherlock can distinguish direct links from
 * upstream chain links.
 */
async function dependencyChain({ db = getFirestore(), uid, projectId, eventId, maxDepth = 4 }) {
  const deps = await readDependencies({ db, uid, projectId });
  const causesByTarget = new Map();
  const causesBySource = new Map();
  for (const dep of deps) {
    if (dep.relation !== DEP_CAUSES) continue;
    if (!causesByTarget.has(dep.targetEventId)) causesByTarget.set(dep.targetEventId, []);
    causesByTarget.get(dep.targetEventId).push(dep);
    if (!causesBySource.has(dep.sourceEventId)) causesBySource.set(dep.sourceEventId, []);
    causesBySource.get(dep.sourceEventId).push(dep);
  }
  const chain = [];
  const visited = new Set([eventId]);
  // Downstream: event -> effects -> effects of effects ...
  const walk = (currentId, depth) => {
    if (depth > maxDepth) return;
    for (const dep of causesBySource.get(currentId) || []) {
      if (visited.has(dep.targetEventId)) continue;
      visited.add(dep.targetEventId);
      chain.push({ ...dep, hopDepth: depth });
      walk(dep.targetEventId, depth + 1);
    }
  };
  walk(eventId, 1);
  // Upstream: causes of the event, then their causes ...
  const walkUp = (currentId, depth) => {
    if (depth > maxDepth) return;
    for (const dep of causesByTarget.get(currentId) || []) {
      if (visited.has(dep.sourceEventId)) continue;
      visited.add(dep.sourceEventId);
      chain.push({ ...dep, hopDepth: -depth });
      walkUp(dep.sourceEventId, depth + 1);
    }
  };
  walkUp(eventId, 1);
  chain.sort((a, b) => a.hopDepth - b.hopDepth);
  return chain;
}

module.exports = {
  TYPE,
  ERIE_SCHEMA_VERSION,
  STATUS_NOT_STARTED,
  STATUS_BUILDING,
  STATUS_READY,
  STATUS_FAILED,
  VALUE_KNOWN,
  VALUE_KNOWN_UNKNOWN,
  VALUE_CONFLICTED,
  RELATION_WORKS_FOR,
  RELATION_SELECTED,
  RELATION_REJECTED,
  EVENT_CLASS_HIRING,
  EVENT_CLASS_JOINING,
  EVENT_CLASS_DECISION,
  EVENT_CLASS_SELECTION,
  EVENT_CLASS_REJECTION,
  extractEventsFromRecord,
  eventIdentity,
  projectionIdentity,
  relationForEvent,
  assembleProjections,
  buildErieLedger,
  lookupProjectionsForNouns,
  contentHash,
  DEP_PRECEDES,
  DEP_CONNECTED,
  DEP_CONTRIBUTES,
  DEP_CAUSES,
  EVENT_CLASS_ACCEPTANCE,
  EVENT_CLASS_DEPARTURE,
  EVENT_CLASS_CLOSURE,
  EVENT_CLASS_OUTAGE,
  EVENT_CLASS_DELAY,
  EVENT_CLASS_SHUTDOWN,
  EVENT_CLASS_FORMATION,
  extractDependenciesFromArtifact,
  dependencyIdentity,
  dependenciesForEvent,
  causesOf,
  effectsOf,
  dependencyChain,
  readDependencies,
  contentHash,
  temporalSignal,
  TEMPORAL_STRENGTH,
  TEMPORAL_EARLY,
  TEMPORAL_LATE,
  TEMPORAL_CURRENT,
  toSentence,
};
