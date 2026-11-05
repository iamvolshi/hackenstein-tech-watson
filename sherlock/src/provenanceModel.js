var COUNTER = 0;

function stableId(prefix, source) {
  if (source && source.id) return prefix + ":" + source.id;
  return prefix + ":" + String(++COUNTER);
}

export function resetProvenanceCounter() {
  COUNTER = 0;
}

export function validateStructuredItem(item) {
  if (!item || typeof item !== "object") return { valid: false, reason: "not_an_object" };
  if (!item.id) return { valid: false, reason: "missing_id" };
  if (!item.statement && !item.type) return { valid: false, reason: "missing_statement" };
  return { valid: true };
}

export function validateSerialization(item) {
  try {
    var serialized = JSON.stringify(item);
    var parsed = JSON.parse(serialized);
    if (parsed.id !== item.id) return { valid: false, reason: "id_mismatch_after_serialization" };
    if (Array.isArray(item.supportingEvidence) && parsed.supportingEvidence.length !== item.supportingEvidence.length) {
      return { valid: false, reason: "evidence_array_different_after_serialization" };
    }
    return { valid: true };
  } catch (e) {
    return { valid: false, reason: "serialization_error", error: e.message };
  }
}

export function normalizeFinding(input, index) {
  if (!input) return null;
  if (typeof input === "string") {
    return {
      id: "finding:legacy:" + String(index),
      type: "finding",
      statement: input,
      sourceSpecialist: null,
      supportingEvidence: [],
      conflictingEvidence: [],
      unresolvedQuestions: [],
      evidenceSufficiency: "unknown",
      legacyText: input
    };
  }
  if (typeof input === "object") {
    var statement = input.statement || input.finding || input.summary || input.type || "";
    var evidenceIds = deduplicateIds(input.evidenceIds || input.supportingEvidence || []);
    var conflictingIds = deduplicateIds(input.conflictingEvidence || []);
    return {
      id: input.id || "finding:structured:" + String(index),
      type: input.type || "finding",
      statement: String(statement),
      sourceSpecialist: input.sourceSpecialist || input.agent || null,
      supportingEvidence: evidenceIds,
      conflictingEvidence: conflictingIds,
      unresolvedQuestions: Array.isArray(input.unresolvedQuestions) ? input.unresolvedQuestions.slice(0, 10) : [],
      confidence: typeof input.confidence === "number" ? input.confidence : null,
      evidenceSufficiency: input.evidenceSufficiency || "unknown",
      legacyText: input.legacyText || null
    };
  }
  return null;
}

export function normalizeContradiction(input, index) {
  if (!input) return null;
  if (typeof input === "string") {
    return {
      id: "contradiction:legacy:" + String(index),
      statement: input,
      claimA: null,
      claimB: null,
      evidenceForA: [],
      evidenceForB: [],
      sourceSpecialists: [],
      status: "unresolved",
      unresolvedQuestions: [],
      legacyText: input
    };
  }
  if (typeof input === "object") {
    return {
      id: input.id || "contradiction:structured:" + String(index),
      statement: input.statement || input.description || "",
      claimA: input.claimA || null,
      claimB: input.claimB || null,
      evidenceForA: deduplicateIds(input.evidenceForA || []),
      evidenceForB: deduplicateIds(input.evidenceForB || []),
      sourceSpecialists: Array.isArray(input.sourceSpecialists) ? input.sourceSpecialists : (input.agents ? input.agents.slice() : []),
      status: input.status || "unresolved",
      unresolvedQuestions: Array.isArray(input.unresolvedQuestions) ? input.unresolvedQuestions.slice(0, 10) : [],
      legacyText: input.legacyText || null
    };
  }
  return null;
}

