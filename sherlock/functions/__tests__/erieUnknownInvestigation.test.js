const {
  classifyUnknownSearch,
  extractRelationCandidates,
  narrowArtifactsByDaySummaries,
  RELATION_SEARCH_PHRASES
} = require("../agent47Worker");

/* ------------------------------------------------------------------ */
/*  extractRelationCandidates                                         */
/* ------------------------------------------------------------------ */

describe("extractRelationCandidates", () => {
  test("captures the object following a relationship phrase", () => {
    expect(extractRelationCandidates("Alice works for Acme.", "Alice", RELATION_SEARCH_PHRASES.works_for))
      .toEqual(["acme"]);
  });

  test("matches phrases case-insensitively", () => {
    expect(extractRelationCandidates("ALICE WORKS AT BETA CORP", "Alice", RELATION_SEARCH_PHRASES.works_for))
      .toEqual(["beta"]);
  });

  test("never captures the subject itself", () => {
    expect(extractRelationCandidates("Alice works for Alice", "Alice", RELATION_SEARCH_PHRASES.works_for))
      .toEqual([]);
  });

  test("skips stopword tokens", () => {
    expect(extractRelationCandidates("Alice works for the best.", "Alice", RELATION_SEARCH_PHRASES.works_for))
      .toEqual([]);
  });

  test("collects multiple distinct candidates deterministically", () => {
    const candidates = extractRelationCandidates(
      "Alice works for Acme, then Alice works at Beta.",
      "Alice",
      RELATION_SEARCH_PHRASES.works_for
    );
    expect(candidates).toEqual(["acme", "beta"]);
  });

  test("relation vocabulary covers works_for, selected, rejected", () => {
    expect(RELATION_SEARCH_PHRASES.works_for).toContain("works for");
    expect(RELATION_SEARCH_PHRASES.works_for).toContain("works at");
    expect(RELATION_SEARCH_PHRASES.selected).toContain("selected");
    expect(RELATION_SEARCH_PHRASES.rejected).toContain("rejected");
  });
});

/* ------------------------------------------------------------------ */
/*  narrowArtifactsByDaySummaries — temporal narrowing                 */
/* ------------------------------------------------------------------ */

describe("narrowArtifactsByDaySummaries", () => {
  test("narrows the candidate surface through day summary evidence membership", () => {
    const result = narrowArtifactsByDaySummaries({
      artifactIds: ["art-1", "art-2", "art-3"],
      daySummaries: [
        { dateKey: "2026-04-06", status: "complete", evidenceIds: ["art-1", "art-9"] }
      ]
    });
    expect(result.narrowedArtifactIds).toEqual(["art-1"]);
    expect(result.summariesMatched).toBe(1);
  });

  test("no day summary match safely yields an empty narrowing", () => {
    const result = narrowArtifactsByDaySummaries({
      artifactIds: ["art-1", "art-2"],
      daySummaries: [
        { dateKey: "2026-04-06", status: "complete", evidenceIds: ["art-9"] }
      ]
    });
    expect(result.narrowedArtifactIds).toEqual([]);
    expect(result.summariesMatched).toBe(1);
  });

  test("non-complete or evidence-less summaries never narrow", () => {
    expect(narrowArtifactsByDaySummaries({
      artifactIds: ["art-1"],
      daySummaries: [{ dateKey: "2026-04-06", status: "stale", evidenceIds: ["art-1"] }]
    }).narrowedArtifactIds).toEqual([]);
    expect(narrowArtifactsByDaySummaries({
      artifactIds: ["art-1"],
      daySummaries: [{ dateKey: "2026-04-06", status: "complete", evidenceIds: [] }]
    }).summariesMatched).toBe(0);
  });

  test("empty temporal context produces an empty narrowing", () => {
    expect(narrowArtifactsByDaySummaries({}).narrowedArtifactIds).toEqual([]);
  });

  test("deterministic: identical input -> identical narrowing", () => {
    const input = {
      artifactIds: ["art-1", "art-2"],
      daySummaries: [{ dateKey: "2026-04-06", status: "complete", evidenceIds: ["art-1"] }]
    };
    expect(JSON.stringify(narrowArtifactsByDaySummaries(input)))
      .toBe(JSON.stringify(narrowArtifactsByDaySummaries(input)));
  });
});

/* ------------------------------------------------------------------ */
/*  classifyUnknownSearch — the honest result contract                 */
/* ------------------------------------------------------------------ */

describe("classifyUnknownSearch", () => {
  test("no windows -> no_evidence_found; UNKNOWN remains UNKNOWN", () => {
    const result = classifyUnknownSearch({ subject: "Alice", relation: "works_for", windows: [] });
    expect(result.state).toBe("no_evidence_found");
    expect(result.candidates).toEqual([]);
    expect(result.artifactIds).toEqual([]);
  });

  test("matched windows without a candidate -> ambiguous, never a guess", () => {
    const result = classifyUnknownSearch({
      subject: "Alice",
      relation: "works_for",
      windows: [{ artifactId: "art-1", excerpt: "Alice is a person we should track." }]
    });
    expect(result.state).toBe("ambiguous");
    expect(result.candidates).toEqual([]);
    expect(result.artifactIds).toEqual(["art-1"]);
  });

  test("exactly one candidate -> evidence_found with canonical refs", () => {
    const result = classifyUnknownSearch({
      subject: "Alice",
      relation: "works_for",
      windows: [
        { artifactId: "art-1", excerpt: "Alice works for Acme and handles billing." },
        { artifactId: "art-2", excerpt: "No mention here." }
      ]
    });
    expect(result.state).toBe("evidence_found");
    expect(result.candidates).toEqual(["acme"]);
    // All matched artifacts are referenced; only the candidate window resolves.
    expect(result.artifactIds).toEqual(["art-1", "art-2"]);
  });

  test("multiple distinct candidates -> conflicting, resolution is never forced", () => {
    const result = classifyUnknownSearch({
      subject: "Alice",
      relation: "works_for",
      windows: [
        { artifactId: "art-1", excerpt: "Alice works for Acme." },
        { artifactId: "art-2", excerpt: "Alice works at Beta." }
      ]
    });
    expect(result.state).toBe("conflicting");
    expect(result.candidates).toEqual(["acme", "beta"]);
    expect(result.artifactIds).toEqual(["art-1", "art-2"]);
  });

  test("artifact ids are deduplicated across windows", () => {
    const result = classifyUnknownSearch({
      subject: "Alice",
      relation: "works_for",
      windows: [
        { artifactId: "art-1", excerpt: "Alice works for Acme." },
        { artifactId: "art-1", excerpt: "Alice works for Acme again." }
      ]
    });
    expect(result.artifactIds).toEqual(["art-1"]);
    expect(result.candidates).toEqual(["acme"]);
  });

  test("classification is deterministic: identical input -> identical output", () => {
    const input = {
      subject: "Alice",
      relation: "works_for",
      windows: [{ artifactId: "art-1", excerpt: "Alice works for Acme." }]
    };
    expect(JSON.stringify(classifyUnknownSearch(input))).toBe(JSON.stringify(classifyUnknownSearch(input)));
  });
});
