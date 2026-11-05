const { isHistoryQuestion } = require("../historyQuery");

describe("isHistoryQuestion", () => {
  test("detects when/date/start/origin/history questions", () => {
    expect(isHistoryQuestion("when did i start working on the ARC?")).toBe(true);
    expect(isHistoryQuestion("What date did the project begin?")).toBe(true);
    expect(isHistoryQuestion("When was the first commit?")).toBe(true);
    expect(isHistoryQuestion("What is the origin of the ARCHETRON repo?")).toBe(true);
    expect(isHistoryQuestion("Tell me the history of this case")).toBe(true);
    expect(isHistoryQuestion("Show the timeline for the case")).toBe(true);
    expect(isHistoryQuestion("When did we begin the ARCA engine?")).toBe(true);
  });

  test("does not force summary-first for ordinary questions", () => {
    expect(isHistoryQuestion("Summarize the evidence in this case")).toBe(false);
    expect(isHistoryQuestion("Who worked on the ARC?")).toBe(false);
    expect(isHistoryQuestion("What was decided about the evidence?")).toBe(false);
    expect(isHistoryQuestion("")).toBe(false);
  });
});