export function normalizeRecommendation(input, index) {
  if (!input) return null;
  if (typeof input === "string") {
    return {
      id: "recommendation:legacy:" + String(index),
      statement: input,
      basis: "unknown",
      evidenceIds: [],
      sourceSpecialist: null,
      legacyText: input
    };
  }
  if (typeof input === "object") {
    return {
      id: input.id || "recommendation:structured:" + String(index),
      statement: input.statement || input.recommendation || input.description || "",
      basis: input.basis || "unknown",
      evidenceIds: deduplicateIds(input.evidenceIds || []),
      sourceSpecialist: input.sourceSpecialist || input.specialist || null,
      legacyText: input.legacyText || null
    };
  }
  return null;
}

export function normalizeConclusion(input) {
  if (!input) return null;
  if (typeof input === "string") {
    return {
      statement: input,
      supportingEvidence: [],
      conflictingEvidence: [],
      evidenceSufficiency: "unknown",
      unresolvedQuestions: [],
      legacyText: input
    };
  }
  if (typeof input === "object") {
    return {
      statement: input.statement || input.conclusion || "",
      supportingEvidence: deduplicateIds(input.supportingEvidence || input.evidenceIds || []),
      conflictingEvidence: deduplicateIds(input.conflictingEvidence || []),
      evidenceSufficiency: input.evidenceSufficiency || "unknown",
      unresolvedQuestions: Array.isArray(input.unresolvedQuestions) ? input.unresolvedQuestions.slice(0, 10) : [],
      legacyText: input.legacyText || null
    };
  }
  return null;
}

export function buildEvidenceCounts(provenanceItems) {
  if (!provenanceItems || !Array.isArray(provenanceItems)) return { supporting: 0, conflicting: 0 };
  var supporting = 0, conflicting = 0;
  for (var i = 0; i < provenanceItems.length; i++) {
    var item = provenanceItems[i];
    if (item && item.supportingEvidence) {
      supporting += item.supportingEvidence.length;
    }
    if (item && item.conflictingEvidence) {
      conflicting += item.conflictingEvidence.length;
    }
  }
  return { supporting: supporting, conflicting: conflicting };
}

export function buildProvenanceSummary(structuredFindings, structuredContradictions) {
  var total = (structuredFindings || []).length;
  var evidenced = 0, contested = 0, unresolved = 0;
  for (var i = 0; i < (structuredFindings || []).length; i++) {
    var f = structuredFindings[i];
    if (f.supportingEvidence && f.supportingEvidence.length > 0) {
      evidenced++;
    }
    if (f.conflictingEvidence && f.conflictingEvidence.length > 0) {
      contested++;
    }
    if (f.evidenceSufficiency === "unknown" || f.evidenceSufficiency === "insufficient") {
      unresolved++;
    }
  }
  for (var j = 0; j < (structuredContradictions || []).length; j++) {
    var c = structuredContradictions[j];
    if (c.status === "unresolved") unresolved++;
  }
  return {
    total: total,
    evidenceSupported: evidenced,
    contested: contested,
    unresolved: unresolved,
    specialistCount: countSpecialists(structuredFindings)
  };
}

function countSpecialists(items) {
  var set = {};
  for (var i = 0; i < (items || []).length; i++) {
    var s = items[i] && items[i].sourceSpecialist;
    if (s) set[s] = true;
  }
  return Object.keys(set).length;
}

export function deduplicateIds(ids) {
  if (!Array.isArray(ids)) return [];
  var seen = {};
  return ids.filter(function(id) {
    if (!id) return false;
    if (seen[id]) return false;
    seen[id] = true;
    return true;
  });
}

export function isStructuredSynthesis(synthesis) {
  if (!synthesis || typeof synthesis !== "object") return false;
  return Array.isArray(synthesis.structuredFindings);
}

