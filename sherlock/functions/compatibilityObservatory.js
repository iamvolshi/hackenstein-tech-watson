const RETIREMENT_WINDOW_DAYS = 90;

const SOURCE_CLASSIFICATIONS = Object.freeze({
  RECOVERABLE: "recoverable",
  RECONSTRUCTABLE: "reconstructable",
  PERMANENTLY_HISTORICAL: "permanently_historical",
  UNKNOWN: "unknown",
  CORRUPTED: "corrupted",
  AMBIGUOUS: "ambiguous"
});

function number(value) {
  const parsed = Number(value || 0);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
}

function classifyHistoricalSource({
  relationshipMode,
  artifactCount = 0,
  hasRecoverablePayload = false,
  caseMatchCount = 0,
  corrupted = false
}) {
  if (corrupted) return SOURCE_CLASSIFICATIONS.CORRUPTED;
  if (relationshipMode === "historical-explicit-fallback" && caseMatchCount !== 1) {
    return SOURCE_CLASSIFICATIONS.AMBIGUOUS;
  }
  if (artifactCount > 0) return SOURCE_CLASSIFICATIONS.RECONSTRUCTABLE;
  if (hasRecoverablePayload) return SOURCE_CLASSIFICATIONS.RECOVERABLE;
  if (relationshipMode === "historical-explicit-fallback") {
    return SOURCE_CLASSIFICATIONS.PERMANENTLY_HISTORICAL;
  }
  return SOURCE_CLASSIFICATIONS.UNKNOWN;
}

function buildCompatibilitySummary(metricDocuments = [], sourceInventory = []) {
  const totals = metricDocuments.reduce((summary, metric) => {
    for (const field of [
      "totalReads",
      "artifactReads",
      "artifactMisses",
      "successfulFallbacks",
      "failedFallbacks",
      "historicalHits",
      "version1Hits"
    ]) {
      summary[field] += number(metric[field]);
    }
    return summary;
  }, {
    totalReads: 0,
    artifactReads: 0,
    artifactMisses: 0,
    successfulFallbacks: 0,
    failedFallbacks: 0,
    historicalHits: 0,
    version1Hits: 0
  });

  const evidenceDecisions = totals.artifactReads + totals.artifactMisses;
  const classifications = {};
  for (const source of sourceInventory) {
    const classification = source.classification || SOURCE_CLASSIFICATIONS.UNKNOWN;
    classifications[classification] = (classifications[classification] || 0) + 1;
  }

  return {
    ...totals,
    compatibilityPercentage: evidenceDecisions
      ? Number(((totals.successfulFallbacks / evidenceDecisions) * 100).toFixed(4))
      : 0,
    historicalOnlyCases: sourceInventory.filter(
      (source) => source.relationshipMode === "historical-explicit-fallback"
    ).length,
    version1CompatibilitySources: sourceInventory.filter(
      (source) => source.relationshipMode === "canonical-v1"
    ).length,
    sourceClassifications: classifications
  };
}

function evaluateRetirementGates({
  summary,
  sourceInventory = [],
  observationWindowDays = 0,
  activeFallbackSubsystems = [],
  recoveryToolingValidated = false,
  administratorApproved = false
}) {
  const classified = sourceInventory.every(
    (source) => source.classification && source.classification !== SOURCE_CLASSIFICATIONS.UNKNOWN
  );
  const unresolved = sourceInventory.some((source) => [
    SOURCE_CLASSIFICATIONS.AMBIGUOUS,
    SOURCE_CLASSIFICATIONS.CORRUPTED,
    SOURCE_CLASSIFICATIONS.PERMANENTLY_HISTORICAL
  ].includes(source.classification));

  const gates = {
    observationWindow: observationWindowDays >= RETIREMENT_WINDOW_DAYS,
    noVersion1Hits: number(summary?.version1Hits) === 0,
    noFallbackHits: number(summary?.successfulFallbacks) === 0,
    allSourcesClassified: classified,
    noUnresolvedHistoricalSources: !unresolved,
    noActiveFallbackSubsystems: activeFallbackSubsystems.length === 0,
    recoveryToolingValidated: recoveryToolingValidated === true,
    administratorApproved: administratorApproved === true
  };

  return {
    ready: Object.values(gates).every(Boolean),
    requiredObservationDays: RETIREMENT_WINDOW_DAYS,
    gates,
    blockers: Object.entries(gates).filter(([, passed]) => !passed).map(([gate]) => gate)
  };
}

module.exports = {
  RETIREMENT_WINDOW_DAYS,
  SOURCE_CLASSIFICATIONS,
  classifyHistoricalSource,
  buildCompatibilitySummary,
  evaluateRetirementGates
};
