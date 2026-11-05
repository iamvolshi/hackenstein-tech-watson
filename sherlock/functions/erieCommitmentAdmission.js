/**
 * SHERLOCK ERIE PROTOTYPE — commitment admission precision.
 *
 * Pure, deterministic admission gates for commitment candidates. The
 * principle: FUTURE-TENSE LANGUAGE IS NOT AUTOMATICALLY A COMMITMENT.
 * An "I'll" is evidence to inspect, not proof of obligation. A commitment
 * requires: an identifiable actor, an explicit undertaking signal, and an
 * actionable obligation with a faithful boundary — and must not be a
 * negated/conditional/interrogative/discourse form.
 *
 * The discard-head set is the OBSERVED non-actionable obligation-head
 * distribution from the live corpus audit (second, idea, see, wont, say,
 * am, purpose, think, stuff, soon, things, tell, kick, pown, …) — a narrow
 * structural exclusion, not a giant banned-word list, and not a stoplist
 * substitute for the real gates (actor, negation, conditional, interrogative,
 * actionability, object presence).
 */

const { extractLeadingAction } = require("./erieEventVocabulary");

// Chat-export role labels are not identifiable actors.
const ROLE_LABELS = new Set((
  "user assistant system bot admin mod me myself yourself himself herself itself " +
  "you youre we they he she i you'll i'll"
).split(/\s+/));

// Pronouns/determiners that must never be named-commitment actors.
const NAMED_ACTOR_EXCLUSIONS = new Set((
  "i me my mine myself we us our ours ourselves you your yours yourself yourselves " +
  "he him his himself she her hers herself it its itself they them their theirs " +
  "you're youre they're theyre we're were he's hes she's shes it's its i'm im " +
  "the a an this that these those what who whom which"
).split(/\s+/));

// Observed non-actionable obligation heads from the live corpus audit:
// discourse fragments, boasts, plans, stative/modal phrases, malformed heads.
const DISCARD_HEADS = new Set((
  "second idea see wont say am im purpose think stuff soon things tell kick pown " +
  "sit sitdoen wyverniq team keep keeping building providing advise advise/support " +
  "hire write save open-sourcing redploy meet doing put try talk guess probably maybe " +
  "hopefully look figure work handle check need have get make go want wish hope bet " +
  "know believe suppose wonder expect promise promise-you going gonna just likely " +
  "probably definitely possibly perhaps as soon be"
).split(/\s+/));

// Pronouns that cannot be the object of an obligation ("send him this" -> the
// object is "this"/the following noun, not the pronoun).
const OBJECT_PRONOUNS = new Set((
  "me my mine myself we us our ours yourself yourselves he him his himself she her " +
  "hers herself it its itself they them their theirs you your yours i"
).split(/\s+/));

const NEGATION_RE = /\b(won't|will not|can't|cannot|not going to|isn't|ain't|am not|never|don't|didn't|hasn't|haven't|without|not)\b/i;
const CONDITIONAL_RE = /\b(if|unless|provided that|only when)\b/i;
const INTERROGATIVE_RE = /[?]\s*$|^(will|can|would|should|are|is|do|did|have|has)\s+(you|we|i|they|he|she|it)\b/i;
const MARKDOWN_RE = /^\s*(#|##|###|\*\*|-{2,}|>)/;

/**
 * Deterministic admission decision for a commitment candidate.
 * @returns {{ admitted: boolean, reason: string }}
 *   reason is diagnostic only (never persisted as a canonical structure).
 */
function admitCommitment({ actor, obligation, line, pattern }) {
  const sentence = String(line || obligation || "").trim();
  const normalizedActor = String(actor?.normalizedNoun || "").trim();

  // Actor gate: identifiable actor only — never guessed, never a role label,
  // never a pronoun/determiner for named patterns.
  if (!normalizedActor) return { admitted: false, reason: "unresolved_actor" };
  if (ROLE_LABELS.has(normalizedActor)) return { admitted: false, reason: "role_label_actor" };
  if (pattern === "named" && NAMED_ACTOR_EXCLUSIONS.has(normalizedActor)) {
    return { admitted: false, reason: "unresolved_actor" };
  }

  // Structural form gates.
  if (MARKDOWN_RE.test(sentence)) return { admitted: false, reason: "discourse_form" };
  if (NEGATION_RE.test(sentence)) return { admitted: false, reason: "negated" };
  if (CONDITIONAL_RE.test(sentence)) return { admitted: false, reason: "conditional" };
  if (INTERROGATIVE_RE.test(sentence)) return { admitted: false, reason: "interrogative" };

  // Actionability gate: the obligation must lead with an actionable head.
  const head = extractLeadingAction(obligation);
  if (!head) return { admitted: false, reason: "no_actionable_obligation" };
  if (DISCARD_HEADS.has(head)) return { admitted: false, reason: "discourse_form" };

  // Object presence gate: at least one real object token after the head.
  const tokens = String(obligation || "").toLowerCase()
    .split(/\s+/).map((w) => w.replace(/[^a-z0-9/-]/g, "")).filter(Boolean);
  const headIndex = tokens.findIndex((t) => {
    const { extractLeadingAction: _e } = { extractLeadingAction: () => null };
    void _e;
    return t === head;
  });
  const after = tokens.slice(headIndex + 1);
  const hasObject = after.some((t) => t.length >= 3 && !OBJECT_PRONOUNS.has(t) && !DISCARD_HEADS.has(t));
  if (!hasObject) return { admitted: false, reason: "no_actionable_obligation" };

  return { admitted: true, reason: "admitted" };
}

module.exports = {
  ROLE_LABELS,
  NAMED_ACTOR_EXCLUSIONS,
  DISCARD_HEADS,
  admitCommitment
};
