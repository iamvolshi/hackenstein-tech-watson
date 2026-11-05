jest.mock("firebase-admin/firestore", () => ({
  getFirestore: jest.fn(),
  FieldValue: { serverTimestamp: jest.fn(() => "TS") }
}));
jest.mock("../artifactReader", () => ({
  readProjectArtifacts: jest.fn(),
  selectArtifactFirstRecords: jest.fn((records) => records),
  recordCompatibilityUsage: jest.fn(async () => {})
}));

const { getFirestore } = require("firebase-admin/firestore");
const {
  INTENT_FIRST_MENTION,
  INTENT_ORIGIN,
  detectTemporalOriginIntent,
  extractOriginSubject
} = require("../temporalOriginIntent");
const {
  findOccurrencesInText,
  classifyOriginContext,
  orderOccurrences,
  occurrencesFromCandidates,
  lookupEarliestOccurrence
} = require("../earliestOccurrenceSearch");

describe("detectTemporalOriginIntent", () => {
  test("first-mention patterns -> first_mention", () => {
    expect(detectTemporalOriginIntent("when did i first mention arc?").intent).toBe(INTENT_FIRST_MENTION);
    expect(detectTemporalOriginIntent("what is the earliest mention of Sherlock?").intent).toBe(INTENT_FIRST_MENTION);
    expect(detectTemporalOriginIntent("when was arc first mentioned?").intent).toBe(INTENT_FIRST_MENTION);
    expect(detectTemporalOriginIntent("when did erie first show up?").intent).toBe(INTENT_ORIGIN);
  });

  test("origin/start patterns -> origin", () => {
    expect(detectTemporalOriginIntent("when did i start working on the arc?").intent).toBe(INTENT_ORIGIN);
    expect(detectTemporalOriginIntent("when did arc start?").intent).toBe(INTENT_ORIGIN);
    expect(detectTemporalOriginIntent("when was the arc created?").intent).toBe(INTENT_ORIGIN);
    expect(detectTemporalOriginIntent("when did we begin discussing chronos?").intent).toBe(INTENT_ORIGIN);
  });

  test("non-origin questions -> null", () => {
    expect(detectTemporalOriginIntent("what happened in 2026?")).toBeNull();
    expect(detectTemporalOriginIntent("why did the export fail?")).toBeNull();
    expect(detectTemporalOriginIntent("")).toBeNull();
  });

  test("subject extraction ignores question words and stopwords", () => {
    expect(extractOriginSubject("when did i start working on the arc?")).toBe("arc");
    expect(extractOriginSubject("when did arc start?")).toBe("arc");
    expect(extractOriginSubject("when was erie created?")).toBe("erie");
    expect(extractOriginSubject("when did we begin discussing chronos?")).toBe("chronos");
    expect(extractOriginSubject("what is the earliest mention of Sherlock?")).toBe("sherlock");
  });
});

describe("findOccurrencesInText", () => {
  test("case-insensitive matching", () => {
    const found = findOccurrencesInText("We started ARC today. Arc is also used later. arc again.", ["arc"]);
    expect(found.length).toBe(1);
    expect(found[0].index).toBeGreaterThan(0);
    expect(found[0].matchedText).toBe("ARC");
  });

  test("word boundaries: 'architecture' never matches 'arc'", () => {
    expect(findOccurrencesInText("the architecture and the archetype", ["arc"])).toEqual([]);
    expect(findOccurrencesInText("the architecture and the archetype and ARC", ["arc"]).length).toBe(1);
  });

  test("absent term -> no occurrences", () => {
    expect(findOccurrencesInText("nothing here", ["arc"])).toEqual([]);
    expect(findOccurrencesInText("", ["arc"])).toEqual([]);
  });
});

describe("classifyOriginContext", () => {
  test("prior-activity references are never reported as starts", () => {
    expect(classifyOriginContext("I've been working on ARC for six months.")).toBe("PRIOR_ACTIVITY_REFERENCED");
    expect(classifyOriginContext("We have been using ARC since April.")).toBe("PRIOR_ACTIVITY_REFERENCED");
  });

  test("active-beginning cues -> START_SUPPORTED", () => {
    expect(classifyOriginContext("We started the ARC project today.")).toBe("START_SUPPORTED");
    expect(classifyOriginContext("ARC was created this week.")).toBe("START_SUPPORTED");
  });

  test("no cue -> AMBIGUOUS", () => {
    expect(classifyOriginContext("ARC appears in this report.")).toBe("AMBIGUOUS");
  });
});

