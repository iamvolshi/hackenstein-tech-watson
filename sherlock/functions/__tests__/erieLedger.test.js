const {
  extractEventsFromRecord,
  extractDependenciesFromArtifact,
  dependencyChain,
  eventIdentity,
  projectionIdentity,
  assembleProjections,
  buildErieLedger,
  VALUE_KNOWN,
  VALUE_KNOWN_UNKNOWN,
  STATUS_NOT_STARTED,
  STATUS_READY,
  STATUS_FAILED,
  RELATION_WORKS_FOR,
  RELATION_SELECTED,
  RELATION_REJECTED
} = require("../erieLedger");

const BRET_SHAPE = [
  "Alex: my sister said Crumb Together is too cute, she rejected it hard.",
  "Alex: Okay, decided: Second Rise it is.",
  "Alex: Going with the Sellwood spot."
].join("\n");

function nounDoc(id, data) {
  return { id, data: () => data };
}

function makeDb({ artifactDocs = [], signalDocs = [], failBatchAfter } = {}) {
  const stateDoc = { data: null, exists: false, set: async (data) => { stateDoc.data = { ...(stateDoc.data || {}), ...data }; stateDoc.exists = true; }, get: async () => ({ exists: stateDoc.exists, data: () => stateDoc.data }) };
  const eventDocs = new Map();
  const projectionDocs = new Map();
  const makeCollection = (store) => ({
    doc: (id) => ({ get: async () => ({ exists: store.has(id), data: () => store.get(id) }), set: async (data) => { store.set(id, data); }, delete: async () => { store.delete(id); } }),
    get: async () => ({ docs: [...store.keys()].map((id) => ({ id, data: () => store.get(id) })) }),
    where: () => ({ limit: () => ({ get: async () => ({ docs: [...projectionDocs.values()].map((d) => ({ data: () => d })) }) }) })
  });
  const eventsCollection = makeCollection(eventDocs);
  const projectionsCollection = makeCollection(projectionDocs);
  const dependencyDocs = new Map();
  const dependenciesCollection = makeCollection(dependencyDocs);
  const signalsQuery = { limit: () => signalsQuery, get: jest.fn(async () => ({ docs: signalDocs })) };
  const artifactQuery = { get: jest.fn(async () => ({ docs: artifactDocs })) };
  let batchCommittedCount = 0;
  const projectDoc = {
    collection: (name) => {
      if (name === "artifacts") return artifactQuery;
      if (name === "sourceSignals") return signalsQuery;
      if (name === "erieEvents") return eventsCollection;
      if (name === "erieProjections") return projectionsCollection;
      if (name === "erieEventDependencies") return dependenciesCollection;
      if (name === "erieTargets") return { doc: () => ({ get: async () => ({ exists: false }), set: async () => {}, delete: async () => {} }), get: async () => ({ docs: [] }) };
      if (name === "erieCommitments") return { doc: () => ({ get: async () => ({ exists: false }), set: async () => {}, delete: async () => {} }), get: async () => ({ docs: [] }) };
      if (name === "erieCriteria") return { doc: () => ({ get: async () => ({ exists: false }), set: async () => {}, delete: async () => {} }), get: async () => ({ docs: [] }) };
      if (name === "state") return { doc: () => stateDoc };
      throw new Error(`Unexpected collection ${name}`);
    }
  };
  const db = {
    collection: () => ({ doc: () => ({ collection: () => ({ doc: () => projectDoc }) }) }),
    batch: () => {
      const batch = {
        ops: [],
        set: (ref, data) => batch.ops.push({ type: "set", ref, data }),
        delete: (ref) => batch.ops.push({ type: "delete", ref }),
        commit: async () => {
          batchCommittedCount++;
          if (failBatchAfter !== undefined && batchCommittedCount > failBatchAfter) throw new Error("batch commit failed");
          for (const op of batch.ops) {
            if (op.type === "set") await op.ref.set(op.data);
            else await op.ref.delete();
          }
          batch.ops = [];
        }
      };
      return batch;
    }
  };
  return { db, stateDoc, eventDocs, projectionDocs, dependencyDocs };
}

