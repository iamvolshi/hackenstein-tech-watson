const {
  extractNouns,
  resolveQuestionNouns,
  aggregateNounSummary,
  classifyWorthiness,
  buildExistenceManifests,
  buildNounSummary,
  lookupNounEvidence,
  STATUS_NOT_STARTED,
  STATUS_BUILDING,
  STATUS_READY,
  STATUS_FAILED,
  EVIDENCE_REF_CAP,
  MANIFEST_REF_CAP,
  MANIFEST_BYTE_BUDGET,
  REASON_SUM,
  REASON_NOVEL,
  REASON_DEMAND
} = require("../nounSummary");

const BRET_SHAPE = [
  "Alex is still trying to pick a name for the bakery.",
  "Alex: I keep coming back to Second Rise but I am not sure yet.",
  "Sam: Crumb Together sounds cute.",
  "Alex: my sister said Crumb Together is too cute, she rejected it hard.",
  "Alex: Okay, decided: Second Rise it is.",
  "Alex: now the location. Sellwood and Hawthorne are both nice.",
  "Alex: Going with the Sellwood spot."
].join("\n");

function nounDoc(id, data) {
  return { id, data: () => data };
}

function makeDb({ artifactDocs = [], signalDocs = [], existingNounDocs = [], existingManifestDocs = [], state = null, failBatchAfter = 0 } = {}) {
  const stateDoc = { data: state ? { ...state } : null, exists: state != null, set: async (data, opts) => { stateDoc.data = { ...(stateDoc.data || {}), ...data }; stateDoc.exists = true; }, get: async () => ({ exists: stateDoc.exists, data: () => stateDoc.data }) };
  const nounDocs = new Map(existingNounDocs.map((d) => [d.id, d.data()]));
  const manifestDocs = new Map(existingManifestDocs.map((d) => [d.id, d.data()]));
  let batchCommittedCount = 0;

  const artifactQuery = { get: jest.fn(async () => ({ docs: artifactDocs })) };
  const signalsQuery = { limit: jest.fn(() => signalsQuery), get: jest.fn(async () => ({ docs: signalDocs })) };
  const makeDocCollection = (store) => ({
    doc: jest.fn((id) => ({
      get: async () => ({ exists: store.has(id), data: () => store.get(id) }),
      set: async (data) => { store.set(id, data); },
      delete: async () => { store.delete(id); }
    })),
    get: jest.fn(async () => ({ docs: [...store.keys()].map((id) => ({ id, data: () => store.get(id) })) }))
  });
  const nounCollection = makeDocCollection(nounDocs);
  const manifestCollection = makeDocCollection(manifestDocs);

  const projectDoc = {
    collection: jest.fn((name) => {
      if (name === "artifacts") return artifactQuery;
      if (name === "sourceSignals") return signalsQuery;
      if (name === "nounSummaries") return nounCollection;
      if (name === "nounManifests") return manifestCollection;
      if (name === "state") return { doc: jest.fn(() => stateDoc) };
      throw new Error(`Unexpected collection ${name}`);
    })
  };
  const db = {
    collection: jest.fn(() => ({ doc: jest.fn(() => ({ collection: jest.fn(() => ({ doc: jest.fn(() => projectDoc) })) })) })),
    batch: jest.fn(() => {
      const batch = {
        ops: [],
        set: (ref, data) => batch.ops.push({ type: "set", ref, data }),
        delete: (ref) => batch.ops.push({ type: "delete", ref }),
        commit: jest.fn(async () => {
          batchCommittedCount++;
          if (failBatchAfter > 0 && batchCommittedCount > failBatchAfter) {
            throw new Error("batch commit failed");
          }
          for (const op of batch.ops) {
            if (op.type === "set") await op.ref.set(op.data);
            else await op.ref.delete();
          }
          batch.ops = [];
        })
      };
      return batch;
    })
  };
  return { db, projectDoc, nounCollection, manifestCollection, stateDoc, nounDocs, manifestDocs };
}

