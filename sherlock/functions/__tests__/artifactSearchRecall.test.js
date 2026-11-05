const { buildNoEvidenceResponse, stripReasoningPreamble, compactSherlockAnswer } = require("../sherlockRetrievalResponse");

function firestoreMock({ artifactDocs = [], scanResultDocs = [], summaryDocs = [], timelineDocs = [] }) {
  const artifactsQuery = {
    where: jest.fn(() => artifactsQuery),
    get: jest.fn(async () => ({ docs: artifactDocs }))
  };
  const scanResultsQuery = {
    doc: jest.fn(() => ({ get: jest.fn(async () => ({ exists: false })) })),
    orderBy: jest.fn(() => scanResultsQuery),
    limit: jest.fn(() => scanResultsQuery),
    get: jest.fn(async () => ({ docs: scanResultDocs }))
  };
  const summariesQuery = {
    limit: jest.fn(() => summariesQuery),
    get: jest.fn(async () => ({ docs: summaryDocs }))
  };
  const timelineQuery = {
    limit: jest.fn(() => timelineQuery),
    get: jest.fn(async () => ({ docs: timelineDocs }))
  };
  const subsystemMetric = { set: jest.fn(async () => {}) };
  const metricRef = {
    set: jest.fn(async () => {}),
    collection: jest.fn(() => ({ doc: jest.fn(() => subsystemMetric) }))
  };
  const projectDoc = {
    collection: jest.fn((name) => {
      if (name === "artifacts") return artifactsQuery;
      if (name === "scanResults") return scanResultsQuery;
      if (name === "temporalSummaries") return summariesQuery;
      if (name === "timelineEvents") return timelineQuery;
      if (name === "state") return { doc: jest.fn(() => metricRef) };
      throw new Error(`Unexpected collection ${name}`);
    })
  };
  const projectsCollection = { doc: jest.fn(() => projectDoc) };
  const userDoc = { collection: jest.fn(() => projectsCollection) };
  const usersCollection = { doc: jest.fn(() => userDoc) };
  const db = { collection: jest.fn(() => usersCollection) };

  return { db, artifactsQuery, scanResultsQuery, summariesQuery, timelineQuery };
}

function loadSearchModule(db) {
  jest.doMock("firebase-admin/firestore", () => ({
    getFirestore: () => db,
    FieldValue: { increment: jest.fn(), serverTimestamp: jest.fn() },
    Timestamp: { fromDate: (d) => ({ toDate: () => d, toMillis: () => d.getTime() }) }
  }));
  return require("../ingestion/artifactSearch");
}

