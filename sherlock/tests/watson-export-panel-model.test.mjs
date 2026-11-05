import { test } from "node:test";
import assert from "node:assert/strict";
import { watsonExportPanelState, watsonExportGeneratedLabel, watsonExportHistory } from "../src/watsonExportPanelModel.js";
import { cleanReportText, normalizeWatsonPdfContent, buildWatsonPdfFilename } from "../src/watsonPdfExport.js";

test("ready WATSON export renders the ready state with real metadata", () => {
  const state = watsonExportPanelState({
    exportDoc: { status: "ready", reportStatus: "complete", label: "WATSON Premium Report", caseId: "case_x", completedAt: 1700000000000 },
    generationDoc: { status: "complete" },
    caseId: "case_x"
  });
  assert.equal(state.kind, "ready");
  assert.equal(state.stageLabel, "READY");
  assert.equal(state.reportLabel, "WATSON Premium Report");
  assert.equal(state.caseId, "case_x");
  assert.equal(state.generatedAtMs, 1700000000000);
});

test("active generation state renders the real stage", () => {
  const state = watsonExportPanelState({
    exportDoc: null,
    generationDoc: { status: "generating", updatedAt: Date.now() - 30000 }
  });
  assert.equal(state.kind, "active");
  assert.equal(state.stageLabel, "BUILDING REPORT");
  assert.equal(state.lastUpdateLabel, "just now");
});

test("failed state renders safely without raw internals", () => {
  const state = watsonExportPanelState({
    exportDoc: null,
    generationDoc: { status: "failed", failureCode: "FAILURE_WRITE_FAILED", failureMessage: "Export write failed" }
  });
  assert.equal(state.kind, "failed");
  assert.equal(state.stageLabel, "FAILED");
  assert.equal(state.failureCode, "FAILURE_WRITE_FAILED");
  assert.equal(state.failureMessage, "Export write failed");
});

test("no report state renders an honest empty state", () => {
  const state = watsonExportPanelState({ exportDoc: null, generationDoc: null, caseId: "case_x" });
  assert.equal(state.kind, "empty");
});

test("ready export is authoritative even if generation doc lags", () => {
  const state = watsonExportPanelState({
    exportDoc: { status: "ready", reportStatus: "complete", label: "WATSON Premium Report" },
    generationDoc: { status: "requested" }
  });
  assert.equal(state.kind, "ready");
});

test("generated label formats the timestamp", () => {
  const d = new Date(2026, 7, 14, 17, 7, 0).getTime();
  const label = watsonExportGeneratedLabel(d);
  assert.ok(label.includes("2026"));
  assert.ok(label.includes("Aug"));
  assert.equal(watsonExportGeneratedLabel(null), null);
});

test("cleanReportText strips the Markdown subset WATSON produces", () => {
  assert.equal(cleanReportText("**Bold** and `filename.txt` and *italic*"), "Bold and filename.txt and italic");
  assert.equal(cleanReportText("## Not a heading we re-render\nbody"), "Not a heading we re-render\nbody");
  assert.equal(cleanReportText("line one\n\n\n\nline two"), "line one\n\nline two");
});

test("canonical report maps into PDF content preserving sections and metadata", () => {
  const report = {
    title: "WATSON Premium Report",
    summary: "Recovered evidence was reconstructed.",
    caseId: "case_x",
    projectId: "proj_p",
    completedAt: new Date(2026, 7, 14, 17, 7, 29),
    evidenceCounts: { artifacts: 50, sources: 1, timelineEvents: 100 },
    sections: [
      { heading: "WATSON Premium Report", body: "" },
      { heading: "Recovery summary", body: "The available timeline indicates **117 conversations**." },
      { heading: "Key observations", body: "`file_0001.txt` was flagged." }
    ],
    citations: [{ artifactId: "src_a", fileName: "file_0001.txt" }]
  };
  const content = normalizeWatsonPdfContent(report);
  assert.equal(content.title, "WATSON Premium Report");
  assert.equal(content.caseId, "case_x");
  assert.equal(content.completedAtMs, new Date(2026, 7, 14, 17, 7, 29).getTime());
  assert.equal(content.evidenceCounts.artifacts, 50);
  // empty-title section skipped; content sections preserved by canonical name
  assert.deepEqual(content.sections.map((s) => s.heading), ["Recovery summary", "Key observations"]);
  assert.ok(content.sections[0].body.includes("117 conversations"));
  assert.ok(content.sections[1].body.includes("file_0001.txt"));
  assert.equal(content.citations.length, 1);
  assert.equal(content.citations[0].fileName, "file_0001.txt");
});

