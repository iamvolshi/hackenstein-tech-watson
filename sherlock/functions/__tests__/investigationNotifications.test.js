const { completionReady, reportTitle, reportUrl } = require("../investigationNotifications");

describe("investigation completion notifications", () => {
  test("requires both successful investigation completion and an available report", () => {
    expect(completionReady({ status: "complete", progressivePhase: "completed" }, { status: "complete" })).toBe(true);
    expect(completionReady({ status: "failed", progressivePhase: "failed" }, { status: "complete" })).toBe(false);
    expect(completionReady({ status: "complete", progressivePhase: "completed" }, { status: "failed" })).toBe(false);
    expect(completionReady({ status: "complete", progressivePhase: "completed" }, null)).toBe(false);
  });

  test("report metadata is bounded and deep-linked", () => {
    expect(reportTitle({ title: "Case report" }, {})).toBe("Case report");
    expect(reportTitle({ title: "x".repeat(300) }, {}).length).toBe(160);
    expect(reportUrl("inv 1")).toBe("https://sherlock-xprize.web.app/app?view=reports&report=inv%201");
  });
});
