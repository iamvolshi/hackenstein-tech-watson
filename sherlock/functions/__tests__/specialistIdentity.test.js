const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  normalizeSpecialistId,
  specialistIdentity,
  isEvidenceAssociationSpecialist
} = require("../specialistIdentity");

describe("Wiggins specialist identity compatibility", () => {
  test.each(["Agent 47", "AGENT 47", "agent47", "agent_47", "47", "forty_seven"])(
    "%s resolves to Wiggins",
    (legacyId) => {
      expect(normalizeSpecialistId(legacyId)).toBe(EVIDENCE_ASSOCIATION_SPECIALIST_ID);
      expect(specialistIdentity(legacyId)).toMatchObject({
        agentId: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
        displayName: "Wiggins",
        roleTitle: "Evidence Association Specialist"
      });
      expect(isEvidenceAssociationSpecialist(legacyId)).toBe(true);
    }
  );

  test("the stable internal identifier remains descriptive", () => {
    expect(EVIDENCE_ASSOCIATION_SPECIALIST_ID).toBe("evidence_association_specialist");
    expect(specialistIdentity(EVIDENCE_ASSOCIATION_SPECIALIST_ID).description).toBe(
      "Identifies related evidence structures, source groupings, and connections between artifacts."
    );
  });

  test("rendering historical ownership does not rewrite its provenance", () => {
    const historicalFinding = { id: "finding-legacy", agent: "47", evidenceIds: ["evidence-1"] };
    const exportOwner = specialistIdentity(historicalFinding.agent).displayName;

    expect(exportOwner).toBe("Wiggins");
    expect(historicalFinding.agent).toBe("47");
    expect(historicalFinding.evidenceIds).toEqual(["evidence-1"]);
  });
});

describe("complete Sherlock canon presentation", () => {
  test.each(["SMITH", "Smith", "Agent Smith", "Lestrade"])(
    "%s resolves to the stable Lestrade identity",
    (alias) => {
      expect(normalizeSpecialistId(alias)).toBe("smith");
      expect(specialistIdentity(alias)).toMatchObject({
        agentId: "smith",
        displayName: "Lestrade",
        roleTitle: "Evidence Integrity Specialist",
        description: "Verifies evidence integrity, provenance, source quality, and contradictions."
      });
    }
  );

  test.each(["THECO", "Theco", "Mycroft"])(
    "%s resolves to the stable Mycroft coordinator identity",
    (alias) => {
      expect(normalizeSpecialistId(alias)).toBe("theco");
      expect(specialistIdentity(alias)).toMatchObject({
        agentId: "theco",
        displayName: "Mycroft",
        roleTitle: "Investigation Coordinator",
        description: "Coordinates the investigation plan, specialist assignments, and progression toward synthesis."
      });
    }
  );

  test("SHERLOCK remains the final investigative intelligence", () => {
    expect(specialistIdentity("SHERLOCK")).toMatchObject({
      agentId: "sherlock",
      displayName: "SHERLOCK",
      roleTitle: "Investigative Conclusion"
    });
  });

  test("historical findings preserve stored ownership while exports use canon names", () => {
    const findings = [
      { id: "legacy-smith", agent: "smith", evidenceIds: ["ev-1"] },
      { id: "legacy-watson", agent: "watson", evidenceIds: ["ev-2"] }
    ];
    const exportedOwners = findings.map((finding) => specialistIdentity(finding.agent).displayName);

    expect(exportedOwners).toEqual(["Lestrade", "Mycroft"]);
    expect(findings.map((finding) => finding.agent)).toEqual(["smith", "watson"]);
  });
});
