import { toMillis } from "./investigationObservatoryModel.js";
import { specialistIdentity } from "./specialistIdentity.js";

export const CLAIM_STATUSES = Object.freeze([
  "confirmed", "supported", "likely", "possible",
  "disputed", "contradicted", "unknown"
]);

export const CLAIM_RELATIONSHIP_TYPES = Object.freeze([
  "supports", "contradicts", "depends_on", "derived_from",
  "duplicates", "refines", "supersedes"
]);

export const CLAIM_STATUS_LABELS = Object.freeze({
  confirmed: "Confirmed",
  supported: "Supported",
  likely: "Likely",
  possible: "Possible",
  disputed: "Disputed",
  contradicted: "Contradicted",
  unknown: "Unknown"
});

export const CLAIM_STATUS_COLORS = Object.freeze({
  confirmed: "#22c55e",
  supported: "#3b82f6",
  likely: "#eab308",
  possible: "#f97316",
  disputed: "#ef4444",
  contradicted: "#991b1b",
  unknown: "#6b7280"
});

export function claimStatusLabel(status) {
  return CLAIM_STATUS_LABELS[status] || status || "Unknown";
}

export function claimStatusColor(status) {
  return CLAIM_STATUS_COLORS[status] || "#6b7280";
}

export function relationshipLabel(type) {
  const labels = {
    supports: "Supports",
    contradicts: "Contradicts",
    depends_on: "Depends on",
    derived_from: "Derived from",
    duplicates: "Duplicates",
    refines: "Refines",
    supersedes: "Supersedes"
  };
  return labels[type] || type;
}

export function confidenceToStatus(confidence) {
  if (confidence == null) return "unknown";
  if (confidence >= 0.85) return "confirmed";
  if (confidence >= 0.65) return "supported";
  if (confidence >= 0.45) return "likely";
  if (confidence >= 0.25) return "possible";
  return "unknown";
}

export function statusToConfidenceRange(status) {
  const ranges = {
    confirmed: [0.85, 1.0],
    supported: [0.65, 0.85],
    likely: [0.45, 0.65],
    possible: [0.25, 0.45],
    disputed: [0, 0.5],
    contradicted: [0, 0.3],
    unknown: [0, 0.25]
  };
  return ranges[status] || [0, 0];
}

export function buildClaimEvents(claims, data) {
  const events = [];
  for (const claim of claims || []) {
    const ts = claim.createdAt || claim.updatedAt;
    if (!ts) continue;

    const status = claim.status || "unknown";
    const label = claimStatusLabel(status);

    events.push({
      id: `claim:${claim.claimId || claim.id}`,
      category: "findings",
      timestamp: ts,
      title: `Claim: ${label}`,
      message: (claim.statement || "").slice(0, 200),
      specialist: "sherlock",
      status,
      technical: {
        claimId: claim.claimId || claim.id,
        confidence: claim.confidence,
        domain: claim.domain,
        findings: (claim.findings || []).length,
        evidenceIds: (claim.evidenceIds || []).length,
        revisionCount: claim.revisionCount
      }
    });

    // Revision events
    if (claim.revisionCount > 1 && claim.updatedAt) {
      events.push({
        id: `claim:${claim.claimId || claim.id}:revised`,
        category: "findings",
        timestamp: claim.updatedAt,
        title: `Claim revised (v${claim.revisionCount})`,
        message: `"${(claim.statement || "").slice(0, 120)}" updated to revision ${claim.revisionCount}.`,
        specialist: "sherlock",
        status: "revised",
        technical: {
          claimId: claim.claimId || claim.id,
          revisionCount: claim.revisionCount,
          revisionType: claim.currentRevision
        }
      });
    }
  }
  return events;
}

export function claimMetrics(claims = []) {
  const byStatus = {};
  const byDomain = {};
  let totalConfidence = 0;
  let confidenceCount = 0;

  for (const c of claims) {
    const status = c.status || "unknown";
    byStatus[status] = (byStatus[status] || 0) + 1;

    const domain = c.domain || "overall";
    byDomain[domain] = (byDomain[domain] || 0) + 1;

    if (c.confidence != null) {
      totalConfidence += Number(c.confidence);
      confidenceCount++;
    }
  }

  return {
    total: claims.length,
    byStatus,
    byDomain,
    averageConfidence: confidenceCount > 0 ? Math.round(totalConfidence / confidenceCount * 100) / 100 : null,
    confirmedCount: byStatus.confirmed || 0,
    supportedCount: byStatus.supported || 0,
    likelyCount: byStatus.likely || 0,
    possibleCount: byStatus.possible || 0,
    disputedCount: byStatus.disputed || 0,
    contradictedCount: byStatus.contradicted || 0,
    unknownCount: byStatus.unknown || 0
  };
}

export function filterClaims(claims, filters = {}) {
  const search = String(filters.search || "").trim().toLowerCase();
  return (claims || []).filter((c) => {
    if (filters.status && c.status !== filters.status) return false;
    if (filters.domain && c.domain !== filters.domain) return false;
    if (filters.minConfidence != null && (c.confidence || 0) < filters.minConfidence) return false;
    if (!search) return true;
    return JSON.stringify({
      statement: c.statement,
      claimId: c.claimId || c.id,
      domain: c.domain,
      status: c.status
    }).toLowerCase().includes(search);
  });
}
