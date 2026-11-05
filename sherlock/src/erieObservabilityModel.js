/* ============================================
   ERIE observability model — PURE, deterministic.
   Translates EXISTING deterministic ERIE persisted/projected state into
   bounded terminal display records. No firestore imports, no model calls,
   no mutation, no fabricated timestamps.

   Display record contract:
     { id, source: "ERIE", type, label, detail, status, evidenceRefs, canonicalRef }
   Stable deterministic ordering is by type then canonical id.
   ============================================ */

export const SOURCE_ERIE = "ERIE";
export const SOURCE_AGENT = "AGENT";

function nounOf(value) {
  if (!value) return null;
  return typeof value === "string" ? value : value.noun || value.normalizedNoun || null;
}

function clean(text) {
  return String(text || "").trim().replace(/\s+/g, " ").slice(0, 140);
}

function evidenceArtifacts(refs) {
  if (!Array.isArray(refs)) return [];
  const out = [];
  for (const ref of refs) {
    const artifactId = ref?.artifactId || ref?.artifact || null;
    if (artifactId && !out.includes(artifactId)) out.push(artifactId);
  }
  return out.slice(0, 5);
}

function eventLabel(event) {
  const subject = nounOf(event?.subject) || "?";
  const values = (event?.values || []).filter((v) => v.role !== "recipient");
  const recipient = (event?.values || []).find((v) => v.role === "recipient");
  const value = nounOf(values[0]);
  const part = value ? ` ${value}` : "";
  const to = recipient ? ` to ${nounOf(recipient)}` : "";
  return clean(`${subject} ${event?.eventClass || "event"}${part}${to}`);
}

/**
 * PURE: normalize existing ERIE persisted/projected state into bounded
 * terminal display records. Deterministic ordering: type groups, then
 * canonical id. Never recomputes cognition; never fabricates records.
 * @returns {Array<{id, source, type, label, detail, status, evidenceRefs, canonicalRef}>}
 */
