import test from "node:test";
import assert from "node:assert/strict";
import { generateSuggestions, computeContextType, SUGGESTION_DEFINITIONS } from "../src/sherlockCompanionModel.js";

/* ─── computeContextType ─── */

test("computeContextType returns 'case' for case workspace", () => {
    assert.equal(computeContextType("case", "case-overview"), "case");
    assert.equal(computeContextType("case", "case-ingestion"), "case");
    assert.equal(computeContextType("case", "case-inventory"), "case");
});

test("computeContextType returns 'investigation' for investigation workspace", () => {
    assert.equal(computeContextType("investigation", "inv-overview"), "investigation");
    assert.equal(computeContextType("investigation", "inv-evidence"), "investigation");
    assert.equal(computeContextType("investigation", "inv-ledger"), "investigation");
});

test("computeContextType returns 'results' for report workspace", () => {
    assert.equal(computeContextType("report", "report-summary"), "results");
    assert.equal(computeContextType("report", "report-reports"), "results");
});

test("computeContextType returns 'results' for export workspace", () => {
    assert.equal(computeContextType("export", "exp-export"), "results");
    assert.equal(computeContextType("export", "exp-archive"), "results");
});

test("computeContextType returns 'investigation' for evidence and timeline workspaces", () => {
    assert.equal(computeContextType("evidence", "evidence-view"), "investigation");
    assert.equal(computeContextType("timeline", "inv-timeline"), "investigation");
});

test("computeContextType returns 'universal' for unknown workspace", () => {
    assert.equal(computeContextType("unknown", null), "universal");
});

/* ─── generateSuggestions — CASE workspace ─── */

test("generateSuggestions returns case suggestions in case workspace", () => {
    const suggestions = generateSuggestions({ workspace: "case", tab: "case-overview", investigation: {}, data: {} });
    const labels = suggestions.map((s) => s.label);
    assert.ok(labels.includes("How do I add more evidence?"));
});

test("generateSuggestions includes start-investigation only when evidence exists", () => {
    const empty = generateSuggestions({ workspace: "case", tab: "case-overview", investigation: {}, data: {} });
    const emptyLabels = empty.map((s) => s.id);
    assert.ok(!emptyLabels.includes("start-investigation"));

    const withEvidence = generateSuggestions({ workspace: "case", tab: "case-overview", investigation: { id: "inv-1" }, data: { evidence: [1, 2] } });
    const withLabels = withEvidence.map((s) => s.id);
    assert.ok(withLabels.includes("start-investigation"));
});

test("generateSuggestions includes case-progress when investigation exists", () => {
    const without = generateSuggestions({ workspace: "case", tab: "case-overview", investigation: {}, data: {} });
    assert.ok(!without.some((s) => s.id === "case-progress"));

    const withInv = generateSuggestions({ workspace: "case", tab: "case-ingestion", investigation: { id: "inv-1" }, data: {} });
    assert.ok(withInv.some((s) => s.id === "case-progress"));
});

/* ─── generateSuggestions — INVESTIGATION workspace ─── */

test("generateSuggestions returns investigation suggestions", () => {
    const suggestions = generateSuggestions({
        workspace: "investigation", tab: "inv-overview",
        investigation: { id: "inv-1" },
        data: { synthesis: { contradictions: ["C1"] }, evidence: [1], tasks: [1], findings: [1], decisions: [1] },
    });
    const labels = suggestions.map((s) => s.label);
    assert.ok(labels.includes("Summarize this investigation"));
    assert.ok(labels.includes("Show contradictory evidence"));
});

test("generateSuggestions excludes contradictions when none exist", () => {
    const suggestions = generateSuggestions({
        workspace: "investigation", tab: "inv-overview",
        investigation: { id: "inv-1" },
        data: { synthesis: {}, evidence: [1] },
    });
    assert.ok(!suggestions.some((s) => s.id === "show-contradictions"));
});

test("generateSuggestions includes evidence-status only when evidence exists", () => {
    const without = generateSuggestions({ workspace: "investigation", tab: "inv-evidence", investigation: {}, data: {} });
    assert.ok(!without.some((s) => s.id === "evidence-status"));

    const withEv = generateSuggestions({
        workspace: "investigation", tab: "inv-evidence",
        investigation: {}, data: { evidence: [1] },
    });
    assert.ok(withEv.some((s) => s.id === "evidence-status"));
});