function withIds(events, caseId = "case_x") {
  return events.map((e) => {
    e.caseId = caseId;
    e.eventId = eventIdentity({
      caseId,
      eventClass: e.eventClass,
      subject: e.subject,
      values: e.values,
      artifactId: e.evidenceRefs[0]?.artifactId,
      occurrenceIndex: e.occurrenceIndex
    });
    return e;
  });
}

describe("ERIE prototype — Event Ledger, projections, known unknowns", () => {
  describe("extractEventsFromRecord", () => {
    test("event extraction is deterministic", () => {
      const a = extractEventsFromRecord({ id: "art_1", data: { extractedContent: BRET_SHAPE } }, 0);
      const b = extractEventsFromRecord({ id: "art_1", data: { extractedContent: BRET_SHAPE } }, 0);
      expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    });

    test("every event carries canonical evidence provenance", () => {
      const events = extractEventsFromRecord({ id: "art_1", data: { extractedContent: BRET_SHAPE } }, 0);
      expect(events.length).toBeGreaterThan(0);
      for (const event of events) {
        expect(event.evidenceRefs.length).toBeGreaterThan(0);
        expect(event.evidenceRefs[0].artifactId).toBe("art_1");
        expect(event.evidenceRefs[0].sentence.length).toBeGreaterThan(0);
      }
    });

    test("hired-without-employer creates an explicit known unknown", () => {
      const events = extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired." } }, 0);
      expect(events).toHaveLength(1);
      expect(events[0].eventClass).toBe("hiring");
      expect(events[0].subject.noun).toBe("Alice");
      expect(events[0].values[0]).toEqual({ role: "employer", state: VALUE_KNOWN_UNKNOWN });
      // The unknown value is never fabricated.
      expect(events[0].values[0].noun).toBeUndefined();
    });

    test("hired by Acme yields the known employer", () => {
      const events = extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired by Acme." } }, 0);
      expect(events[0].values[0]).toEqual({ role: "employer", noun: "Acme", normalizedNoun: "acme", state: VALUE_KNOWN });
    });

    test("noise produces no events", () => {
      const events = extractEventsFromRecord({ id: "art_1", data: { extractedContent: "The meeting went fine. Everyone agreed it was a good day." } }, 0);
      expect(events).toHaveLength(0);
    });

    test("Bret fixture creates only supported events", () => {
      const events = extractEventsFromRecord({ id: "conv_1", data: { extractedContent: BRET_SHAPE } }, 0);
      const byClass = Object.fromEntries(events.map((e) => [e.eventClass, e.values[0]?.noun]));
      expect(byClass.decision).toBe("Second Rise");
      expect(byClass.selection).toBe("Sellwood");
      expect(byClass.rejection).toBe("Crumb Together");
      expect(events.length).toBe(3);
    });
  });

  describe("event identity", () => {
    test("same evidence yields the same event identity", () => {
      const a = withIds(extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired by Acme." } }, 0));
      const b = withIds(extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired by Acme." } }, 0));
      expect(a[0].eventId).toBe(b[0].eventId);
      expect(a[0].eventId).toMatch(/^ev_/);
    });

    test("different evidence yields different event identity", () => {
      const a = withIds(extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired by Acme." } }, 0));
      const b = withIds(extractEventsFromRecord({ id: "art_2", data: { extractedContent: "Alice was hired by Acme." } }, 0));
      expect(a[0].eventId).not.toBe(b[0].eventId);
    });

    test("never uses timestamps or random values as identity", () => {
      const event = withIds(extractEventsFromRecord({ id: "art_1", data: { extractedContent: "Alice was hired by Acme." } }, 0))[0];
      expect(event.eventId.length).toBeLessThan(40);
    });
  });

  describe("projections and resolution", () => {
    function lifecycleEvents() {
      const evA = extractEventsFromRecord({ id: "art_a", data: { extractedContent: "Alice was hired." } }, 0);
      const evB = extractEventsFromRecord({ id: "art_b", data: { extractedContent: "Alice was hired by Acme." } }, 1);
      return withIds([...evA, ...evB]);
    }

    test("partial event creates a known unknown projection", () => {
      const [evA] = withIds(extractEventsFromRecord({ id: "art_a", data: { extractedContent: "Alice was hired." } }, 0));
      const projections = assembleProjections([evA]);
      expect(projections).toHaveLength(1);
      expect(projections[0].relation).toBe(RELATION_WORKS_FOR);
      expect(projections[0].object.state).toBe(VALUE_KNOWN_UNKNOWN);
      expect(projections[0].subject.normalizedNoun).toBe("alice");
      expect(projections[0].resolutionHistory[0].stage).toBe("known_unknown");
      expect(projections[0].supportingEventIds).toEqual([evA.eventId]);
    });

    test("later evidence resolves the placeholder without identity change", () => {
      const events = lifecycleEvents();
      const projections = assembleProjections(events);
      expect(projections).toHaveLength(1);
      const projection = projections[0];
      expect(projection.object.state).toBe(VALUE_KNOWN);
      expect(projection.object.normalizedNoun).toBe("acme");
      expect(projection.subject.normalizedNoun).toBe("alice");
      // Projection identity is stable across maturation.
      const same = projectionIdentity("case_x", "alice", RELATION_WORKS_FOR);
      expect(projection.projectionId).toBe(same);
      // Supporting events: the original and the resolving one.
      expect(projection.supportingEventIds).toHaveLength(2);
      // History: known unknown -> resolved.
      expect(projection.resolutionHistory.map((h) => h.stage)).toEqual(["known_unknown", "resolved"]);
      expect(projection.resolutionHistory[1].resolvingEventId).toBe(events[1].eventId);
      expect(projection.resolutionHistory[1].resolvedValue).toBe("acme");
    });

    test("historical event documents remain independently preserved", () => {
      const events = lifecycleEvents();
      const projections = assembleProjections(events);
      // The projection only references the events; it never mutates them.
      expect(projections[0].supportingEventIds).toContain(events[0].eventId);
      expect(events[0].values[0].state).toBe(VALUE_KNOWN_UNKNOWN);
      expect(events[1].values[0].noun).toBe("Acme");
      expect(events[1].eventId).not.toBe(events[0].eventId);
    });

    test("directly-resolved events do not invent an unknown stage", () => {
      const events = withIds(extractEventsFromRecord({ id: "art_b", data: { extractedContent: "Alice was hired by Acme." } }, 1));
      const projections = assembleProjections(events);
      expect(projections[0].object.state).toBe(VALUE_KNOWN);
      expect(projections[0].resolutionHistory.map((h) => h.stage)).toEqual(["resolved"]);
    });

    test("resolution never happens without evidence", () => {
      const events = withIds(extractEventsFromRecord({ id: "art_a", data: { extractedContent: "Alice was hired." } }, 0));
      const projections = assembleProjections(events);
      expect(projections[0].object.state).toBe(VALUE_KNOWN_UNKNOWN);
      expect(projections[0].object.noun).toBeUndefined();
    });

    test("multiple subjects keep independent projections with stable identities", () => {
      const events = withIds([
        ...extractEventsFromRecord({ id: "art_a", data: { extractedContent: "Alice was hired. Jordan joined Northwind." } }, 0)
      ]);
      const projections = assembleProjections(events);
      expect(projections).toHaveLength(2);
      const alice = projections.find((p) => p.subject.normalizedNoun === "alice");
      const jordan = projections.find((p) => p.subject.normalizedNoun === "jordan");
      expect(alice.relation).toBe(RELATION_WORKS_FOR);
      expect(jordan.object.state).toBe(VALUE_KNOWN);
      expect(alice.projectionId).not.toBe(jordan.projectionId);
    });
  });

  describe("buildErieLedger", () => {
    const artifacts = [
      nounDoc("art_a", { sourceId: "src", extractedContent: "Alice was hired." }),
      nounDoc("art_b", { sourceId: "src", extractedContent: "Alice was hired by Acme." }),
      nounDoc("conv_1", { sourceId: "src", extractedContent: BRET_SHAPE })
    ];
    const signals = [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })];

    test("builds the ledger with events, projections, and known unknowns", async () => {
      const { db, stateDoc, eventDocs, projectionDocs } = makeDb({ artifactDocs: artifacts, signalDocs: signals });
      const result = await buildErieLedger({ db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(result.status).toBe(STATUS_READY);
      expect(result.eventsDiscovered).toBeGreaterThan(0);
      expect(result.projectionsCreated).toBeGreaterThan(0);
      expect(stateDoc.data.status).toBe(STATUS_READY);
      expect(stateDoc.data.evidenceRecordsScanned).toBe(3);
      expect(stateDoc.data.eventsDiscovered).toBe(result.eventsDiscovered);
      // Alice projection resolved by evidence; Bret decisions exist.
      const alice = [...projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alice");
      expect(alice.object.state).toBe(VALUE_KNOWN);
      expect(alice.object.normalizedNoun).toBe("acme");
      expect(alice.resolutionHistory.map((h) => h.stage)).toEqual(["known_unknown", "resolved"]);
      const sel = [...projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alex" && p.relation === RELATION_SELECTED);
      expect(sel.object.normalizedNoun).toBe("sellwood");
      const decided = [...projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alex" && p.relation === "decided");
      expect(decided.object.normalizedNoun).toBe("second rise");
    });

    test("rebuild is idempotent — same event ids, no duplicates, resolved state preserved", async () => {
      const ctx = makeDb({ artifactDocs: artifacts, signalDocs: signals });
      const first = await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const eventIds1 = [...ctx.eventDocs.keys()].sort();
      const proj1 = [...ctx.projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alice");
      const second = await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(second.eventsDiscovered).toBe(first.eventsDiscovered);
      const eventIds2 = [...ctx.eventDocs.keys()].sort();
      expect(eventIds2).toEqual(eventIds1);
      const proj2 = [...ctx.projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alice");
      expect(proj2.object.state).toBe(VALUE_KNOWN);
      expect(proj2.resolutionHistory).toEqual(proj1.resolutionHistory);
    });

    test("removal of resolution evidence reverts current state honestly", async () => {
      const ctx = makeDb({ artifactDocs: artifacts, signalDocs: signals });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      // Rebuild with only the partial evidence: current state must revert to
      // known_unknown — the resolving evidence no longer exists.
      const partial = makeDb({ artifactDocs: [artifacts[0]], signalDocs: signals });
      await buildErieLedger({ db: partial.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const alice = [...partial.projectionDocs.values()].find((p) => p.subject.normalizedNoun === "alice");
      expect(alice.object.state).toBe(VALUE_KNOWN_UNKNOWN);
      expect(alice.object.noun).toBeUndefined();
    });

    test("partial build failure never becomes ready", async () => {
      const { db, stateDoc } = makeDb({ artifactDocs: artifacts, signalDocs: signals, failBatchAfter: 0 });
      await expect(buildErieLedger({ db, uid: "u1", projectId: "p1", caseId: "case_x" })).rejects.toThrow("batch commit failed");
      expect(stateDoc.data.status).toBe(STATUS_FAILED);
      expect(stateDoc.data.status).not.toBe(STATUS_READY);
    });

    test("refuses to build while sources are indexing", async () => {
      const { db } = makeDb({ artifactDocs: artifacts, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "building" })] });
      const result = await buildErieLedger({ db, uid: "u1", projectId: "p1" });
      expect(result.started).toBe(false);
      expect(result.skipped).toBe("not_ready");
    });
  });

  describe("contradiction and supersession", () => {
    function ev(artifactId, text, recordIndex) {
      return withIds(extractEventsFromRecord({ id: artifactId, data: { extractedContent: text } }, recordIndex));
    }

    test("two different values with insufficient ordering produce conflicted state", () => {
      const projections = assembleProjections([...ev("a1", "Alice works for Acme.", 0), ...ev("a2", "Alice works for Beta.", 1)]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alice");
      expect(p.object.state).toBe("conflicted");
      expect(p.object.candidates.map((c) => c.normalizedNoun).sort()).toEqual(["acme", "beta"]);
      expect(p.resolutionHistory.map((h) => h.stage)).toEqual(["resolved", "conflicted"]);
    });

    test("conflict candidates are explicit machine state with evidence provenance", () => {
      const projections = assembleProjections([...ev("a1", "Alice works for Acme.", 0), ...ev("a2", "Alice works for Beta.", 1)]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alice");
      for (const candidate of p.object.candidates) {
        expect(candidate.supportingEventIds.length).toBeGreaterThan(0);
        expect(candidate.noun.length).toBeGreaterThan(0);
      }
    });

    test("repeated evidence for the same value never creates false conflict", () => {
      const projections = assembleProjections([...ev("r1", "Alice works for Acme.", 0), ...ev("r2", "Alice joined Acme.", 1)]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alice");
      expect(p.object.state).toBe("known");
      expect(p.object.normalizedNoun).toBe("acme");
      expect(p.resolutionHistory.filter((h) => h.stage === "conflicted")).toHaveLength(0);
    });

    test("candidate ordering is deterministic", () => {
      const a = assembleProjections([...ev("a1", "Alice works for Acme.", 0), ...ev("a2", "Alice works for Beta.", 1)])[0];
      const b = assembleProjections([...ev("a1", "Alice works for Acme.", 0), ...ev("a2", "Alice works for Beta.", 1)])[0];
      expect(JSON.stringify(a.object.candidates)).toBe(JSON.stringify(b.object.candidates));
    });

    test("ingestion order is never used as event chronology (no markers -> conflicted)", () => {
      // Beta is processed second, yet without ordering evidence there is no winner.
      const projections = assembleProjections([...ev("a1", "Alice works for Acme.", 0), ...ev("a2", "Alice works for Beta.", 1)]);
      expect(projections[0].object.state).toBe("conflicted");
    });

    test("legitimate temporal evidence establishes supersession", () => {
      const projections = assembleProjections([...ev("b1", "Alice joined Acme.", 0), ...ev("b2", "Alice later joined Beta.", 1)]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alice");
      expect(p.object.state).toBe("known");
      expect(p.object.normalizedNoun).toBe("beta");
      const superseded = p.resolutionHistory.find((h) => h.stage === "superseded");
      expect(superseded.previousValue).toBe("acme");
      expect(superseded.supersededBy).toBe("beta");
      expect(superseded.orderingSource).toContain("temporal_language");
      expect(superseded.earlierEventId).not.toBe(superseded.laterEventId);
      // Both historical events remain referenced.
      expect(p.supportingEventIds).toHaveLength(2);
    });

    test("supersession preserves projection identity", () => {
      const projections = assembleProjections([...ev("b1", "Alice joined Acme.", 0), ...ev("b2", "Alice later joined Beta.", 1)]);
      expect(projections[0].projectionId).toBe(projectionIdentity("case_x", "alice", RELATION_WORKS_FOR));
    });

    test("supersession leaves the current projection known with history intact", () => {
      const projections = assembleProjections([...ev("b1", "Alice joined Acme.", 0), ...ev("b2", "Alice later joined Beta.", 1)]);
      const p = projections[0];
      expect(p.object.state).toBe("known");
      expect(p.resolutionHistory.map((h) => h.stage)).toEqual(["resolved", "superseded"]);
    });

    test("historical value remains recoverable from history", () => {
      const projections = assembleProjections([...ev("b1", "Alice joined Acme.", 0), ...ev("b2", "Alice later joined Beta.", 1)]);
      const superseded = projections[0].resolutionHistory.find((h) => h.stage === "superseded");
      expect(superseded.previousValue).toBe("acme");
      expect(superseded.previousDisplay).toBe("Acme");
    });

    test("unknown -> known -> conflicted -> resolved preserves identity and history", () => {
      const projections = assembleProjections([
        ...ev("c1", "Alice was hired.", 0),
        ...ev("c2", "Alice was hired by Acme.", 1),
        ...ev("c3", "Alice works for Beta.", 2),
        ...ev("c4", "Alice now works for Beta.", 3)
      ]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alice");
      expect(p.projectionId).toBe(projectionIdentity("case_x", "alice", RELATION_WORKS_FOR));
      expect(p.object.state).toBe("known");
      expect(p.object.normalizedNoun).toBe("beta");
      // Conflict stays in history after deterministic resolution.
      expect(p.resolutionHistory.map((h) => h.stage)).toEqual([
        "known_unknown", "resolved", "conflicted", "superseded", "resolved_from_conflict"
      ]);
      expect(p.supportingEventIds).toHaveLength(4);
    });

    test("two current-marker values remain conflicted (no forced winner)", () => {
      const projections = assembleProjections([...ev("d1", "Alice now works for Acme.", 0), ...ev("d2", "Alice now works for Beta.", 1)]);
      expect(projections[0].object.state).toBe("conflicted");
      expect(projections[0].object.candidates).toHaveLength(2);
    });

    test("unscoped multi-valued relations (rejections) are not conflicts", () => {
      const projections = assembleProjections([...ev("e1", "Alex: she rejected Second Rise.", 0), ...ev("e2", "Alex: she rejected Sellwood.", 1)]);
      const p = projections.find((x) => x.subject.normalizedNoun === "alex");
      expect(p.relation).toBe(RELATION_REJECTED);
      expect(p.object.state).toBe("known");
      expect(p.object.multiValued).toBe(true);
      expect(p.resolutionHistory.filter((h) => h.stage === "conflicted")).toHaveLength(0);
    });

    test("removal of conflicting evidence removes the unsupported active conflict", async () => {
      const full = [nounDoc("a1", { sourceId: "s", extractedContent: "Alice works for Acme." }), nounDoc("a2", { sourceId: "s", extractedContent: "Alice works for Beta." })];
      const ctx = makeDb({ artifactDocs: full, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      let p = [...ctx.projectionDocs.values()].find((x) => x.subject.normalizedNoun === "alice");
      expect(p.object.state).toBe("conflicted");

      const partial = makeDb({ artifactDocs: [full[0]], signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: partial.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      p = [...partial.projectionDocs.values()].find((x) => x.subject.normalizedNoun === "alice");
      expect(p.object.state).toBe("known");
      expect(p.object.normalizedNoun).toBe("acme");
      expect(p.resolutionHistory.filter((h) => h.stage === "conflicted")).toHaveLength(0);
    });

    test("rebuild produces identical conflict identities and no duplicate history", async () => {
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: "Alice works for Acme." }), nounDoc("a2", { sourceId: "s", extractedContent: "Alice works for Beta." })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const first = [...ctx.projectionDocs.values()].find((x) => x.subject.normalizedNoun === "alice");
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const second = [...ctx.projectionDocs.values()].find((x) => x.subject.normalizedNoun === "alice");
      expect(second.projectionId).toBe(first.projectionId);
      expect(JSON.stringify(second.resolutionHistory)).toBe(JSON.stringify(first.resolutionHistory));
      expect(second.object.candidates).toHaveLength(2);
    });

    test("Bret decisions/selections/rejections remain unchanged (no false conflicts)", async () => {
      const docs = [nounDoc("conv_1", { sourceId: "s", extractedContent: BRET_SHAPE })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const projections = [...ctx.projectionDocs.values()];
      const decided = projections.find((p) => p.relation === "decided");
      const selected = projections.find((p) => p.relation === "selected");
      const rejected = projections.find((p) => p.relation === RELATION_REJECTED);
      expect(decided.object.normalizedNoun).toBe("second rise");
      expect(selected.object.normalizedNoun).toBe("sellwood");
      expect(rejected.object.normalizedNoun).toBe("crumb together");
      // Rejected is NOT interpreted as a conflicting selected value.
      expect(projections.filter((p) => p.object.state === "conflicted")).toHaveLength(0);
    });
  });

  describe("event dependencies (evidence-backed causality)", () => {
    function ev(artifactId, text, recordIndex) {
      return withIds(extractEventsFromRecord({ id: artifactId, data: { extractedContent: text } }, recordIndex));
    }
    function deps(artifactRecords) {
      const byArtifact = new Map();
      for (const [id, text, idx] of artifactRecords) {
        const events = ev(id, text, idx);
        byArtifact.set(id, events);
      }
      const out = [];
      for (const id of byArtifact.keys()) out.push(...extractDependenciesFromArtifact(byArtifact, id));
      return out;
    }

    test("sequence alone does not create cause (precedes only)", () => {
      const d = deps([["a1", "Alice accepted the Offer.\nLater, Alice joined Acme.", 0]]);
      expect(d.some((x) => x.relation === "precedes")).toBe(true);
      expect(d.some((x) => x.relation === "causes")).toBe(false);
    });

    test("'after' does not automatically create cause", () => {
      const d = deps([["a1", "Alice joined Acme after she accepted the Offer.", 0]]);
      expect(d.some((x) => x.relation === "precedes")).toBe(true);
      expect(d.some((x) => x.relation === "causes")).toBe(false);
    });

    test("explicit causal language creates causes with direction", () => {
      const d = deps([["a1", "Alice left Acme because the Office closed.", 0]]);
      const cause = d.find((x) => x.relation === "causes");
      expect(cause).toBeTruthy();
      // Office closed CAUSES Alice left Acme (not the reverse).
      const events = ev("a1", "Alice left Acme because the Office closed.", 0);
      const closure = events.find((e) => e.eventClass === "closure");
      const departure = events.find((e) => e.eventClass === "departure");
      expect(cause.sourceEventId).toBe(closure.eventId);
      expect(cause.targetEventId).toBe(departure.eventId);
      expect(cause.causalBasis.normalizedMarker).toBe("because");
    });

    test("contribution language stays contributes_to and is never promoted to causes", () => {
      const d = deps([["a1", "The Network outage contributed to the Deployment delay.", 0]]);
      expect(d.some((x) => x.relation === "contributes_to")).toBe(true);
      expect(d.some((x) => x.relation === "causes")).toBe(false);
    });

    test("unrelated nearby events produce no dependency", () => {
      const d = deps([
        ["a1", "Alice bought a Bicycle.", 0],
        ["a2", "Acme opened a new Office.", 1]
      ]);
      expect(d).toHaveLength(0);
    });

    test("every dependency references existing events and carries provenance", async () => {
      const docs = [
        nounDoc("a1", { sourceId: "s", extractedContent: "The Storm formed.\nThe Storm caused the Power outage." }),
        nounDoc("a2", { sourceId: "s", extractedContent: "The Power outage caused the Server shutdown." })
      ];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      const result = await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(result.dependenciesDiscovered).toBeGreaterThan(0);
      expect(ctx.dependencyDocs.size).toBe(result.dependenciesDiscovered);
      const eventIds = new Set(ctx.eventDocs.keys());
      for (const dep of ctx.dependencyDocs.values()) {
        expect(eventIds.has(dep.sourceEventId)).toBe(true);
        expect(eventIds.has(dep.targetEventId)).toBe(true);
        expect(dep.evidenceRefs.length).toBeGreaterThan(0);
        expect(dep.evidenceRefs[0].artifactId).toBeTruthy();
        expect(dep.dependencyId).toMatch(/^dep_/);
      }
    });

    test("same evidence produces same dependency identity; rebuild does not duplicate", async () => {
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: "The Storm formed.\nThe Storm caused the Power outage." })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const ids1 = [...ctx.dependencyDocs.keys()].sort();
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const ids2 = [...ctx.dependencyDocs.keys()].sort();
      expect(ids2).toEqual(ids1);
      expect(ids2.length).toBeGreaterThan(0);
    });

    test("causal direction is preserved and reverse edges are never fabricated", async () => {
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: "The Storm formed.\nThe Storm caused the Power outage." })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const deps = [...ctx.dependencyDocs.values()].filter((d) => d.relation === "causes");
      expect(deps).toHaveLength(1);
      const events = [...ctx.eventDocs.values()];
      const storm = events.find((e) => e.eventClass === "formation");
      const outage = events.find((e) => e.eventClass === "outage");
      expect(deps[0].sourceEventId).toBe(storm.eventId);
      expect(deps[0].targetEventId).toBe(outage.eventId);
      // No reverse edge outage -> storm.
      expect(deps.filter((d) => d.sourceEventId === outage.eventId && d.targetEventId === storm.eventId)).toHaveLength(0);
    });

    test("multiple supported causes are preserved without contradiction", async () => {
      const docs = [
        nounDoc("a1", { sourceId: "s", extractedContent: "The Tests failed.\nThe Network outage contributed to the Deployment delay.\nThe Tests failure caused the Deployment delay." })
      ];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const deps = [...ctx.dependencyDocs.values()].filter((d) => d.relation === "causes" || d.relation === "contributes_to");
      const delay = [...ctx.eventDocs.values()].find((e) => e.eventClass === "delay");
      const targetingDelay = deps.filter((d) => d.targetEventId === delay.eventId);
      expect(targetingDelay.length).toBeGreaterThanOrEqual(2);
      // No conflict projections were created by multiple causes.
      expect([...ctx.projectionDocs.values()].filter((p) => p.object.state === "conflicted")).toHaveLength(0);
    });

    test("A causes B + B causes C does not persist A causes C", async () => {
      // One artifact so the intermediate event is shared (events are
      // artifact-scoped occurrences; chains live within an evidence region).
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: [
        "The Storm formed.",
        "The Storm caused the Power outage.",
        "The Power outage caused the Server shutdown."
      ].join("\n") })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const causes = [...ctx.dependencyDocs.values()].filter((d) => d.relation === "causes");
      const events = [...ctx.eventDocs.values()];
      const storm = events.find((e) => e.eventClass === "formation");
      const shutdown = events.find((e) => e.eventClass === "shutdown");
      // Direct storm -> shutdown is NEVER persisted (no transitive closure).
      expect(causes.some((d) => d.sourceEventId === storm.eventId && d.targetEventId === shutdown.eventId)).toBe(false);
    });

    test("bounded chain traversal recovers A -> B -> C with hop depth", async () => {
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: [
        "The Storm formed.",
        "The Storm caused the Power outage.",
        "The Power outage caused the Server shutdown."
      ].join("\n") })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      const events = [...ctx.eventDocs.values()];
      const storm = events.find((e) => e.eventClass === "formation");
      const shutdown = events.find((e) => e.eventClass === "shutdown");
      const chain = await dependencyChain({ db: ctx.db, uid: "u1", projectId: "p1", eventId: storm.eventId, maxDepth: 3 });
      // Hop 1: storm -> outage; hop 2: outage -> shutdown.
      const reachesShutdown = chain.some((d) => d.hopDepth === 2 && d.targetEventId === shutdown.eventId);
      expect(reachesShutdown).toBe(true);
      expect(chain.every((d) => d.hopDepth <= 2)).toBe(true);
    });

    test("known event with unknown cause remains cause-unknown (no dependency)", async () => {
      const docs = [nounDoc("a1", { sourceId: "s", extractedContent: "Alice left Acme." })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(ctx.dependencyDocs.size).toBe(0);
      expect(ctx.eventDocs.size).toBe(1);
    });

    test("removal of causal evidence removes the stale dependency", async () => {
      const full = [nounDoc("a1", { sourceId: "s", extractedContent: "Alice left Acme because the Office closed." })];
      const ctx = makeDb({ artifactDocs: full, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(ctx.dependencyDocs.size).toBe(1);
      const partial = makeDb({ artifactDocs: [nounDoc("a1", { sourceId: "s", extractedContent: "Alice left Acme." })], signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: partial.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(partial.dependencyDocs.size).toBe(0);
    });

    test("Bret decision/rejection/selection events create no unsupported causal links", async () => {
      const docs = [nounDoc("conv_1", { sourceId: "s", extractedContent: BRET_SHAPE })];
      const ctx = makeDb({ artifactDocs: docs, signalDocs: [nounDoc("s1", { sourceId: "s1", chronosStatus: "complete" })] });
      await buildErieLedger({ db: ctx.db, uid: "u1", projectId: "p1", caseId: "case_x" });
      expect(ctx.dependencyDocs.size).toBe(0);
    });

    test("ingestion order and discovery order are never causality", () => {
      // Beta's event processed second, with no causal language: no causes edge.
      const d = deps([["a1", "Alice works for Acme.", 0], ["a2", "Alice works for Beta.", 1]]);
      expect(d.filter((x) => x.relation === "causes")).toHaveLength(0);
    });
  });
});