describe("orderOccurrences", () => {
  test("canonical chronological order, stable identity tie-break", () => {
    const { dated } = orderOccurrences([
      { artifactId: "b", timestampMs: 2000 },
      { artifactId: "a", timestampMs: 2000 },
      { artifactId: "c", timestampMs: 1000 }
    ]);
    expect(dated.map((o) => o.artifactId)).toEqual(["c", "a", "b"]);
  });

  test("undated evidence is separated and never earliest", () => {
    const { dated, undated } = orderOccurrences([
      { artifactId: "late", timestampMs: 5000 },
      { artifactId: "undated-1", timestampMs: null },
      { artifactId: "early", timestampMs: 1000 }
    ]);
    expect(dated.map((o) => o.artifactId)).toEqual(["early", "late"]);
    expect(undated.map((o) => o.artifactId)).toEqual(["undated-1"]);
  });
});

describe("occurrencesFromCandidates — ingestion order vs event time", () => {
  test("newer evidence ingested first never wins over older canonical time", () => {
    const candidates = [
      // Ingested (listed) FIRST but chronologically LATER:
      { artifactId: "art-new", sourceId: "s1", terms: ["arc"], timestampInfo: { timestampMs: Date.parse("2026-05-16T09:00:00Z") }, content: "ARC mentioned here." },
      // Ingested LAST but chronologically EARLIEST:
      { artifactId: "art-old", sourceId: "s2", terms: ["arc"], timestampInfo: { timestampMs: Date.parse("2026-01-10T09:00:00Z") }, content: "The arc was first discussed." }
    ];
    const { dated } = occurrencesFromCandidates(candidates);
    expect(dated[0].artifactId).toBe("art-old");
    expect(dated[0].context).toMatch(/first discussed/);
  });

  test("undated candidate never becomes earliest", () => {
    const { dated, undated } = occurrencesFromCandidates([
      { artifactId: "art-undated", terms: ["arc"], timestampInfo: null, content: "ARC here but no date." },
      { artifactId: "art-dated", terms: ["arc"], timestampInfo: { timestampMs: 1000 }, content: "ARC dated." }
    ]);
    expect(dated.map((o) => o.artifactId)).toEqual(["art-dated"]);
    expect(undated.map((o) => o.artifactId)).toEqual(["art-undated"]);
  });
});