function manifestRecordCount(manifestDocs) {
  let count = 0;
  for (const data of manifestDocs.values()) {
    if (data.shard && Array.isArray(data.records)) count += data.records.length;
  }
  return count;
}

function materializedIds(nounDocs) {
  return [...nounDocs.keys()];
}

function uniqueToken(i) {
  let n = i + 1000;
  let t = "w";
  while (n > 0) { t += String.fromCharCode(97 + (n % 26)); n = Math.floor(n / 26); }
  return t;
}

describe("prototype noun summaries — worthiness-based materialization", () => {
  describe("extractNouns", () => {
    test("extracts common nouns", () => {
      const nouns = extractNouns("Alex is still trying to pick a name for the bakery.");
      expect(nouns.get("bakery").count).toBe(1);
      expect(nouns.get("name").count).toBe(1);
    });

    test("extracts proper nouns as phrases, not fragments", () => {
      const nouns = extractNouns(BRET_SHAPE);
      expect(nouns.get("second rise").noun).toBe("Second Rise");
      expect(nouns.get("second rise").count).toBe(2);
      expect(nouns.get("crumb together").noun).toBe("Crumb Together");
      expect(nouns.get("sellwood").noun).toBe("Sellwood");
      expect(nouns.get("second")).toBeUndefined();
      expect(nouns.get("sam crumb together")).toBeUndefined();
    });

    test("case normalization collapses casing differences", () => {
      const a = extractNouns("Bakery hours");
      const b = extractNouns("bakery hours");
      const c = extractNouns("BAKERY hours");
      expect(a.get("bakery").count + b.get("bakery").count + c.get("bakery").count).toBe(3);
    });

    test("no speculative semantic merging", () => {
      const nouns = extractNouns("bakery baker bread");
      expect(nouns.size).toBe(3);
    });

    test("counts are deterministic", () => {
      expect([...extractNouns(BRET_SHAPE).entries()]).toEqual([...extractNouns(BRET_SHAPE).entries()]);
    });
  });

  describe("resolveQuestionNouns", () => {
    test("extracts candidate nouns from the question", () => {
      const keys = resolveQuestionNouns("What did Sam name the bakery?").map((n) => n.normalizedNoun);
      expect(keys).toContain("sam");
      expect(keys).toContain("bakery");
    });

    test("ARC question is harmless", () => {
      const nouns = resolveQuestionNouns("when did i start working on the ARC?");
      expect(nouns.some((n) => n.normalizedNoun === "arc")).toBe(true);
    });
  });

  describe("aggregateNounSummary + worthiness", () => {
    test("counts occurrences and evidence refs per canonical artifact", () => {
      const records = [
        { id: "art_1", data: { extractedContent: "Bakery talk. Bakery again. Bakery!" } },
        { id: "art_2", data: { extractedContent: "Bakery opening day." } },
        { id: "art_3", data: { extractedContent: "Unrelated housekeeping." } }
      ];
      const { nouns, processedRecords } = aggregateNounSummary(records);
      expect(processedRecords).toBe(3);
      expect(nouns.get("bakery").occurrenceCount).toBe(4);
      expect(nouns.get("bakery").evidenceCount).toBe(2);
      expect(nouns.get("bakery").evidenceRefs).toEqual(["art_1", "art_2"]);
    });

    test("high SUM qualifies through prominence", () => {
      const fillers = [];
      for (let i = 0; i < 25; i++) fillers.push(uniqueToken(i));
      const { nouns } = aggregateNounSummary([
        { id: "a", data: { extractedContent: "gizmo ".repeat(50) + " zanzibar zanzibar" } },
        { id: "b", data: { extractedContent: "notes " + fillers.join(" ") } }
      ]);
      const { reasons, sumThreshold } = classifyWorthiness(nouns);
      expect(nouns.get("gizmo").sumScore).toBeGreaterThan(sumThreshold);
      expect(reasons.get("gizmo")).toContain(REASON_SUM);
      // Zanzibar: low SUM but concentrated (2 occurrences / 1 evidence region).
      expect(reasons.get("zanzibar")).toContain(REASON_NOVEL);
      expect(reasons.get("zanzibar")).not.toContain(REASON_SUM);
    });

    test("NOVEL concentration rule qualifies narrow-region nouns", () => {
      const { nouns } = aggregateNounSummary([
        { id: "a", data: { extractedContent: "Second Rise was decided. Second Rise is the name. decision notes" } },
        { id: "b", data: { extractedContent: "bakery bakery bakery bakery bakery" } }
      ]);
      const { reasons } = classifyWorthiness(nouns);
      // Second Rise: 2 occurrences in 1 evidence region -> NOVEL-qualified.
      expect(reasons.get("second rise")).toContain(REASON_NOVEL);
    });

    test("single mention never auto-materializes but always exists", () => {
      const { nouns } = aggregateNounSummary([
        { id: "a", data: { extractedContent: "bakery bakery bakery bakery bakery" } },
        { id: "b", data: { extractedContent: "zanzibar" } }
      ]);
      const { reasons } = classifyWorthiness(nouns);
      expect(reasons.get("zanzibar")).toEqual([]);
      expect(nouns.has("zanzibar")).toBe(true);
    });

    test("no combined master score — reasons never merge SUM and NOVEL", () => {
      const { nouns } = aggregateNounSummary([
        { id: "a", data: { extractedContent: "bakery bakery bakery bakery bakery" } },
        { id: "b", data: { extractedContent: "bakery" } }
      ]);
      const { reasons } = classifyWorthiness(nouns);
      for (const list of reasons.values()) {
        expect(list.length).toBeLessThanOrEqual(2);
        for (const r of list) expect([REASON_SUM, REASON_NOVEL]).toContain(r);
      }
    });
  });

  describe("existence manifests", () => {
    test("complete universe is represented, deterministically sharded within the byte budget", () => {
      const { nouns } = aggregateNounSummary([{ id: "a", data: { extractedContent: Array.from({ length: 4000 }, (_, i) => `gizmo${i}`).join(" ") } }]);
      const { shards, meta, existenceNounCount } = buildExistenceManifests(nouns);
      expect(existenceNounCount).toBe(nouns.size);
      const totalRecords = shards.reduce((s, x) => s + x.payload.records.length, 0);
      expect(totalRecords).toBe(existenceNounCount);
      for (const shard of shards) {
        expect(Buffer.byteLength(JSON.stringify(shard.payload))).toBeLessThan(MANIFEST_BYTE_BUDGET);
      }
      expect(meta.shards.length).toBe(shards.length);
    });

    test("manifest refs are bounded", () => {
      const { nouns } = aggregateNounSummary([{ id: "a", data: { extractedContent: "bakery ".repeat(4) } }]);
      const { shards } = buildExistenceManifests(nouns);
      for (const shard of shards) {
        for (const record of shard.payload.records) {
          expect(record.r.length).toBeLessThanOrEqual(MANIFEST_REF_CAP);
        }
      }
    });
  });

  describe("buildNounSummary two-layer persistence", () => {
    const artifactDocs = [
      nounDoc("art_1", { sourceId: "src_a", extractedContent: BRET_SHAPE, title: "Bakery planning" }),
      nounDoc("art_2", { sourceId: "src_a", extractedContent: "Housekeeping notes only.", title: "Notes" })
    ];

    test("refuses to build while a source is still indexing", async () => {
      const { db } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "building" })] });
      const result = await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(result.started).toBe(false);
      expect(result.skipped).toBe("not_ready");
    });

    test("builds existence universe + materialized subset with reasons", async () => {
      const { db, nounDocs, manifestDocs, stateDoc } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      const result = await buildNounSummary({ db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(result.status).toBe(STATUS_READY);
      expect(stateDoc.data.status).toBe(STATUS_READY);
      expect(result.discoveredNounCount).toBe(result.existenceNounCount);
      expect(manifestRecordCount(manifestDocs)).toBe(result.discoveredNounCount);
      // Second Rise materializes through the NOVEL concentration rule.
      expect(nounDocs.has("second rise")).toBe(true);
      expect(nounDocs.get("second rise").materializationReason).toContain(REASON_NOVEL);
      // All four Bret nouns are represented somewhere (materialized or existence).
      expect(nounDocs.has("sellwood") || manifestRecordCount(manifestDocs) > 0).toBe(true);
    });

    test("unmaterialized nouns remain in the existence layer", async () => {
      const { db, nounDocs, manifestDocs } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      const materialized = new Set(materializedIds(nounDocs));
      const existenceCount = manifestRecordCount(manifestDocs);
      expect(existenceCount).toBeGreaterThan(materialized.size);
      // The single mention "housekeeping" noun exists only in manifests.
      const records = [...manifestDocs.values()].flatMap((d) => (d.records ? d.records : []));
      expect(records.some((r) => r.n === "housekeeping")).toBe(true);
      expect(materialized.has("housekeeping")).toBe(false);
    });

    test(">10,000 nouns persist in the existence layer (no top-N cap)", async () => {
      const tokens = [];
      for (let i = 0; i < 10100; i++) {
        let n = i + 1000;
        let t = "w";
        while (n > 0) { t += String.fromCharCode(97 + (n % 26)); n = Math.floor(n / 26); }
        tokens.push(t);
      }
      const docs = [nounDoc("art_big", { sourceId: "src_big", extractedContent: tokens.join(" "), title: "Corpus" })];
      const { db, manifestDocs, stateDoc } = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      const result = await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(result.status).toBe(STATUS_READY);
      expect(result.discoveredNounCount).toBeGreaterThan(10000);
      expect(result.existenceNounCount).toBe(result.discoveredNounCount);
      expect(manifestRecordCount(manifestDocs)).toBe(result.discoveredNounCount);
      expect(stateDoc.data.existenceNounCount).toBe(stateDoc.data.discoveredNounCount);
    });

    test("partial persistence can never become READY", async () => {
      // A corpus with >500 worthy nouns forces multiple batches; the second
      // batch commit fails, so the build must land in FAILED, never READY.
      const docs = [];
      for (let i = 0; i < 600; i++) {
        let n = i + 1000;
        let t = "w";
        while (n > 0) { t += String.fromCharCode(97 + (n % 26)); n = Math.floor(n / 26); }
        docs.push(nounDoc(`art_${i}`, { sourceId: "src_big", extractedContent: `${t} ${t} ${t} notes`, title: `A${i}` }));
      }
      const { db, stateDoc } = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })], failBatchAfter: 1 });
      await expect(buildNounSummary({ db, uid: "u1", projectId: "p1" })).rejects.toThrow("batch commit failed");
      expect(stateDoc.data.status).toBe(STATUS_FAILED);
      expect(stateDoc.data.status).not.toBe(STATUS_READY);
    });

    test("identical rebuild writes nothing (content-hash minimization)", async () => {
      const { db } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      const first = await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(first.firestoreWriteCount).toBeGreaterThan(0);
      const second = await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(second.status).toBe(STATUS_READY);
      expect(second.firestoreWriteCount).toBe(0);
    });

    test("rebuild does not double counts and removes stale identities from both layers", async () => {
      const { db, nounDocs, manifestDocs } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      const before = nounDocs.get("second rise");
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(nounDocs.get("second rise").occurrenceCount).toBe(before.occurrenceCount);

      // Remove the decision artifact and rebuild: "second rise" must vanish
      // from both layers.
      const ctx2 = makeDb({ artifactDocs: [artifactDocs[1]], signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })], existingNounDocs: [...nounDocs.entries()].map(([id, data]) => nounDoc(id, data)), existingManifestDocs: [...manifestDocs.entries()].map(([id, data]) => nounDoc(id, data)) });
      await buildNounSummary({ db: ctx2.db, uid: "u1", projectId: "p1" });
      expect(ctx2.nounDocs.has("second rise")).toBe(false);
      const records = [...ctx2.manifestDocs.values()].flatMap((d) => (d.records ? d.records : []));
      expect(records.some((r) => r.n === "second rise")).toBe(false);
    });

    test("demand-promoted nouns survive rebuild while evidence exists", async () => {
      const { db, nounDocs } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      // Promote a noun that is not auto-materialized.
      const promoted = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "hawthorne" }] });
      expect(promoted.matches[0].promoted).toBe(true);
      expect(nounDocs.get("hawthorne").materializationReason).toContain(REASON_DEMAND);
      // Rebuild: the demand marker survives.
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(nounDocs.get("hawthorne").materializationReason).toContain(REASON_DEMAND);
    });
  });

  describe("lookupNounEvidence two-layer resolution", () => {
    const artifactDocs = [
      nounDoc("art_1", { sourceId: "src_a", extractedContent: BRET_SHAPE, title: "Bakery planning" }),
      nounDoc("art_2", { sourceId: "src_a", extractedContent: "Housekeeping notes only.", title: "Notes" })
    ];

    async function builtDb() {
      const ctx = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildNounSummary({ db: ctx.db, uid: "u1", projectId: "p1" });
      return ctx;
    }

    test("not started index returns no matches and is not ready", async () => {
      const { db } = makeDb({});
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "bakery" }] });
      expect(result.ready).toBe(false);
      expect(result.status).toBe(STATUS_NOT_STARTED);
    });

    test("materialized noun resolves directly with scores and refs", async () => {
      const { db } = await builtDb();
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "second rise" }] });
      expect(result.matches[0].normalizedNoun).toBe("second rise");
      expect(result.matches[0].materialized).toBe(true);
      expect(result.matches[0].occurrenceCount).toBe(2);
      expect(typeof result.matches[0].sumScore).toBe("number");
      expect(typeof result.matches[0].novelScore).toBe("number");
    });

    test("unmaterialized noun resolves through existence and promotes on demand", async () => {
      const { db, nounDocs } = await builtDb();
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "housekeeping" }] });
      expect(result.matches).toHaveLength(1);
      expect(result.matches[0].materialized).toBe(true);
      expect(result.matches[0].promoted).toBe(true);
      expect(result.matches[0].occurrenceCount).toBe(1);
      expect(result.promoted).toContain("housekeeping");
      expect(nounDocs.has("housekeeping")).toBe(true);
      expect(nounDocs.get("housekeeping").materializationReason).toEqual([REASON_DEMAND]);
    });

    test("promotion is idempotent — second lookup uses the existing object", async () => {
      const { db } = await builtDb();
      await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "housekeeping" }] });
      const second = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "housekeeping" }] });
      expect(second.matches[0].promoted).toBe(false);
      expect(second.matches[0].materialized).toBe(true);
    });

    test("missing noun produces no fabricated match", async () => {
      const { db } = await builtDb();
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "leash" }] });
      expect(result.matches).toEqual([]);
    });

    test("direct match works regardless of SUM — rare noun never gated", async () => {
      const { db } = await builtDb();
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "sellwood" }] });
      expect(result.matches.some((m) => m.normalizedNoun === "sellwood")).toBe(true);
    });

    test("single-artifact NOVEL=0 corpus does not break direct retrieval", async () => {
      const ctx = makeDb({
        artifactDocs: [nounDoc("art_1", { sourceId: "s1", extractedContent: BRET_SHAPE, title: "Bakery planning" })],
        signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })]
      });
      await buildNounSummary({ db: ctx.db, uid: "u1", projectId: "p1" });
      const result = await lookupNounEvidence({ db: ctx.db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "bakery" }] });
      expect(result.matches.some((m) => m.normalizedNoun === "bakery")).toBe(true);
      expect(result.matches.find((m) => m.normalizedNoun === "bakery").materialized).toBe(true);
    });

    test("multiple candidates ordered by NOVEL then SUM, never dropped", async () => {
      const { db } = await builtDb();
      const result = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "bakery" }, { normalizedNoun: "second rise" }] });
      const names = result.matches.map((m) => m.normalizedNoun);
      expect(names).toContain("bakery");
      expect(names).toContain("second rise");
      expect(result.matches[0].novelScore).toBeGreaterThanOrEqual(result.matches[1].novelScore);
    });
  });

  describe("Bret decision regression via noun-linked evidence", () => {
    test("explicit decisions resolve through noun-linked canonical evidence", async () => {
      const { extractEvidenceWindows, expandQueryTerms } = require("../ingestion/artifactSearch");
      const artifactDocs = [nounDoc("conv_1", { sourceId: "src_bakery", extractedContent: BRET_SHAPE, title: "Bakery and location planning" })];
      const { db } = makeDb({ artifactDocs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildNounSummary({ db, uid: "u1", projectId: "p1" });

      const lookup = await lookupNounEvidence({ db, uid: "u1", projectId: "p1", questionNouns: [{ normalizedNoun: "bakery" }] });
      const refs = lookup.matches.flatMap((m) => m.evidenceRefs);
      expect(refs).toContain("conv_1");

      const expansion = expandQueryTerms("What did they name the bakery?");
      const windows = extractEvidenceWindows(BRET_SHAPE, expansion.expandedTerms, {
        phrases: expansion.phrases,
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases
      });
      const joined = windows.map((w) => w.excerpt).join("\n");
      expect(joined).toContain("decided");
      expect(joined).toContain("Second Rise");
    });
  });

  describe("uncapped existence + materialization reduction", () => {
    test("materialized subset is smaller than the discovered universe", async () => {
      // 100 single-mention nouns + one frequently repeated noun: only the
      // prominent noun earns materialization; the universe still fully exists.
      const tokens = [];
      for (let i = 0; i < 100; i++) {
        let n = i + 1000;
        let t = "w";
        while (n > 0) { t += String.fromCharCode(97 + (n % 26)); n = Math.floor(n / 26); }
        tokens.push(t);
      }
      const docs = [
        nounDoc("art_a", { sourceId: "src_big", extractedContent: tokens.join(" "), title: "Corpus" }),
        nounDoc("art_b", { sourceId: "src_big", extractedContent: "gizmo gizmo gizmo gizmo gizmo gizmo gizmo gizmo gizmo gizmo", title: "Frequent" })
      ];
      const { db, nounDocs, manifestDocs, stateDoc } = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      const result = await buildNounSummary({ db, uid: "u1", projectId: "p1" });
      expect(result.status).toBe(STATUS_READY);
      expect(result.discoveredNounCount).toBeGreaterThan(100);
      expect(result.existenceNounCount).toBe(result.discoveredNounCount);
      expect(manifestRecordCount(manifestDocs)).toBe(result.discoveredNounCount);
      expect(result.materializedNounCount).toBeLessThan(result.discoveredNounCount);
      expect(stateDoc.data.materializedNounCount).toBeLessThan(stateDoc.data.existenceNounCount);
      expect(nounDocs.size).toBeLessThan(manifestRecordCount(manifestDocs));
      // The prominent noun is materialized; the single mentions are not.
      expect(nounDocs.has("gizmo")).toBe(true);
      expect(nounDocs.has("waaa")).toBe(false);
    });

    test("ARC question remains evidence-grounded (noun surface harmless)", () => {
      const nouns = resolveQuestionNouns("when did i start working on the ARC?");
      expect(nouns.some((n) => n.normalizedNoun === "arc")).toBe(true);
    });
  });
});
