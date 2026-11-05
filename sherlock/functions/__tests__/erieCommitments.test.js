const {
  extractCommitmentsFromRecord,
  evaluateFulfillment,
  commitmentId,
  STATE_OPEN,
  STATE_FULFILLED,
  STATE_UNFULFILLED,
  STATE_CONFLICTED,
  STATE_UNKNOWN,
  DEADLINE_UNKNOWN,
  DEADLINE_ON_TIME,
  DEADLINE_LATE
} = require("../erieCommitments");
const { extractEventsFromRecord, eventIdentity } = require("../erieLedger");

function rec(id, text) {
  return { id, data: { extractedContent: text } };
}

function withIds(events, artifactId) {
  for (const e of events) {
    e.caseId = "case_x";
    e.eventId = eventIdentity({ caseId: "case_x", eventClass: e.eventClass, subject: e.subject, values: e.values, artifactId, occurrenceIndex: e.occurrenceIndex });
  }
  return events;
}

function eventsFrom(docs) {
  const out = [];
  docs.forEach(([id, text], idx) => {
    out.push(...withIds(extractEventsFromRecord(rec(id, text), idx), id));
  });
  return out;
}

function commitFrom(text) {
  const { commitments } = extractCommitmentsFromRecord(rec("c1", text), 0);
  return commitments[0];
}

