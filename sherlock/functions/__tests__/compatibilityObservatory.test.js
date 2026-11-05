jest.mock("firebase-admin/firestore", () => ({
  FieldValue: {
    increment: (value) => ({ increment: value }),
    serverTimestamp: () => "SERVER_TIMESTAMP"
  }
}));

jest.mock("../ingestion/artifactPayload", () => ({
  resolveTextPayload: jest.fn()
}));

const {
  selectArtifactFirstRecords,
  buildCompatibilityTelemetryEvent,
  recordCompatibilityUsage
} = require("../artifactReader");
const {
  SOURCE_CLASSIFICATIONS,
  classifyHistoricalSource,
  buildCompatibilitySummary,
  evaluateRetirementGates
} = require("../compatibilityObservatory");

function telemetryProject(id = "case-1", exists = false) {
  const metricSet = jest.fn();
  const subsystemSet = jest.fn();
  const subsystemDoc = { set: subsystemSet };
  const metricDoc = {
    get: jest.fn(async () => ({ exists })),
    set: metricSet,
    collection: jest.fn(() => ({ doc: jest.fn(() => subsystemDoc) }))
  };
  const project = {
    id,
    collection: jest.fn(() => ({ doc: jest.fn(() => metricDoc) }))
  };
  return { project, metricSet, subsystemSet };
}

describe("compatibility observatory", () => {
  test("artifact is preferred and Version 1 does not require fallback", () => {
    const selection = selectArtifactFirstRecords(
      [{ id: "artifact-1", data: { sourceId: "source-1" } }],
      [{ id: "scan-1", data: { sourceId: "source-1" } }]
    );
    const event = buildCompatibilityTelemetryEvent(
      { id: "case-1" },
      "chronos_mapper",
      selection
    );

    expect(selection.compatibilitySourceIds).toEqual([]);
    expect(event).toMatchObject({
      relationshipMode: "canonical-v1",
      artifactReads: 1,
      artifactMisses: 0,
      successfulFallbacks: 0,
      version1Hits: 0
    });
  });

  test("historical fallback records aggregate privacy-safe telemetry", async () => {
    const { project, metricSet, subsystemSet } = telemetryProject("project_sherlock_live");
    await recordCompatibilityUsage(project, "artifact search/content", {
      artifactRecordCount: 0,
      compatibilitySourceIds: ["1783742502157-private-file-name.zip"]
    });

    expect(metricSet).toHaveBeenCalledTimes(1);
    const payload = metricSet.mock.calls[0][0];
    expect(payload).toMatchObject({
      lastSubsystem: "artifact_search_content",
      lastRelationshipMode: "historical-explicit-fallback",
      lastSourceHashes: [expect.stringMatching(/^[a-f0-9]{16}$/)]
    });
    expect(JSON.stringify(payload)).not.toContain("private-file-name");
    expect(JSON.stringify(payload)).not.toContain("extractedContent");
    expect(subsystemSet).toHaveBeenCalledTimes(1);
  });

  test("missing compatibility lookup is counted without a successful hit", () => {
    const event = buildCompatibilityTelemetryEvent(
      { id: "project_sherlock_live" },
      "artifact_search_content",
      { artifactRecordCount: 0, compatibilitySourceIds: [] },
      { failedFallbacks: 1 }
    );
    expect(event).toMatchObject({
      artifactMisses: 1,
      successfulFallbacks: 0,
      failedFallbacks: 1,
      historicalHits: 0
    });
  });

  test("source classification distinguishes reconstructable and ambiguous history", () => {
    expect(classifyHistoricalSource({
      relationshipMode: "historical-explicit-fallback",
      artifactCount: 4,
      hasRecoverablePayload: true,
      caseMatchCount: 1
    })).toBe(SOURCE_CLASSIFICATIONS.RECONSTRUCTABLE);

    expect(classifyHistoricalSource({
      relationshipMode: "historical-explicit-fallback",
      artifactCount: 4,
      hasRecoverablePayload: true,
      caseMatchCount: 2
    })).toBe(SOURCE_CLASSIFICATIONS.AMBIGUOUS);
  });

  test("report summary calculates compatibility percentage", () => {
    const summary = buildCompatibilitySummary([{
      totalReads: 3,
      artifactReads: 99,
      artifactMisses: 1,
      successfulFallbacks: 1,
      failedFallbacks: 0,
      historicalHits: 1,
      version1Hits: 0
    }], []);
    expect(summary).toMatchObject({
      artifactReads: 99,
      artifactMisses: 1,
      successfulFallbacks: 1,
      compatibilityPercentage: 1
    });
  });

  test("retirement gates reject an incomplete observation window", () => {
    const result = evaluateRetirementGates({
      summary: { successfulFallbacks: 0, version1Hits: 0 },
      sourceInventory: [],
      observationWindowDays: 89,
      activeFallbackSubsystems: [],
      recoveryToolingValidated: true,
      administratorApproved: true
    });
    expect(result.ready).toBe(false);
    expect(result.blockers).toContain("observationWindow");
  });

  test("retirement gates reject active dependencies and unresolved history", () => {
    const result = evaluateRetirementGates({
      summary: { successfulFallbacks: 2, version1Hits: 0 },
      sourceInventory: [{ classification: SOURCE_CLASSIFICATIONS.AMBIGUOUS }],
      observationWindowDays: 90,
      activeFallbackSubsystems: ["chronos_mapper"],
      recoveryToolingValidated: true,
      administratorApproved: true
    });
    expect(result.ready).toBe(false);
    expect(result.blockers).toEqual(expect.arrayContaining([
      "noFallbackHits",
      "noUnresolvedHistoricalSources",
      "noActiveFallbackSubsystems"
    ]));
  });

  test("retirement gates pass only when every objective condition passes", () => {
    const result = evaluateRetirementGates({
      summary: { successfulFallbacks: 0, version1Hits: 0 },
      sourceInventory: [{ classification: SOURCE_CLASSIFICATIONS.RECONSTRUCTABLE }],
      observationWindowDays: 90,
      activeFallbackSubsystems: [],
      recoveryToolingValidated: true,
      administratorApproved: true
    });
    expect(result.ready).toBe(true);
    expect(result.blockers).toEqual([]);
  });
});