describe("Ask Sherlock retrieval recall", () => {
  beforeEach(() => {
    jest.resetModules();
    jest.clearAllMocks();
  });

  describe("expandQueryTerms", () => {
    test("extracts the entity first and expands only its aliases", () => {
      const { expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("When did I start working on the ARC?");

      // Intent terms come from the rest of the question
      expect(expansion.terms).toContain("arc");
      expect(expansion.terms).toContain("start");
      expect(expansion.terms).toContain("working");

      // Entity aliases expand ONLY the recognized entity — the required set
      expect(expansion.variants).toEqual(expect.arrayContaining([
        "ARC", "ARCA", "Arca", "Arca engine", "ARCHE", "ARCHE repo", "ARCHETRON"
      ]));
      expect(expansion.entityAliases).toEqual(expect.arrayContaining(["ARC", "ARCA", "ARCHETRON"]));

      // Never fabricate aliases from verbs/temporal words/filler
      const allVariants = expansion.variants.join(" ").toLowerCase();
      expect(allVariants).not.toContain("starta");
      expect(allVariants).not.toContain("starte");
      expect(allVariants).not.toContain("starthe");
      expect(allVariants).not.toContain("starton");
      expect(allVariants).not.toContain("startetron");
      expect(allVariants).not.toContain("start");
      expect(allVariants).not.toContain("working");
      expect(allVariants).not.toContain("when");

      // Lowercase matching terms include the alias drift forms
      expect(expansion.expandedTerms).toEqual(expect.arrayContaining(["arca", "arche", "archetron", "arc engine"]));
      expect(expansion.entityTerms).toEqual(expect.arrayContaining(["arca", "arche", "archetron"]));

      // Temporal phrases are a separate diagnostic group
      expect(expansion.temporalPhrases).toEqual(expect.arrayContaining([
        "started working", "first started", "started over", "built the wrong way", "new repo"
      ]));
      expect(expansion.phrases).toContain("started working");
      expect(expansion.phrases).toContain("project start");
    });

    test("survives punctuation: ARC? and ARCA engine are recognized", () => {
      const { expandQueryTerms } = require("../ingestion/artifactSearch");
      const withPunctuation = expandQueryTerms("When did I start working on the ARC?");
      expect(withPunctuation.variants).toEqual(expect.arrayContaining(["ARC", "ARCA", "ARCHE", "ARCHETRON"]));

      const arcaQuery = expandQueryTerms("When did we build the ARCA engine?");
      expect(arcaQuery.variants).toEqual(expect.arrayContaining(["ARCA", "Arca", "Arca engine", "ARCHE"]));

      const archetronQuery = expandQueryTerms("ARCHETRON origin");
      expect(archetronQuery.variants).toEqual(expect.arrayContaining(["ARCHETRON", "ARC", "ARCA", "ARCHE"]));
    });

    test("is safe for empty and non-ARC queries", () => {
      const { expandQueryTerms } = require("../ingestion/artifactSearch");
      expect(expandQueryTerms("").terms).toEqual([]);
      expect(expandQueryTerms("").variants).toEqual([]);
      const generic = expandQueryTerms("What happened during the Meridian release?");
      expect(generic.terms.length).toBeGreaterThan(0);
      // No recognized entity -> no fabricated aliases
      expect(generic.variants).toEqual([]);
      expect(generic.entityAliases).toEqual([]);
      expect(generic.phrases).toEqual(expect.arrayContaining(["started working"]));
    });
  });

  describe("searchArtifacts surfaces and expansion", () => {
    test("matches artifacts whose content uses alias naming (ARCHETRON) for query ARC", async () => {
      const artifactDocs = [{
        id: "a_archetron",
        data: () => ({
          sourceId: "source-archetron",
          title: "ARCHETRON planning session",
          extractedContent: "We scoped the ARCHETRON Intelligence engine work for this quarter.",
          createdAt: "2025-03-01T00:00:00.000Z"
        })
      }];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "ARC" });
      expect(result.artifacts).toHaveLength(1);
      expect(result.artifacts[0].artifactId).toBe("a_archetron");
      expect(result.artifacts[0].matchedContent).toContain("ARCHETRON");
      expect(result.queryInfo.variants).toEqual(expect.arrayContaining(["ARC", "ARCA", "ARCHE"]));
      expect(result.queryInfo.entityTerms).toEqual(expect.arrayContaining(["arc", "arca", "arche", "archetron"]));
      expect(result.stats.rawArtifactHits).toBe(1);
      expect(result.stats.messageBodyHits).toBe(1);
    });

    test("matches body-only text via the extractedContent surface", async () => {
      const artifactDocs = [{
        id: "a_body",
        data: () => ({
          sourceId: "source-body",
          title: "Notes",
          extractedContent: "Routine housekeeping. The ARCA engine was mentioned briefly, nothing more.",
          createdAt: "2025-02-15T00:00:00.000Z"
        })
      }];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "ARCA engine" });
      expect(result.artifacts).toHaveLength(1);
      expect(result.artifacts[0].artifactId).toBe("a_body");
    });

    test("ranks the start-history artifact above a weaker earlier match", async () => {
      const artifactDocs = [
        {
          id: "a_early",
          data: () => ({
            sourceId: "source-early",
            title: "ARC status notes",
            extractedContent: "We discussed the ARC project during the monthly sync. Housekeeping items were reviewed.",
            createdAt: "2025-03-01T00:00:00.000Z"
          })
        },
        {
          id: "a_kickoff",
          data: () => ({
            sourceId: "source-kickoff",
            title: "Kickoff message",
            extractedContent: "I started working on the ARC engine back in January. We call it the ARCA engine around here.",
            createdAt: "2025-02-01T00:00:00.000Z"
          })
        }
      ];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({
        uid: "u1",
        projectId: "p1",
        query: "when did I start working on the ARC",
        maxResults: 10
      });

      expect(result.artifacts).toHaveLength(2);
      // The kickoff artifact carries the start-history phrase plus the alias
      // ("ARCA") and must outrank the earlier arbitrary excerpt.
      expect(result.artifacts[0].artifactId).toBe("a_kickoff");
      expect(result.artifacts[0].matchedContent).toContain("started working");
    });

    test("raw artifact search runs entity aliases first — entity matches outrank intent-only matches", async () => {
      const artifactDocs = [
        {
          id: "a_intent_only",
          data: () => ({
            sourceId: "source-intent",
            title: "Daily log",
            extractedContent: "I started working on the dashboard layout that week. Started over twice before it looked right.",
            createdAt: "2025-02-20T00:00:00.000Z"
          })
        },
        {
          id: "a_entity_alias",
          data: () => ({
            sourceId: "source-entity",
            title: "Kickoff",
            extractedContent: "The ARCA engine was the name we settled on for the project.",
            createdAt: "2025-02-01T00:00:00.000Z"
          })
        }
      ];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({
        uid: "u1",
        projectId: "p1",
        query: "When did I start working on the ARC?",
        maxResults: 10
      });

      // Both match, but the entity-alias match must rank first even though the
      // intent-only artifact carries strong start-history language.
      expect(result.artifacts).toHaveLength(2);
      expect(result.artifacts[0].artifactId).toBe("a_entity_alias");
      expect(result.stats.rawArtifactHits).toBe(2);
    });

    test("reports raw artifact and message/body hit diagnostics separately", async () => {
      const artifactDocs = [
        {
          id: "a_body_hit",
          data: () => ({
            sourceId: "source-body",
            title: "Notes",
            extractedContent: "The ARCHETRON naming came up again during review.",
            createdAt: "2025-03-01T00:00:00.000Z"
          })
        },
        {
          id: "a_title_only",
          data: () => ({
            sourceId: "source-title",
            title: "ARCA engine budget",
            extractedContent: "Housekeeping items were reviewed.",
            createdAt: "2025-03-02T00:00:00.000Z"
          })
        }
      ];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "ARCA" });
      expect(result.stats.rawArtifactHits).toBe(2);
      // Only the artifact whose message/body content matched counts here
      expect(result.stats.messageBodyHits).toBe(1);
    });

    test("returns the searched date range for diagnostics", async () => {
      const artifactDocs = [
        { id: "a1", data: () => ({ sourceId: "s1", title: "First", extractedContent: "arc one", createdAt: "2025-01-05T00:00:00.000Z" }) },
        { id: "a2", data: () => ({ sourceId: "s2", title: "Second", extractedContent: "arc two", createdAt: "2025-06-30T12:00:00.000Z" }) }
      ];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts } = loadSearchModule(db);

      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "arc" });
      expect(result.dateRangeSearched).toEqual({
        from: "2025-01-05T00:00:00.000Z",
        to: "2025-06-30T12:00:00.000Z"
      });
    });

    test("returns an empty result for a query with no useful terms", async () => {
      const { db } = firestoreMock({});
      const { searchArtifacts } = loadSearchModule(db);
      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query: "   " });
      expect(result.artifacts).toEqual([]);
      expect(result.searchedCount).toBe(0);
    });
  });

  describe("extractEvidenceWindows with phrases and start-history boost", () => {
    test("boosts windows containing start-history language above arbitrary early excerpts", () => {
      const { extractEvidenceWindows, expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("when did I start working on the ARC");

      const content = [
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC ARC",
        "Later, I started working on the ARC and kicked things off with the ARCA engine."
      ].join(" ");

      const boosted = extractEvidenceWindows(content, expansion.expandedTerms, {
        contextChars: 300,
        maxWindows: 3,
        phrases: expansion.phrases,
        boostStartHistory: true
      });

      expect(boosted.length).toBeGreaterThan(0);
      expect(boosted[0].excerpt).toContain("started working");
      expect(boosted[0].matchedTerms).toContain("started working");

      // Evidence packet fields used by the ranked window merge
      for (const w of boosted) {
        expect(w).toHaveProperty("excerpt");
        expect(w).toHaveProperty("matchedTerms");
        expect(w).toHaveProperty("score");
        expect(w).toHaveProperty("startOffset");
        expect(w).toHaveProperty("endOffset");
      }
    });

    test("phrase matching surfaces multi-word signals without the boost", () => {
      const { extractEvidenceWindows, expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("When did I begin working on the ARCA engine?");
      const content = "Notes. The ARCA engine work began in earnest that winter. Nothing else here.";

      const windows = extractEvidenceWindows(content, expansion.expandedTerms, {
        contextChars: 200,
        maxWindows: 2,
        phrases: expansion.phrases
      });

      expect(windows.length).toBeGreaterThan(0);
      expect(windows[0].excerpt).toContain("ARCA");
    });
  });

  describe("whole-token ARC entity matching (no substring false positives)", () => {
    test("arc does not match inside architecture or Arcadia", () => {
      const { scoreText } = require("../ingestion/artifactSearch");
      expect(scoreText("The software architecture review", ["arc"])).toBe(0);
      expect(scoreText("We visited Arcadia that weekend", ["arc", "arca"])).toBe(0);
      expect(scoreText("ARCHETRON and the ARCA engine", ["arc", "arca", "arche", "archetron", "arc engine", "arca engine"]))
        .toBeGreaterThan(0);
    });

    test("arc still matches as a whole token", () => {
      const { scoreText } = require("../ingestion/artifactSearch");
      expect(scoreText("We call the project ARC", ["arc"])).toBe(1);
      expect(scoreText("ARCA engine work", ["arca"])).toBe(2);
      expect(scoreText("arche repo naming", ["arche"])).toBe(2);
    });

    test("extractEvidenceWindows does not emit windows for architecture", () => {
      const { extractEvidenceWindows } = require("../ingestion/artifactSearch");
      const windows = extractEvidenceWindows(
        "The architecture documentation covers the design.",
        ["arc", "arca", "arche", "archetron", "arc engine", "arca engine"],
        { contextChars: 100, maxWindows: 2 }
      );
      expect(windows).toEqual([]);
    });

    test("extractEvidenceWindows finds whole-token ARC and curated aliases", () => {
      const { extractEvidenceWindows } = require("../ingestion/artifactSearch");
      const windows = extractEvidenceWindows(
        "I started working on the ARC. Later the ARCHETRON repo and the ARCA engine were named.",
        ["arc", "arca", "arche", "archetron", "arc engine", "arca engine"],
        { contextChars: 120, maxWindows: 2 }
      );
      expect(windows.length).toBeGreaterThan(0);
      expect(windows[0].matchedTerms).toContain("arc");
    });

    test("curated ArchePersona alias is a recognized ARC alias", () => {
      const { expandQueryTerms, scoreText } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("When did ArchePersona start?");
      expect(expansion.entityTerms).toContain("archepersona");
      expect(scoreText("ArchePersona was founded in May", expansion.entityTerms)).toBeGreaterThan(0);
    });
  });

  describe("stripReasoningPreamble", () => {
    test("removes leading reasoning sentences", () => {
      expect(stripReasoningPreamble("We need to answer this. Let's examine the evidence. The ARC work began on 2026-05-11."))
        .toBe("The ARC work began on 2026-05-11.");
    });

    test("strips the second-pass live reasoning patterns", () => {
      expect(stripReasoningPreamble("The user is asking when the ARC started. We need to find the earliest evidence. Let's examine the summaries. The earliest precise evidence is early March 2026."))
        .toBe("The earliest precise evidence is early March 2026.");
      expect(stripReasoningPreamble("Let's compute the start date from the timeline. The work began roughly March 9–15, 2026."))
        .toBe("The work began roughly March 9–15, 2026.");
      expect(stripReasoningPreamble("Evidence [1] shows a milestone on 2026-W11. Evidence [2] is a later note. The project started in week 11 of 2026."))
        .toBe("The project started in week 11 of 2026.");
      expect(stripReasoningPreamble("The user asked when work began. We need to find the first commit. The first commit was 2026-03-09."))
        .toBe("The first commit was 2026-03-09.");
    });

    test("preserves findings that start after any preamble", () => {
      const stripped = stripReasoningPreamble(
        "We need to find the start date. The earliest precise evidence is early March 2026 (2026-W11, roughly March 9–15). Confidence is moderate; the uncertainty reflects missing timestamps on some records."
      );
      expect(stripped).toContain("earliest precise evidence is early March 2026");
      expect(stripped).toContain("2026-W11");
      expect(stripped).toContain("Confidence");
      expect(stripped).toContain("uncertainty");
      expect(stripped).not.toContain("We need to find");
    });

    test("keeps a direct answer untouched", () => {
      expect(stripReasoningPreamble("You started working on the ARC on 2026-05-11."))
        .toBe("You started working on the ARC on 2026-05-11.");
    });

    test("does not strip multi-sentence answers whose first sentence is a finding", () => {
      const answer = "The earliest precise evidence is 2026-05-11. Architecture mentions were excluded as false positives.";
      expect(stripReasoningPreamble(answer)).toBe(answer);
    });

    test("returns the original when stripping would leave nothing usable", () => {
      const original = "We need to answer this.";
      expect(stripReasoningPreamble(original)).toBe(original);
    });
  });

  describe("compactSherlockAnswer", () => {
    test("keeps a short answer untouched", () => {
      const answer = "Around March 9–15, 2026. The earliest supported evidence is the 2026-W11 summary. I did not find an exact start day.";
      expect(compactSherlockAnswer(answer)).toBe(answer);
    });

    test("compresses a long reasoning walkthrough to answer + support + uncertainty", () => {
      const long = [
        "Around March 9–15, 2026.",
        "The earliest supported evidence I found is the 2026-W11 summary, with March 2026 summaries showing ARC/ARCHE work already underway.",
        "I did not find an exact start day.",
        "Evidence [1] shows a milestone.",
        "Evidence [2] is a later note that references the same thread.",
        "We can then trace the chain forward through the remaining summaries, confirming each step before moving to the next one."
      ].join(" ");
      const compact = compactSherlockAnswer(long);
      expect(compact).toContain("Around March 9–15, 2026");
      expect(compact).toContain("earliest supported evidence");
      expect(compact).toContain("did not find an exact start day");
      expect(compact).not.toContain("Evidence [1]");
      expect(compact).not.toContain("We can then trace");
    });

    test("applied after preamble stripping yields the required format", () => {
      const raw = [
        "We need to find the start date.",
        "Let's examine the summaries.",
        "Around March 9–15, 2026.",
        "The earliest supported evidence is the 2026-W11 summary.",
        "Evidence [1] confirms this.",
        "Evidence [2] is a later note."
      ].join(" ");
      const final = compactSherlockAnswer(stripReasoningPreamble(raw));
      expect(final).toBe(
        "Around March 9–15, 2026. The earliest supported evidence is the 2026-W11 summary."
      );
    });

    test("returns the original when compression would leave nothing usable", () => {
      const terse = "Maybe.";
      expect(compactSherlockAnswer(terse)).toBe(terse);
    });
  });

  describe("no-answer diagnostic format", () => {
    test("includes searched count, date range, variants, and insufficient evidence confidence", () => {
      const built = buildNoEvidenceResponse({
        searchedCount: 412,
        dateRangeSearched: { from: "2024-01-01T00:00:00.000Z", to: "2026-07-31T00:00:00.000Z" },
        variants: ["arc", "arca", "arche", "archetron", "arc engine"]
      });

      expect(built.response).toContain("412 artifacts");
      expect(built.response).toContain("2024-01-01 to 2026-07-31");
      expect(built.response).toContain("Query variants searched: arc, arca, arche, archetron, arc engine");
      expect(built.response).toContain("Retrieved hits: 0");
      expect(built.response).toContain("Confidence: insufficient evidence");
      expect(built.confidence.level).toBe("insufficient");
    });

    test("proves the correct entity aliases were searched when hits are zero", () => {
      const built = buildNoEvidenceResponse({
        searchedCount: 946,
        dateRangeSearched: null,
        variants: ["ARC", "ARCA", "Arca", "ARCA engine", "Arca engine", "ARCHE", "ARCHE repo",
          "Arche", "ARCHETRON", "Archetron", "ARCHETRON Intelligence", "Archetron Intelligence"]
      });

      // The acceptance alias set must be visible in the diagnostic text
      expect(built.response).toContain("Query variants searched:");
      expect(built.response).toContain("ARC");
      expect(built.response).toContain("ARCA");
      expect(built.response).toContain("Arca");
      expect(built.response).toContain("Arca engine");
      expect(built.response).toContain("ARCHE");
      expect(built.response).toContain("ARCHE repo");
      expect(built.response).toContain("ARCHETRON");
      // Fabricated temporal variants must never appear
      expect(built.response).not.toMatch(/starta|starte|starthe|starton|startetron/);
    });

    test("never claims high confidence from the absence of matches", () => {
      const built = buildNoEvidenceResponse({ searchedCount: 0, dateRangeSearched: null, variants: [] });
      expect(built.response).not.toMatch(/Confidence:\s*High/i);
      expect(built.response).not.toContain("Sources: none");
      expect(built.response).toContain("Confidence: insufficient evidence");
    });

    test("retrieval miss is uncertainty, never an absence assertion", () => {
      const built = buildNoEvidenceResponse({ searchedCount: 25, dateRangeSearched: null, variants: [] });
      expect(built.response).not.toMatch(/records do not state/i);
      expect(built.response).not.toMatch(/no selection was finalized/i);
      expect(built.response).not.toMatch(/proves? .* did not happen/i);
      expect(built.response).toContain("did not find evidence for that");
      expect(built.confidence.level).toBe("insufficient");
    });
  });

  describe("explicit decision retrieval (Phase 3 regression)", () => {
    const DECISION_CONVERSATION = [
      "Monday — name brainstorming.",
      "I keep coming back to 'Second Rise' but let me sleep on it.",
      "Crumb Together was suggested too but my sister rejected it.",
      "Okay, decided: Second Rise it is.",
      "Tuesday — location hunt.",
      "Portland has a few good spots. Looking at Sellwood and Hawthorne.",
      "Going with the Sellwood spot."
    ].join("\n");

    test("decision question expands generic decision vocabulary", () => {
      const { expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("What did they name the business and which name was rejected?");
      expect(expansion.decisionTerms).toEqual(expect.arrayContaining(["decided", "decide", "choice", "chose", "selected", "picked", "settled", "rejected", "final"]));
      expect(expansion.decisionPhrases).toEqual(expect.arrayContaining(["going with", "settled on", "decided on"]));
      expect(expansion.expandedTerms).not.toEqual(expect.arrayContaining(expansion.decisionTerms));
    });

    test("non-decision questions (ARC regression) produce no decision expansion", () => {
      const { expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("when did i start working on the ARC?");
      expect(expansion.decisionTerms).toEqual([]);
      expect(expansion.decisionPhrases).toEqual([]);
    });

    test("explicit decided statement is retrievable from canonical content", async () => {
      const artifactDocs = [{
        id: "a_bakery",
        data: () => ({
          sourceId: "source-bakery",
          title: "Bakery planning",
          extractedContent: DECISION_CONVERSATION,
          createdAt: "2026-01-10T00:00:00.000Z"
        })
      }];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts, extractEvidenceWindows, expandQueryTerms } = loadSearchModule(db);

      const query = "What did they name the business and which name was rejected?";
      const expansion = expandQueryTerms(query);
      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query, maxResults: 10 });
      expect(result.artifacts.length).toBeGreaterThan(0);

      const content = result.artifacts[0]._fullContent || result.artifacts[0].extractedContent || DECISION_CONVERSATION;
      const windows = extractEvidenceWindows(content, expansion.expandedTerms, {
        phrases: expansion.phrases,
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases
      });
      const joined = windows.map((w) => w.excerpt).join("\n");
      expect(joined).toContain("decided");
      expect(joined).toContain("Second Rise");
    });

    test("explicit going with statement is retrievable", async () => {
      const artifactDocs = [{
        id: "a_location",
        data: () => ({
          sourceId: "source-location",
          title: "Location hunt",
          extractedContent: DECISION_CONVERSATION,
          createdAt: "2026-01-11T00:00:00.000Z"
        })
      }];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts, extractEvidenceWindows, expandQueryTerms } = loadSearchModule(db);

      const query = "Which location did they choose?";
      const expansion = expandQueryTerms(query);
      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query, maxResults: 10 });
      expect(result.artifacts.length).toBeGreaterThan(0);

      const content = result.artifacts[0]._fullContent || result.artifacts[0].extractedContent || DECISION_CONVERSATION;
      const windows = extractEvidenceWindows(content, expansion.expandedTerms, {
        phrases: expansion.phrases,
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases
      });
      const joined = windows.map((w) => w.excerpt).join("\n");
      expect(joined).toContain("Going with the Sellwood spot");
    });

    test("selected and rejected alternatives remain distinguishable in the evidence", async () => {
      const { extractEvidenceWindows, expandQueryTerms } = require("../ingestion/artifactSearch");
      const expansion = expandQueryTerms("What did they name the business and which name was rejected?");
      const windows = extractEvidenceWindows(DECISION_CONVERSATION, expansion.expandedTerms, {
        phrases: expansion.phrases,
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases,
        contextChars: 400
      });
      const joined = windows.map((w) => w.excerpt).join("\n");
      // Selected name appears with the explicit decision language...
      expect(joined).toContain("Second Rise");
      expect(joined).toContain("decided");
      // ...and the rejected alternative appears with its rejection context.
      expect(joined).toContain("Crumb Together");
      expect(joined).toContain("rejected");
    });

    test("summary miss falls through to canonical evidence (windows extracted from canonical content)", async () => {
      // No summary surface exists for this case; retrieval must descend to the
      // canonical artifact content and still surface the decision sentence.
      const artifactDocs = [{
        id: "a_decision",
        data: () => ({
          sourceId: "source-decision",
          title: "Decision log",
          extractedContent: "Earlier we weighed options. Okay, decided: Second Rise it is.",
          createdAt: "2026-01-12T00:00:00.000Z"
        })
      }];
      const { db } = firestoreMock({ artifactDocs });
      const { searchArtifacts, extractEvidenceWindows, expandQueryTerms } = loadSearchModule(db);
      const query = "What name did they decide on?";
      const expansion = expandQueryTerms(query);
      const result = await searchArtifacts({ uid: "u1", projectId: "p1", query, maxResults: 10 });
      expect(result.artifacts.length).toBeGreaterThan(0);
      const content = result.artifacts[0]._fullContent || result.artifacts[0].extractedContent || "Earlier we weighed options. Okay, decided: Second Rise it is.";
      const windows = extractEvidenceWindows(content, expansion.expandedTerms, {
        phrases: expansion.phrases,
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases
      });
      expect(windows.map((w) => w.excerpt).join("\n")).toContain("decided: Second Rise it is");
    });
  });
});