describe("ERIE commitments, obligations, fulfillment", () => {
  describe("commitment extraction", () => {
    test("explicit speaker commitment is deterministic", () => {
      const a = extractCommitmentsFromRecord(rec("a1", "Alice: I'll send Bob the contract by Friday."), 0);
      const b = extractCommitmentsFromRecord(rec("a1", "Alice: I'll send Bob the contract by Friday."), 0);
      expect(JSON.stringify(a.commitments)).toBe(JSON.stringify(b.commitments));
      const c = a.commitments[0];
      expect(c.actor.noun).toBe("Alice");
      expect(c.obligation).toContain("send");
      expect(c.recipient.noun).toBe("Bob");
      expect(c.deadlineRaw).toBe("Friday");
      expect(c.commitmentEvidenceRefs.length).toBeGreaterThan(0);
    });

    test("speculative intent never creates a commitment", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "Alice: maybe I'll send it.\nBob: I could deliver that."), 0);
      expect(out.commitments).toHaveLength(0);
    });

    test("unresolved speaker is never guessed", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "I'll send the contract."), 0);
      expect(out.commitments).toHaveLength(0);
    });

    test("named third-party commitment extracts the actor", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "Alice agreed to complete the migration."), 0);
      expect(out.commitments[0].actor.noun).toBe("Alice");
      expect(out.commitments[0].obligation).toContain("migration");
    });

    test("commitment identity is stable and evidence-scoped", () => {
      const c1 = commitFrom("Alice: I'll send Bob the contract by Friday.");
      const c2 = commitFrom("Alice: I'll send Bob the contract by Friday.");
      expect(commitmentId("case", c1.actor.normalizedNoun, c1.normalizedObligation, "c1", c1.occurrenceIndex))
        .toBe(commitmentId("case", c2.actor.normalizedNoun, c2.normalizedObligation, "c1", c2.occurrenceIndex));
      const c3 = commitFrom("Alice: I'll send Bob the invoice by Friday.");
      expect(c3.normalizedObligation).not.toBe(c1.normalizedObligation);
    });
  });

  describe("fulfillment evaluation", () => {
    const commitment = commitFrom("Alice: I'll send Bob the contract by Friday.");

    test("correct actor/action/object with recipient fulfills; deadline on time", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Alice sent the contract to Bob Thursday."]]));
      expect(result.state).toBe(STATE_FULFILLED);
      expect(result.deadlineState).toBe(DEADLINE_ON_TIME);
    });

    test("late fulfillment remains fulfilled with late deadline performance", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Alice sent the contract to Bob Saturday."]]));
      expect(result.state).toBe(STATE_FULFILLED);
      expect(result.deadlineState).toBe(DEADLINE_LATE);
    });

    test("wrong actor never fulfills", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Bob sent the contract to Bob Friday."]]));
      expect(result.state).toBe(STATE_OPEN);
      expect(result.fulfillmentEvents).toHaveLength(0);
    });

    test("wrong object never fulfills", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Alice sent the invoice to Bob Friday."]]));
      expect(result.state).toBe(STATE_OPEN);
    });

    test("wrong recipient never fulfills when recipient is material", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Alice sent the contract to Carol Friday."]]));
      expect(result.state).toBe(STATE_OPEN);
    });

    test("explicit non-fulfillment creates unfulfilled", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([["f1", "Alice never sent the contract."]]));
      expect(result.state).toBe(STATE_UNFULFILLED);
    });

    test("no fulfillment and no failure evidence stays open", () => {
      const result = evaluateFulfillment(commitment, []);
      expect(result.state).toBe(STATE_OPEN);
    });

    test("conflicting evidence creates conflicted without a forced winner", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([
        ["f1", "Alice sent the contract to Bob Friday."],
        ["f2", "Alice never sent the contract."]
      ]));
      expect(result.state).toBe(STATE_CONFLICTED);
      expect(result.fulfillmentEvents.length).toBeGreaterThanOrEqual(2);
    });

    test("legitimate chronology resolves the conflict", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([
        ["f1", "Alice has not sent the contract."],
        ["f2", "Alice has now sent the contract to Bob."]
      ]));
      expect(result.state).toBe(STATE_FULFILLED);
    });

    test("system timestamps are never chronology", () => {
      const result = evaluateFulfillment(commitment, eventsFrom([
        ["f1", "Alice sent the contract to Bob Friday."],
        ["f2", "Alice never sent the contract."]
      ]));
      expect(result.state).toBe(STATE_CONFLICTED);
    });

    test("deadline passage alone is not violation", () => {
      // Fulfillment absent; no failure evidence; the commitment's deadline
      // exists but nothing asserts the miss.
      const result = evaluateFulfillment(commitment, []);
      expect(result.state).toBe(STATE_OPEN);
      expect(result.deadlineState).toBe(DEADLINE_UNKNOWN);
    });

    test("obligation without a fulfillment-capable class stays unknown", () => {
      const c = commitFrom("Alice: I'll bake a Cake by Friday.");
      const result = evaluateFulfillment(c, eventsFrom([["f1", "Alice baked a Cake Thursday."]]));
      expect(result.state).toBe(STATE_UNKNOWN);
    });

    test("relative deadline never resolves from ingestion time", () => {
      const c = commitFrom("Alice: I'll send Bob the contract tomorrow.");
      expect(c.deadlineRaw).toBeNull(); // no by/before expression
      expect(c.deadlineResolved).toBeUndefined();
    });
  });

  describe("target/event/criterion boundaries", () => {
    test("target language is never a commitment", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "We want to launch Friday."), 0);
      expect(out.commitments).toHaveLength(0);
    });

    test("event language is never a commitment", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "Alice deployed the application."), 0);
      expect(out.commitments).toHaveLength(0);
    });

    test("criterion language is never a commitment and assigns no responsibility", () => {
      const out = extractCommitmentsFromRecord(rec("a1", "Launch requires tests to pass."), 0);
      expect(out.commitments).toHaveLength(0);
    });

    test("Bret decisions/selections/rejections create no commitments", () => {
      const bret = [
        "Alex: my sister said Crumb Together is too cute, she rejected it hard.",
        "Alex: Okay, decided: Second Rise it is.",
        "Alex: Going with the Sellwood spot."
      ].join("\n");
      const out = extractCommitmentsFromRecord(rec("conv_1", bret), 0);
      expect(out.commitments).toHaveLength(0);
    });
  });
});