export function synthesizeProvenance(synthesis, findings) {
  if (!synthesis) return { findings: [], contradictions: [], recommendations: [], conclusion: null };

  if (isStructuredSynthesis(synthesis)) {
    return {
      findings: (synthesis.structuredFindings || []).map(normalizeFinding).filter(Boolean),
      contradictions: (synthesis.structuredContradictions || []).map(normalizeContradiction).filter(Boolean),
      recommendations: (synthesis.structuredRecommendations || []).map(normalizeRecommendation).filter(Boolean),
      conclusion: normalizeConclusion(synthesis.structuredConclusion || synthesis.conclusion)
    };
  }

  var legacyFindings = (synthesis.keyFindings || []).map(function(f, i) {
    var enriched = normalizeFinding(f, i);
    if (findings && enriched) {
      enriched.sourceSpecialist = inferSpecialist(f, findings);
      enriched.supportingEvidence = inferEvidenceIds(f, findings);
    }
    return enriched;
  }).filter(Boolean);

  var legacyContradictions = (synthesis.contradictions || []).map(function(c, i) {
    return normalizeContradiction(c, i);
  }).filter(Boolean);

  var legacyRecommendations = (synthesis.recommendations || []).map(function(r, i) {
    return normalizeRecommendation(r, i);
  }).filter(Boolean);

  return {
    findings: legacyFindings,
    contradictions: legacyContradictions,
    recommendations: legacyRecommendations,
    conclusion: normalizeConclusion(synthesis.conclusion)
  };
}

function inferSpecialist(findingText, findings) {
  var lower = String(findingText).toLowerCase();
  for (var i = 0; i < findings.length; i++) {
    var f = findings[i];
    var summary = String(f.summary || f.type || "").toLowerCase();
    if (summary && lower.includes(summary.slice(0, 40))) {
      return f.agent || null;
    }
  }
  return null;
}

function inferEvidenceIds(findingText, findings) {
  var lower = String(findingText).toLowerCase();
  for (var i = 0; i < findings.length; i++) {
    var f = findings[i];
    var summary = String(f.summary || f.type || "").toLowerCase();
    if (summary && (lower.includes(summary.slice(0, 40)) || summary.includes(lower.slice(0, 40)))) {
      return deduplicateIds(f.evidenceIds || []);
    }
  }
  return [];
}

export function buildEvidenceReference(evidenceId, artifactId, title, filename) {
  return {
    evidenceId: evidenceId || null,
    artifactId: artifactId || null,
    sourceId: null,
    title: title || null,
    filename: filename || null,
    locator: null,
    relationship: "supports",
    excerpt: null,
    integrityStatus: null
  };
}

export function getEvidenceLabel(item) {
  if (!item) return "No linked evidence available.";
  var supporting = (item.supportingEvidence || []).length;
  var conflicting = (item.conflictingEvidence || []).length;
  if (!supporting && !conflicting) return "No linked evidence available.";
  var parts = [];
  if (supporting) parts.push(supporting + " supporting");
  if (conflicting) parts.push(conflicting + " conflicting");
  return "Evidence: " + parts.join(" · ");
}

export function shouldShowEvidenceActions(item) {
  if (!item) return false;
  return (item.supportingEvidence && item.supportingEvidence.length > 0) ||
         (item.conflictingEvidence && item.conflictingEvidence.length > 0) ||
         (item.evidenceIds && item.evidenceIds.length > 0) ||
         (item.evidenceForA && item.evidenceForA.length > 0) ||
         (item.evidenceForB && item.evidenceForB.length > 0);
}

export function getContradictionSummary(item) {
  if (!item) return { forA: 0, forB: 0, total: 0, bothSides: false };
  var forA = (item.evidenceForA || []).length;
  var forB = (item.evidenceForB || []).length;
  return { forA: forA, forB: forB, total: forA + forB, bothSides: forA > 0 && forB > 0 };
}

export function isLegacyItem(item) {
  if (!item) return false;
  return String(item.id || "").indexOf("legacy") !== -1;
}

export function provenanceStatusLabel(item) {
  if (!item) return "Unknown";
  if (isLegacyItem(item)) return "Legacy";
  var suff = item.evidenceSufficiency || "unknown";
  if (suff === "sufficient") return "Evidence-supported";
  if (suff === "partial") return "Contested";
  if (suff === "insufficient") return "Unresolved";
  return "Unknown";
}