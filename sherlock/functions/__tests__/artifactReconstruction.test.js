const {
  timestampIso,
  reconstructionWarnings,
  reconstructText
} = require("../artifactReconstruction");

describe("artifact reconstruction", () => {
  test("preserves markdown, tables, lists, quotes, links, and fenced code", () => {
    const markdown = [
      "# Build Plan", "", "| Item | State |", "| --- | --- |", "| API | done |", "",
      "1. Preserve order", "2. Export files", "", "> canonical evidence", "",
      "[Source](https://example.com)", "", "```js", "const ready = true;", "```", "", "---"
    ].join("\n");
    expect(reconstructText({}, { type: "document" }, markdown)).toBe(markdown);
  });

  test("conversation reconstruction removes speaker labels and bounded wrapper chrome", () => {
    const source = "user: prompt wrapper\n\nassistant: Here is the requested document:\n# Result\n\n- clean";
    expect(reconstructText({ sourceMessageRange: { start: 1, end: 1 } }, { type: "conversation" }, source))
      .toBe("# Result\n\n- clean");
  });

  test("warnings remain metadata and cover fragments, low confidence, and duplicates", () => {
    const warnings = reconstructionWarnings({
      confidence: 0.3, sourceMessageRange: { start: 2, end: 3 }, exactDuplicateOf: "recovery_a"
    }, "content");
    expect(warnings).toEqual(expect.arrayContaining(["FRAGMENT_RECONSTRUCTED", "LOW_CONFIDENCE", "POSSIBLE_DUPLICATE"]));
    expect("content").not.toContain(warnings[0]);
  });

  test("Firestore timestamps become stable ISO dates", () => {
    expect(timestampIso({ _seconds: 1767225600 })).toBe("2026-01-01T00:00:00.000Z");
  });
});