describe("lookupEarliestOccurrence (chronological scan)", () => {
  const { readProjectArtifacts } = require("../artifactReader");

  function memDb(seed = []) {
    const docs = new Map(seed.map((s) => [s.path, { ...s.data, id: s.path.split("/").pop() }]));
    const dataOf = (k) => { const d = { ...docs.get(k) }; delete d.id; return d; };
    function matches(doc, field, value) {
      const parts = String(field).split(".");
      let v = doc;
      for (const part of parts) {
        if (v === null || v === undefined) return false;
        v = v[part];
      }
      return v === value;
    }
    function collRef(path) {
      const depth = path.split("/").length + 1;
      const childPaths = () => [...docs.keys()].filter((k) => k.startsWith(`${path}/`) && k.split("/").length === depth);
      const toDoc = (k) => ({ id: docs.get(k).id, data: () => dataOf(k) });
      return {
        path,
        doc(id) {
          const inner = `${path}/${id}`;
          return {
            path: inner,
            id,
            async get() {
              const d = docs.get(inner);
              return d ? { exists: true, data: () => dataOf(inner) } : { exists: false };
            },
            collection(name) { return collRef(`${inner}/${name}`); }
          };
        },
        limit() { return this; },
        where(field, op, value) {
          return {
            path,
            limit() { return this; },
            async get() {
              const out = childPaths().filter((k) => matches(docs.get(k), field, value)).map(toDoc);
              return { docs: out, size: out.length };
            }
          };
        },
        async get() {
          const out = childPaths().map(toDoc);
          return { docs: out, size: out.length };
        }
      };
    }
    return { db: { collection: (name) => collRef(name) } };
  }

  const UID = "u1";
  const PID = "P1";
  const P = `users/${UID}/projects/${PID}`;

  test("resolves the earliest dated occurrence in canonical chronological order", async () => {
    readProjectArtifacts.mockResolvedValue([
      // Ingested FIRST but chronologically LATER:
      { id: "art-new", data: { occurredAt: "2026-05-16T09:00:00.000Z", extractedContent: "ARC mentioned again later." } },
      // Ingested LAST but chronologically EARLIEST:
      { id: "art-old", data: { occurredAt: "2026-01-10T09:00:00.000Z", extractedContent: "The arc was first discussed today." } }
    ]);
    const mem = memDb([
      { path: `${P}/nounManifests/_meta`, data: { shards: [] } }
    ]);
    getFirestore.mockReturnValue(mem.db);
    // first_mention keeps the deterministic LEXICAL ordering semantics.
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "first_mention" });
    expect(result.occurrences.dated[0].artifactId).toBe("art-old");
    expect(result.occurrences.dated[0].timestamp).toBe("2026-01-10T09:00:00.000Z");
    expect(result.occurrences.dated[0].context).toMatch(/first discussed/);
    expect(result.hydrations).toBe(2);
  });

  test("manifest miss still scans chronologically (authoritative pass)", async () => {
    readProjectArtifacts.mockResolvedValue([
      { id: "art-a", data: { occurredAt: "2026-02-01T09:00:00.000Z", extractedContent: "No mention." } },
      { id: "art-b", data: { occurredAt: "2026-01-01T09:00:00.000Z", extractedContent: "ARC appears here first." } }
    ]);
    const mem = memDb([
      { path: `${P}/nounManifests/_meta`, data: { shards: [] } }
    ]);
    getFirestore.mockReturnValue(mem.db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"] });
    expect(result.surface).toBe("noun_manifest_miss");
    expect(result.occurrences.dated[0].artifactId).toBe("art-b");
  });

  test("undated matching evidence is never 'earliest' and is reported separately", async () => {
    // Only-undated corpus: matches are reported as undated, never dated.
    readProjectArtifacts.mockResolvedValue([
      { id: "art-undated", data: { extractedContent: "ARC with no date." } }
    ]);
    const mem = memDb([{ path: `${P}/nounManifests/_meta`, data: { shards: [] } }]);
    getFirestore.mockReturnValue(mem.db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"] });
    expect(result.occurrences.dated).toEqual([]);
    expect(result.occurrences.undated.map((o) => o.artifactId)).toEqual(["art-undated"]);

    // Dated + undated: the undated match is scanned (bounded expansion) but
    // can never become the earliest dated occurrence.
    readProjectArtifacts.mockResolvedValue([
      { id: "art-undated", data: { extractedContent: "ARC with no date." } },
      { id: "art-dated", data: { occurredAt: "2026-03-01T09:00:00.000Z", extractedContent: "ARC dated." } }
    ]);
    const result2 = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"] });
    expect(result2.occurrences.dated.map((o) => o.artifactId)).toEqual(["art-dated"]);
    expect(result2.occurrences.undated.map((o) => o.artifactId)).toEqual(["art-undated"]);
  });

  test("no match -> zero occurrences, no hallucination", async () => {
    readProjectArtifacts.mockResolvedValue([
      { id: "art-a", data: { occurredAt: "2026-01-01T09:00:00.000Z", extractedContent: "nothing relevant." } }
    ]);
    const mem = memDb([{ path: `${P}/nounManifests/_meta`, data: { shards: [] } }]);
    getFirestore.mockReturnValue(mem.db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"] });
    expect(result.occurrences.dated).toEqual([]);
    expect(result.occurrences.undated).toEqual([]);
  });

  test("no terms -> empty report", async () => {
    const mem = memDb([]);
    getFirestore.mockReturnValue(mem.db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: [] });
    expect(result.occurrences.dated).toEqual([]);
  });
});