export function normalizeErieObservability({
  events = [],
  projections = [],
  targets = [],
  criteria = [],
  commitments = [],
  dependencies = [],
  nounState = null,
  erieState = null,
  chronosState = null
} = {}) {
  const records = [];

  // Chronos temporal hierarchy: bounded state counts only — never the
  // individual summaries.
  if (chronosState && chronosState.counts) {
    const c = chronosState.counts;
    records.push({
      id: "chronos-hierarchy",
      source: SOURCE_ERIE,
      type: "CHRONOS",
      label: `temporal summaries: ${c.day || 0} days / ${c.week || 0} weeks / ${c.month || 0} months / ${c.year || 0} years`,
      detail: `population-first deterministic hierarchy; status: ${chronosState.status || "unknown"}`,
      status: String(chronosState.status || "unknown").toUpperCase(),
      evidenceRefs: [],
      canonicalRef: null
    });
  }

  // Noun universe: summary-level only — never individual noun docs.
  if (nounState && (nounState.discoveredNounCount || nounState.persistedNounCount)) {
    const materialized = nounState.materializedNounCount ?? nounState.uniqueNouns ?? null;
    records.push({
      id: "noun-universe",
      source: SOURCE_ERIE,
      type: "NOUN",
      label: `noun universe: ${nounState.discoveredNounCount} discovered`,
      detail: materialized != null ? `${materialized} materialized` : "existence layer complete",
      status: "OBSERVED",
      evidenceRefs: [],
      canonicalRef: null
    });
  }

  // Events.
  for (const event of events) {
    records.push({
      id: event?.eventId || "ev-unknown",
      source: SOURCE_ERIE,
      type: "EVENT",
      label: eventLabel(event),
      detail: event?.eventClass || "event",
      status: "OBSERVED",
      evidenceRefs: evidenceArtifacts(event?.evidenceRefs),
      canonicalRef: event?.eventId || null
    });
  }

  // Projections: known unknowns, contradictions, supersession, established.
  for (const projection of projections) {
    const object = projection?.object || {};
    const subject = nounOf(projection?.subject) || "?";
    const relation = projection?.relation || "relation";
    if (object.state === "known_unknown") {
      records.push({
        id: projection?.projectionId || "unknown-id",
        source: SOURCE_ERIE,
        type: "UNKNOWN",
        label: `${subject} ${relation} ______`,
        detail: "unresolved object preserved as an explicit known unknown",
        status: "UNRESOLVED",
        evidenceRefs: [],
        canonicalRef: projection?.projectionId || null
      });
    } else if (object.state === "conflicted") {
      const candidates = (object.candidates || []).map((c) => nounOf(c)).filter(Boolean).join(", ");
      records.push({
        id: projection?.projectionId || "conflict-id",
        source: SOURCE_ERIE,
        type: "CONTRADICTION",
        label: `${subject} ${relation} disputed`,
        detail: `supported candidates: ${candidates || "none"}`,
        status: "CONFLICTED",
        evidenceRefs: [],
        canonicalRef: projection?.projectionId || null
      });
    } else {
      const value = nounOf(object);
      const superseded = (projection.resolutionHistory || [])
        .filter((h) => h.stage === "superseded")
        .map((h) => h.previousDisplay || h.previousValue)
        .filter(Boolean);
      const detail = superseded.length
        ? `superseded: ${superseded.join(", ")} → ${value}`
        : `established value: ${value}`;
      records.push({
        id: projection?.projectionId || "proj-id",
        source: SOURCE_ERIE,
        type: superseded.length ? "SUPERSESSION" : "PROJECTION",
        label: `${subject} ${relation} ${value || "?"}`,
        detail,
        status: "ESTABLISHED",
        evidenceRefs: [],
        canonicalRef: projection?.projectionId || null
      });
    }
  }

  // Dependencies: causality and temporal/connective links, only as persisted.
  for (const dep of dependencies) {
    const isCausal = dep?.relation === "causes" || dep?.relation === "contributes_to";
    records.push({
      id: dep?.dependencyId || "dep-id",
      source: SOURCE_ERIE,
      type: isCausal ? "CAUSALITY" : "DEPENDENCY",
      label: `${dep?.sourceEventId?.slice(0, 12) || "?"} ${dep?.relation || "dependency"} ${dep?.targetEventId?.slice(0, 12) || "?"}`,
      detail: dep?.causalBasis?.normalizedMarker || dep?.temporalBasis?.normalizedMarker || `evidence-backed ${dep?.relation || "dependency"}`,
      status: (dep?.relation || "DEPENDENCY").toUpperCase(),
      evidenceRefs: evidenceArtifacts(dep?.evidenceRefs),
      canonicalRef: dep?.dependencyId || null
    });
  }

  // Targets: read state, never recomputed.
  for (const target of targets) {
    records.push({
      id: target?.targetId || "target-id",
      source: SOURCE_ERIE,
      type: "TARGET",
      label: clean(target?.target) || "target",
      detail: target?.criteriaCompleteness ? `criteria completeness: ${target.criteriaCompleteness}` : "satisfaction state from deterministic evaluation",
      status: String(target?.satisfactionState || "unknown").toUpperCase(),
      evidenceRefs: evidenceArtifacts(target?.evidenceRefs),
      canonicalRef: target?.targetId || null
    });
  }

  // Criteria: read state, never recomputed.
  for (const criterion of criteria) {
    records.push({
      id: criterion?.criterionId || "crit-id",
      source: SOURCE_ERIE,
      type: "CRITERION",
      label: clean(criterion?.criterion) || "criterion",
      detail: `requirement: ${criterion?.requirementStrength || "unknown"}`,
      status: String(criterion?.state || "unknown").toUpperCase(),
      evidenceRefs: evidenceArtifacts(criterion?.criterionEvidenceRefs),
      canonicalRef: criterion?.criterionId || null
    });
  }

  // Commitments + fulfillment: only defensible admissions; zero stays zero.
  for (const commitment of commitments) {
    const recipient = commitment?.recipient ? ` to ${nounOf(commitment.recipient)}` : "";
    const deadline = commitment?.deadlineRaw ? ` by ${commitment.deadlineRaw}` : "";
    records.push({
      id: commitment?.commitmentId || "commitment-id",
      source: SOURCE_ERIE,
      type: "COMMITMENT",
      label: `${nounOf(commitment?.actor) || "?"} → ${clean(commitment?.obligation) || "obligation"}${recipient}${deadline}`,
      detail: `evaluation: ${commitment?.evaluationReason || "not evaluated"}`,
      status: String(commitment?.state || "unknown").toUpperCase(),
      evidenceRefs: evidenceArtifacts(commitment?.commitmentEvidenceRefs),
      canonicalRef: commitment?.commitmentId || null
    });
  }

  // Deterministic stable ordering: type, then canonical id.
  records.sort((a, b) =>
    (a.type < b.type ? -1 : a.type > b.type ? 1 : 0) ||
    (String(a.id) < String(b.id) ? -1 : String(a.id) > String(b.id) ? 1 : 0)
  );
  return records;
}

/**
 * PURE: source filtering. ALL returns everything; AGENT/ERIE filter by
 * source. Never mutates the input records.
 */
export function filterObservability(records = [], source = "ALL") {
  if (source === "ALL") return records.slice();
  return records.filter((r) => r.source === source);
}

/**
 * PURE: honest ERIE empty-state message. Three distinct facts are never
 * conflated: still loading, successful zero records, and a failed read.
 * A failed read must NOT be presented as "no ERIE observed yet".
 */
export function erieEmptyStateMessage({ erieLoaded = false, erieFailed = false } = {}) {
  if (erieFailed) return "ERIE state could not be loaded.";
  if (erieLoaded) return "No ERIE cognition has been observed for this case yet.";
  return "Reading ERIE cognition…";
}
