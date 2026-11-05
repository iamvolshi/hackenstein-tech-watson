import test from "node:test";
import assert from "node:assert/strict";
import {
    buildInvestigationOutcome,
    buildResultsSummary
} from "../src/resultsSummaryModel.js";

test("terminal complete outcome enables export CTA", () => {
    const out = buildInvestigationOutcome({ status: "complete" });
    assert.equal(out.isTerminal, true);
    assert.equal(out.isError, false);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, true);
});

test("terminal complete_with_warnings outcome enables export CTA", () => {
    const out = buildInvestigationOutcome({ status: "complete", hasWarnings: true });
    assert.equal(out.key, "COMPLETE_WITH_WARNINGS");
    assert.equal(out.isTerminal, true);
    assert.equal(out.isError, false);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, true);
});

test("terminal failed outcome hides export CTA", () => {
    const out = buildInvestigationOutcome({ status: "failed" });
    assert.equal(out.isTerminal, true);
    assert.equal(out.isError, true);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, false);
});

test("terminal cancelled outcome hides export CTA", () => {
    const out = buildInvestigationOutcome({ status: "cancelled" });
    assert.equal(out.isTerminal, true);
    assert.equal(out.isError, true);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, false);
});

test("non-terminal active outcome hides export CTA", () => {
    const out = buildInvestigationOutcome({ status: "active" });
    assert.equal(out.isTerminal, false);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, false);
});

test("non-terminal processing outcome hides export CTA", () => {
    const out = buildInvestigationOutcome({ status: "processing" });
    assert.equal(out.isTerminal, false);
    const shouldShow = out.isTerminal && !out.isError;
    assert.equal(shouldShow, false);
});

test("buildInvestigationOutcome maps complete_with_warnings to success variant", () => {
    const out = buildInvestigationOutcome({ status: "complete", hasWarnings: true });
    assert.equal(out.key, "COMPLETE_WITH_WARNINGS");
    assert.equal(out.variant, "warning");
    assert.equal(out.isTerminal, true);
    assert.equal(out.isError, false);
});

test("buildResultsSummary includes investigationId for export CTA navigation", () => {
    const data = {
        investigation: { id: "inv-1", status: "complete", progressivePhase: "completed" },
        synthesis: { summary: "Test summary", confidence: 0.8 },
        evidence: [],
        findings: [],
        decisions: [],
        assignments: [],
        timelineEvents: [],
        claims: [],
        tasks: []
    };
    const summary = buildResultsSummary(data);
    assert.equal(summary.investigationId, "inv-1");
});

test("buildResultsSummary returns outcome with terminal flag for complete investigation", () => {
    const data = {
        investigation: { id: "inv-1", status: "complete", progressivePhase: "completed" },
        synthesis: { summary: "Test", confidence: 0.7 },
        evidence: [],
        findings: [],
        decisions: [],
        assignments: [],
        timelineEvents: [],
        claims: [],
        tasks: []
    };
    const summary = buildResultsSummary(data);
    assert.equal(summary.outcome.isTerminal, true);
    assert.equal(summary.outcome.isError, false);
});