test("generateSuggestions includes timeline-events when tasks or findings exist", () => {
    const without = generateSuggestions({ workspace: "investigation", tab: "inv-timeline", investigation: {}, data: {} });
    assert.ok(!without.some((s) => s.id === "timeline-events"));

    const withTasks = generateSuggestions({
        workspace: "investigation", tab: "inv-timeline",
        investigation: {}, data: { tasks: [1] },
    });
    assert.ok(withTasks.some((s) => s.id === "timeline-events"));

    const withFindings = generateSuggestions({
        workspace: "investigation", tab: "inv-timeline",
        investigation: {}, data: { findings: [1] },
    });
    assert.ok(withFindings.some((s) => s.id === "timeline-events"));
});

/* ─── generateSuggestions — REPORT workspace ─── */

test("generateSuggestions returns results-specific suggestions in report workspace", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: {
            synthesis: { confidence: 0.8, evidenceQuality: "strong", summary: "S1", conclusion: "C1", recommendations: ["R1"], contradictions: ["C1"] },
        },
    });
    const labels = suggestions.map((s) => s.label);
    assert.ok(labels.includes("Explain confidence"));
    assert.ok(labels.includes("Summarize for legal review"));
    assert.ok(labels.includes("What are recommended next steps?"));
    assert.ok(labels.includes("Show contradictory evidence"));
});

test("generateSuggestions excludes explain-confidence when no synthesis confidence", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: {} },
    });
    assert.ok(!suggestions.some((s) => s.id === "explain-confidence"));
});

test("generateSuggestions excludes legal-review when no summary or conclusion", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: { confidence: 0.8 } },
    });
    assert.ok(!suggestions.some((s) => s.id === "legal-review"));
});

test("generateSuggestions excludes next-steps when no recommendations", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: { confidence: 0.8 } },
    });
    assert.ok(!suggestions.some((s) => s.id === "next-steps"));
});

test("generateSuggestions includes missing-evidence when confidence is low", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: { confidence: 0.3 } },
    });
    assert.ok(suggestions.some((s) => s.id === "missing-evidence"));
});

test("generateSuggestions excludes missing-evidence when confidence is high", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: { confidence: 0.85 } },
    });
    assert.ok(!suggestions.some((s) => s.id === "missing-evidence"));
});

/* ─── SUGGESTION_DEFINITIONS integrity ─── */

test("all suggestion definitions have required fields", () => {
    for (const s of SUGGESTION_DEFINITIONS) {
        assert.ok(s.id, `Suggestion missing id: ${JSON.stringify(s)}`);
        assert.ok(s.label, `Suggestion ${s.id} missing label`);
        assert.ok(s.prompt, `Suggestion ${s.id} missing prompt`);
        assert.ok(Array.isArray(s.contextTypes), `Suggestion ${s.id} missing contextTypes array`);
        assert.equal(typeof s.condition, "function", `Suggestion ${s.id} missing condition function`);
    }
});

test("no duplicate suggestion IDs", () => {
    const ids = SUGGESTION_DEFINITIONS.map((s) => s.id);
    const unique = new Set(ids);
    assert.equal(ids.length, unique.size, "Duplicate suggestion IDs found");
});

test("all suggestion contextTypes are valid", () => {
    const valid = new Set(["case", "investigation", "results", "universal"]);
    for (const s of SUGGESTION_DEFINITIONS) {
        for (const ct of s.contextTypes) {
            assert.ok(valid.has(ct), `Suggestion ${s.id} has invalid contextType: ${ct}`);
        }
    }
});

/* ─── output shape ─── */

test("each suggestion output has correct shape", () => {
    const suggestions = generateSuggestions({
        workspace: "report", tab: "report-summary",
        investigation: { id: "inv-1" },
        data: { synthesis: { confidence: 0.9, evidenceQuality: "strong", summary: "S", conclusion: "C", recommendations: ["R"], contradictions: ["C1"] } },
    });
    for (const s of suggestions) {
        assert.equal(typeof s.id, "string");
        assert.equal(typeof s.label, "string");
        assert.equal(typeof s.prompt, "string");
        assert.equal(typeof s.contextType, "string");
        assert.equal(s.enabled, true);
    }
});

test("generateSuggestions returns empty for empty context", () => {
    const suggestions = generateSuggestions({});
    assert.ok(Array.isArray(suggestions));
});