describe("contextual relevance (origin intent)", () => {
  const UID = "u1";
  const PID = "P1";
  const { readProjectArtifacts } = require("../artifactReader");
  function record(id, iso, content) {
    return { id, data: { occurredAt: iso, extractedContent: content } };
  }
  function emptyMem() {
    const docs = new Map();
    function collRef(path) {
      const depth = path.split("/").length + 1;
      const childPaths = () => [...docs.keys()].filter((k) => k.startsWith(`${path}/`) && k.split("/").length === depth);
      const toDoc = (k) => ({ id: docs.get(k).id, data: () => ({ ...docs.get(k) }) });
      return {
        path,
        doc(id) {
          const inner = `${path}/${id}`;
          return { id, async get() { return { exists: false }; }, collection(name) { return collRef(`${inner}/${name}`); } };
        },
        limit() { return this; },
        where() { return { limit() { return this; }, async get() { return { docs: [], size: 0 }; } }; },
        async get() { return { docs: childPaths().map(toDoc), size: 0 }; }
      };
    }
    return { db: { collection: (name) => collRef(name) } };
  }

  test("common-noun usage before project usage: earlier rejected, project accepted", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("forge-metal", "2026-01-01T09:00:00.000Z", "We need to forge the metal into a blade."),
      record("forge-project", "2026-03-01T09:00:00.000Z", "I started working on FORGE yesterday.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["forge"], intent: "origin" });
    expect(result.occurrences.dated[0].artifactId).toBe("forge-project");
    expect(result.lexicalOccurrenceCount).toBe(2);
    expect(result.rejectedCandidates.map((c) => c.evidenceId)).toEqual(["forge-metal"]);
    expect(result.rejectedCandidates[0].reason).toBe("common_noun_context");
  });

  test("20 irrelevant before 1 relevant: search does not stop at 3 strings", async () => {
    const records = [];
    for (let i = 0; i < 20; i++) {
      records.push(record(`bridge-common-${i}`, `2026-01-${String((i % 27) + 1).padStart(2, "0")}T09:00:00.000Z`, "We crossed the bridge again."));
    }
    records.push(record("bridge-project", "2026-03-01T09:00:00.000Z", "We started building Bridge today."));
    readProjectArtifacts.mockResolvedValue(records);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["bridge"], intent: "origin" });
    expect(result.occurrences.dated[0].artifactId).toBe("bridge-project");
    expect(result.rejectedOccurrenceCount).toBeGreaterThanOrEqual(20);
    expect(result.lexicalOccurrenceCount).toBe(21);
  });

  test("lowercase project works: 'working on arc' is RELEVANT without capitalization", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-lower", "2026-02-01T09:00:00.000Z", "I have been working on arc for a while now.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    expect(result.occurrences.dated[0].artifactId).toBe("arc-lower");
    expect(result.rejectedOccurrenceCount).toBe(0);
  });

  test("uppercase common noun is still rejected: 'ARC SHAPE' context", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-shape", "2026-02-01T09:00:00.000Z", "The heading reads ARC SHAPE in the graphics manual.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    expect(result.occurrences.dated).toEqual([]);
    expect(result.rejectedCandidates[0].reason).toBe("common_noun_context");
  });

  test("ambiguous contexts are stashed and resolved by one bounded disambiguation call", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-amb1", "2026-02-01T09:00:00.000Z", "ARC is getting interesting."),
      record("arc-amb2", "2026-02-02T09:00:00.000Z", "More thoughts on arc today.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const resolveAmbiguous = jest.fn(async ({ candidates }) => ["arc-amb1"]);
    const result = await lookupEarliestOccurrence({
      uid: UID, projectId: PID, terms: ["arc"], intent: "origin", resolveAmbiguous
    });
    expect(resolveAmbiguous).toHaveBeenCalledTimes(1);
    expect(result.disambiguationModelCalls).toBe(1);
    expect(result.contextualDisambiguation).toBe(true);
    expect(result.occurrences.dated[0].artifactId).toBe("arc-amb1");
  });

  test("budget exhaustion without a relevant candidate falls back honestly", async () => {
    const records = [];
    for (let i = 0; i < 15; i++) {
      records.push(record(`arc-common-${i}`, `2026-01-${String((i % 27) + 1).padStart(2, "0")}T09:00:00.000Z`, "The arc of the design looks fine."));
    }
    readProjectArtifacts.mockResolvedValue(records);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    expect(result.occurrences.dated).toEqual([]);
    expect(result.rejectedOccurrenceCount).toBe(15);
  });

  test("Jan 1 common-noun arc rejected; Feb 10 project arc is the documented start", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-logo", "2026-01-01T09:00:00.000Z", "Make the logo into an arc for the banner."),
      record("arc-project", "2026-02-10T09:00:00.000Z", "Working on ARC again today.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    // NOT Jan 1, NOT "insufficient": the earliest RELEVANT evidence date stands.
    expect(result.occurrences.dated[0].artifactId).toBe("arc-project");
    expect(result.occurrences.dated[0].timestamp).toBe("2026-02-10T09:00:00.000Z");
    expect(result.rejectedCandidates.map((c) => c.evidenceId)).toEqual(["arc-logo"]);
  });

  test("ambiguous origin context still establishes the documented date", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-ambiguous", "2026-04-04T09:00:00.000Z", "ARC is coming together.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    // April 4 is the earliest RELEVANT evidence; ambiguity about what happened
    // before it never erases it from history.
    expect(result.occurrences.dated[0].artifactId).toBe("arc-ambiguous");
    expect(result.occurrences.dated[0].timestamp).toBe("2026-04-04T09:00:00.000Z");
    expect(result.relevantOccurrenceCount).toBe(1);
  });

  test("prior-activity reference preserves the transcript date as the documented boundary", async () => {
    readProjectArtifacts.mockResolvedValue([
      record("arc-prior", "2026-06-01T09:00:00.000Z", "I've been working on ARC for six months.")
    ]);
    const { db } = emptyMem();
    getFirestore.mockReturnValue(db);
    const result = await lookupEarliestOccurrence({ uid: UID, projectId: PID, terms: ["arc"], intent: "origin" });
    const earliest = result.occurrences.dated[0];
    expect(earliest.artifactId).toBe("arc-prior");
    expect(earliest.timestamp).toBe("2026-06-01T09:00:00.000Z");
    expect(classifyOriginContext(earliest.context)).toBe("PRIOR_ACTIVITY_REFERENCED");
  });
});