test("PDF filename ends in .pdf and embeds case + date", () => {
  const content = { caseId: "case_x", completedAtMs: new Date(2026, 7, 14).getTime() };
  const name = buildWatsonPdfFilename(content);
  assert.ok(name.endsWith(".pdf"));
  assert.ok(name.includes("case_x"));
  assert.ok(name.includes("2026-08-14"));
  assert.ok(!name.endsWith(".md"));
});

test("long content does not lose sections in normalization", () => {
  const longBody = Array.from({ length: 200 }, (_, i) => `Paragraph ${i} with evidence reference #${i}.`).join("\n\n");
  const content = normalizeWatsonPdfContent({ sections: [{ heading: "Evidence-supported findings", body: longBody }] });
  assert.equal(content.sections.length, 1);
  assert.ok(content.sections[0].body.includes("Paragraph 199"));
});

test("missing canonical report fails safely at the normalization boundary", () => {
  const content = normalizeWatsonPdfContent(null);
  assert.equal(content.title, "WATSON Premium Report");
  assert.equal(content.caseId, null);
  assert.deepEqual(content.sections, []);
  assert.deepEqual(content.citations, []);
});

test("PDF filename contains the unique report identity and a date", () => {
  const content = { caseId: "case_x", reportId: "gen_abc123", completedAtMs: new Date(2026, 7, 14).getTime() };
  const name = buildWatsonPdfFilename(content);
  assert.ok(name.endsWith(".pdf"));
  assert.ok(name.includes("case_x"));
  assert.ok(name.includes("gen_abc123"));
  assert.ok(name.includes("2026-08-14"));
  assert.ok(!name.endsWith(".md"));
});

test("reports with different generationIds never produce the same filename", () => {
  const stamp = new Date(2026, 7, 14).getTime();
  const a = buildWatsonPdfFilename({ caseId: "case_x", reportId: "gen_1", completedAtMs: stamp });
  const b = buildWatsonPdfFilename({ caseId: "case_x", reportId: "gen_2", completedAtMs: stamp });
  assert.notEqual(a, b);
});

test("history keeps every report as an independent entry, newest first", () => {
  const older = { id: "gen_old", data: { status: "ready", reportStatus: "complete", caseId: "case_x", reportPath: "users/u/watsonReports/case_x/reports/gen_old", label: "WATSON Premium Report", completedAt: 1000 } };
  const newer = { id: "gen_new", data: { status: "ready", reportStatus: "complete", caseId: "case_x", reportPath: "users/u/watsonReports/case_x/reports/gen_new", label: "WATSON Premium Report", completedAt: 2000 } };
  const history = watsonExportHistory([older, newer]);
  assert.equal(history.length, 2);
  assert.equal(history[0].id, "gen_new");
  assert.equal(history[1].id, "gen_old");
  assert.equal(history[0].reportPath, "users/u/watsonReports/case_x/reports/gen_new");
  assert.equal(history[1].reportPath, "users/u/watsonReports/case_x/reports/gen_old");
  assert.equal(history[0].ready, true);
});

test("history marks non-ready and legacy entries without dropping them", () => {
  const legacy = { id: "case_x", data: { status: "ready", reportStatus: "complete", caseId: "case_x", reportPath: "users/u/watsonReports/case_x/reports/current", completedAt: 500 } };
  const pending = { id: "gen_3", data: { status: "queued", caseId: "case_x", completedAt: null } };
  const history = watsonExportHistory([legacy, pending]);
  assert.equal(history.length, 2);
  assert.equal(history[1].id, "gen_3");
  assert.equal(history[1].ready, false);
  assert.ok(history.some((h) => h.id === "case_x"));
});
