const { buildNoEvidenceResponse, stripReasoningPreamble, compactSherlockAnswer } = require("../sherlockRetrievalResponse");

describe("Ask Sherlock output integrity (beta findings regression)", () => {
  test("numbered section list is cleaned: no literal '1. Answer'", () => {
    const raw = "1. Answer: The business was named Second Rise. 2. Support: He said \"Okay, decided: Second Rise it is\". 3. Confidence: High.";
    const out = compactSherlockAnswer(raw);
    expect(out).not.toMatch(/\b1\.\s*Answer/i);
    expect(out).not.toMatch(/^\s*\d+[.)]/);
    expect(out).toContain("Second Rise");
  });

  test("dangling numbered marker is never emitted", () => {
    const out = compactSherlockAnswer("1. Answer: Second Rise. 2.");
    expect(out).not.toMatch(/\b2\.\s*$/);
    expect(out).not.toMatch(/^\s*\d+[.)]\s*$/);
    expect(out).toContain("Second Rise");
  });

  test("compaction preserves complete sentences — never truncates mid-sentence", () => {
    const long = "The business was named Second Rise after weeks of deliberation, and Crumb Together was rejected. " + "x".repeat(900);
    const out = compactSherlockAnswer(long);
    expect(out).not.toContain("x".repeat(50));
    expect(out.length).toBeLessThan(800);
    const sentences = out.split(/(?<=[.!?])\s+/);
    for (const s of sentences) {
      expect(s.trim().length).toBeGreaterThan(0);
    }
    expect(out.endsWith("rejected.")).toBe(true);
  });

  test("internal section labels are removed even without numbers", () => {
    const out = compactSherlockAnswer("Answer: Second Rise. Support: The decision message said so.");
    expect(out).not.toMatch(/^answer\s*:/i);
    expect(out).not.toMatch(/support\s*:/i);
    expect(out).toContain("Second Rise");
  });

  test("trailing confidence residue is dropped", () => {
    const out = compactSherlockAnswer("1. Answer: Second Rise. 2. Confidence: High.");
    expect(out).not.toMatch(/high\.?$/i);
  });

  test("raw correct model answer survives parsing unchanged", () => {
    const clean = "They named the business Second Rise. The decision message confirmed it.";
    expect(compactSherlockAnswer(clean)).toBe(clean);
  });

  test("newline-numbered sections (the model's actual format) are cleaned", () => {
    const raw = [
      "1. Answer",
      "Bret, the business was named Second Rise, and the name Crumb Together was rejected.",
      "",
      "2. Supporting evidence",
      "In the recovered records, Alex confirmed deciding on \"Second Rise\".",
      "",
      "3. Confidence level",
      "High.",
      "",
      "4. Sources",
      "Bakery and location planning [1]"
    ].join("\n");
    const out = compactSherlockAnswer(raw);
    expect(out).toContain("Second Rise");
    expect(out).not.toMatch(/\b1\.\s*Answer/i);
    expect(out).not.toMatch(/Supporting evidence/i);
    expect(out).not.toMatch(/Confidence level/i);
    expect(out).not.toMatch(/Sources/i);
    expect(out).not.toMatch(/\[1\]/);
    expect(out).not.toMatch(/High\.?$/i);
  });

  test("reasoning preamble strip handles 'Based on...' openers without dropping the answer", () => {
    const out = stripReasoningPreamble("Based on the evidence, they chose Second Rise. The decision was final.");
    expect(out).toContain("chose Second Rise");
    expect(out).not.toMatch(/^based on/i);
    expect(out.startsWith("They chose")).toBe(true);
  });

  test("reasoning preamble strip never damages a plain answer", () => {
    const answer = "Second Rise was the chosen name. The sister rejected Crumb Together.";
    expect(stripReasoningPreamble(answer)).toBe(answer);
  });

  test("no-evidence contract: retrieval miss is uncertainty, never absence proof", () => {
    const built = buildNoEvidenceResponse({ searchedCount: 40, dateRangeSearched: null, variants: ["arc", "arca"] });
    expect(built.response).not.toMatch(/records do not state/i);
    expect(built.response).not.toMatch(/no selection was finalized/i);
    expect(built.response).not.toMatch(/prove(s|d)?\s+(the\s+)?(event|decision|selection).*(did not|never)/i);
    expect(built.response).toContain("did not find evidence for that");
    expect(built.confidence.level).toBe("insufficient");
  });

  test("malformed label-only fragments collapse to nothing (caller rejects and falls back)", () => {
    expect(compactSherlockAnswer("2.")).toBe("");
    expect(compactSherlockAnswer("1. Answer")).toBe("");
    expect(compactSherlockAnswer("1. Answer\n")).toBe("");
  });
});
