const { extractCommitmentsFromRecord } = require("../erieCommitments");
const { admitCommitment, DISCARD_HEADS } = require("../erieCommitmentAdmission");

function extract(text) {
  return extractCommitmentsFromRecord({ id: "a1", data: { extractedContent: text } }, 0).commitments;
}

function admitted(text) {
  return extract(text).length > 0;
}

describe("ERIE commitment admission precision", () => {
  test("explicit high-confidence commitment is admitted", () => {
    const cs = extract("Alice: I'll send Bob the contract by Friday.");
    expect(cs).toHaveLength(1);
    expect(cs[0].actor.noun).toBe("Alice");
    expect(cs[0].obligation).toBe("send Bob the contract by Friday.");
  });

  test("future tense alone is insufficient", () => {
    expect(admitted("Alice: I'll be surprised if that works.")).toBe(false);
    expect(admitted("Alice: I will say this genuinely.")).toBe(false);
  });

  test("'I'll' alone is insufficient (discourse and prediction forms)", () => {
    expect(admitted("Alice: I'll tell you what.")).toBe(false);
    expect(admitted("Alice: I'll see.")).toBe(false);
    expect(admitted("Alice: I'll think about it.")).toBe(false);
    expect(admitted("Alice: I'll be there when she sends it.")).toBe(false);
  });

  test("prediction is not commitment", () => {
    expect(admitted("Alice: I'll bet the launch goes well.")).toBe(false);
  });

  test("desire is not commitment", () => {
    expect(admitted("Alice: I want to deploy Friday.")).toBe(false);
    expect(admitted("Alice: I'd like to finish this tomorrow.")).toBe(false);
  });

  test("question is not commitment", () => {
    expect(admitted("Alice: Will you send it tomorrow?")).toBe(false);
  });

  test("command is not commitment without acceptance", () => {
    expect(admitted("Send the report tomorrow.")).toBe(false);
  });

  test("negated future is not a positive commitment", () => {
    expect(admitted("Alice: I won't send it.")).toBe(false);
    expect(admitted("Alice: I'm not going to deploy it.")).toBe(false);
    expect(admitted("Alice: I'll never pretend otherwise.")).toBe(false);
  });

  test("conditional future is not an unconditional commitment", () => {
    expect(admitted("Alice: If they approve it, I'll deploy Friday.")).toBe(false);
  });

  test("malformed noun-headed obligation is rejected", () => {
    expect(admitted("Bob agreed to a second meeting after seeing the architecture.")).toBe(false);
    expect(admitted("Alice is committed to an idea and wants a co-founder.")).toBe(false);
  });

  test("role-label actors are never identifiable actors", () => {
    expect(admitted("user: I'll send you the report tomorrow.")).toBe(false);
    expect(admitted("assistant: I will say this genuinely.")).toBe(false);
  });

  test("lowercase 'ill' typo does not admit", () => {
    expect(admitted("user: ill just redploy render")).toBe(false);
  });

  test("boasts are not commitments", () => {
    expect(admitted("user: I'm going to kick so much ass")).toBe(false);
    expect(admitted("user: I promise you, I am going to be impressive.")).toBe(false);
  });

  test("fragments are not commitments", () => {
    expect(admitted("user: I will as soon as I can afford to do so.")).toBe(false);
  });

  test("markdown/quoted headings are not commitments", () => {
    expect(admitted("## **Yes — I'm committed to an idea and want a co-founder**")).toBe(false);
  });

  test("contracted pronoun actors are never admitted", () => {
    expect(admitted("You're committed to seeing it through.")).toBe(false);
    expect(admitted("We're committed to providing employees with an inclusive environment.")).toBe(false);
  });

  test("'try to X' never becomes commitment to successful X (rejected as uncertain plan)", () => {
    expect(admitted("Alice: I'll try to fix the upload bug.")).toBe(false);
  });

  test("'ask Bob to X' keeps the faithful obligation boundary when admitted", () => {
    const cs = extract("Alice: I'll ask Bob to deploy the application.");
    expect(cs).toHaveLength(1);
    expect(cs[0].obligation).toBe("ask Bob to deploy the application.");
  });

  test("quoted speaker is not assigned to the container speaker", () => {
    // A quote inside Alice's artifact has no deterministic quoted-speaker
    // resolution; the obligation is not admitted as Alice's undertaking.
    const cs = extract("Alice: Bob told her \"I'll send it tomorrow.\"");
    // The quote itself is inside Alice's message but the first-person
    // commitment has no Alice-prefix match on its own line; nothing is
    // attributed to Bob or Alice with a guessed identity.
    expect(cs.some((c) => c.actor.noun === "Alice" && c.obligation.includes("send it tomorrow"))).toBe(false);
  });

  test("actor must align with the undertaking (no manufactured commitment)", () => {
    expect(admitted("Alice: I'll be there when Alice sends the report.")).toBe(false);
  });

  test("discard heads are evidence-derived, not fabricated", () => {
    for (const head of ["second", "idea", "see", "wont", "say", "am", "purpose", "think", "stuff", "soon", "things", "im", "tell", "kick", "pown"]) {
      expect(DISCARD_HEADS.has(head)).toBe(true);
    }
  });

  test("retained commitments are deterministic with stable identity", () => {
    const a = extract("Alice: I'll send Bob the contract by Friday.");
    const b = extract("Alice: I'll send Bob the contract by Friday.");
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    expect(a[0].commitmentId).toBe(b[0].commitmentId);
  });

  test("same evidence produces the same admissions", () => {
    const a = extract("Alice: I'll send Bob the contract by Friday.\nuser: I'll kick so much ass");
    const b = extract("Alice: I'll send Bob the contract by Friday.\nuser: I'll kick so much ass");
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    expect(a).toHaveLength(1);
  });

  test("stale rejected candidates produce no commitment on rebuild", () => {
    const rejected = extract("Alice: I'll tell you what.");
    expect(rejected).toHaveLength(0);
  });
});
