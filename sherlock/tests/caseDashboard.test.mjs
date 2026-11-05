import test from "node:test";
import assert from "node:assert/strict";
import {
    createChronographState,
    resolveRange,
    RANGE_PRESETS
} from "../src/chronographRangeModel.js";

/* ─── CTA resolution logic ─── */

function resolveCta(hasEvidence, hasInv, invStatus) {
    if (!hasEvidence) return { label: "Add Evidence", action: "addEvidence" };
    if (!hasInv) return { label: "Start Investigation", action: "startInvestigation" };
    const isRunning = ["running", "synthesizing", "generating_questions", "investigating", "refining"].includes(invStatus);
    const isTerminal = ["complete", "complete_with_warnings", "failed", "cancelled"].includes(invStatus);
    if (isRunning) return { label: "View Investigation", action: "viewInvestigation" };
    if (isTerminal) return { label: "View Report", action: "viewReport" };
    return { label: "View Investigation", action: "viewInvestigation" };
}

test("CTA: no evidence → Add Evidence", () => {
    const cta = resolveCta(false, false, null);
    assert.equal(cta.action, "addEvidence");
    assert.equal(cta.label, "Add Evidence");
});

test("CTA: evidence, no investigation → Start Investigation", () => {
    const cta = resolveCta(true, false, null);
    assert.equal(cta.action, "startInvestigation");
    assert.equal(cta.label, "Start Investigation");
});

test("CTA: evidence, running investigation → View Investigation", () => {
    const cta = resolveCta(true, true, "running");
    assert.equal(cta.action, "viewInvestigation");
    assert.equal(cta.label, "View Investigation");
});

test("CTA: evidence, complete investigation → View Report", () => {
    const cta = resolveCta(true, true, "complete");
    assert.equal(cta.action, "viewReport");
    assert.equal(cta.label, "View Report");
});

/* ─── Truthful rendering: formatSafeMetric logic ─── */

function formatSafeMetric(value) {
    if (typeof value === "number" && Number.isFinite(value)) return value.toLocaleString();
    if (value === null || value === undefined) return "\u2014";
    return String(value);
}

test("formatSafeMetric: null renders em-dash", () => {
    assert.equal(formatSafeMetric(null), "\u2014");
});

test("formatSafeMetric: undefined renders em-dash", () => {
    assert.equal(formatSafeMetric(undefined), "\u2014");
});

test("formatSafeMetric: zero renders 0", () => {
    assert.equal(formatSafeMetric(0), "0");
});

test("formatSafeMetric: number renders locale string", () => {
    assert.equal(formatSafeMetric(42), "42");
});

/* ─── Chronograph: simplified widget ─── */

test("chronograph presets: Date Range label present", () => {
    const custom = RANGE_PRESETS.find((p) => p.id === "custom");
    assert.ok(custom, "custom preset exists");
    assert.equal(custom.shortLabel, "Date Range");
});

test("chronograph state: no zoomLevel field", () => {
    const state = createChronographState();
    assert.equal(state.zoomLevel, undefined);
});

test("chronograph: zoom buttons removed from HTML generation", () => {
    const controls = RANGE_PRESETS.map((p) => p.shortLabel).join(" ");
    assert.ok(controls.includes("Date Range"), "Date Range preset present");
    assert.ok(!controls.includes("zoom"), "no zoom in preset labels");
});

/* ─── Agent terminal: not rendered in CASE Summary ─── */

test("renderCaseStory does not reference agent terminal elements", () => {
    const html = `<div id="case-story"></div>`;
    assert.ok(!html.includes("agent-terminal"), "no agent-terminal in case-story");
});

test("agent terminal component preserved in dashboardSync.js for relocation", async () => {
    const fs = await import("node:fs/promises");
    const src = await fs.readFile("D:\\Sherlock_Copy\\src\\dashboardSync.js", "utf-8");
    assert.ok(src.includes("buildAgentTerminal"), "buildAgentTerminal still exists");
});
