import test from "node:test";
import assert from "node:assert/strict";
import { serializeSherlockSummary } from "../src/summaryExport.js";

const STATS = {
    artifacts: 12,
    conversations: 3,
    messages: 40,
    sources: 1,
    timelineEvents: 25,
    recoveredFiles: 9,
    sourceName: "Team Alpha Export.json",
    caseName: "Team Alpha",
    dateRange: { start: new Date("2026-08-01T00:00:00Z"), end: new Date("2026-08-10T00:00:00Z") }
};

const DAY_SUMMARIES = [
    {
        tier: "day",
        summaryId: "day_2026-08-01",
        dateKey: "2026-08-01",
        evidenceCount: 4,
        narrative: "The team pivoted the architecture plan on day one.",
        wordFrequency: [{ term: "plan", count: 6 }, { term: "pivot", count: 4 }],
        sections: { dominantThemes: ["architecture"], whatHappened: ["Pivot decision"], decisionsMade: ["Chose modular build"], openQuestions: ["Who owns the API contract?"] },
        sourceIds: ["src-a"]
    }
];

const DEEP = {
    title: "Is the project on schedule?",
    outcome: { label: "Complete" },
    confidence: { label: "High", value: 0.82, description: "Supported by multiple independent evidence sources.", evidenceQuality: "Strong" },
    summary: "SHERLOCK reconstructed the project timeline.",
    conclusion: "The project is behind schedule.",
    keyFindings: [
        { statement: "The team pivoted to a modular build.", confidence: 0.82, evidenceCount: 3, conflictingCount: 1 },
        { statement: "Milestones slipped by two weeks.", confidence: null, evidenceCount: 0, conflictingCount: 0 }
    ],
    evidence: { totalEvidence: 12, findingsCount: 2, claimsTotal: 5, confirmed: 3, disputed: 1, unresolved: 1 },
    unresolved: [{ type: "contradiction", statement: "Schedule conflicts with staffing notes.", status: "unresolved" }],
    recommendations: [{ statement: "Reconcile the staffing timeline." }],
    agents: [{ displayName: "Sherlock", roleTitle: "Lead Analyst", decisions: 4, findings: 2, assignments: 0 }],
    timeline: [{ title: "Pivot decision recorded", status: "recorded" }]
};

test("serializes case header, lede, and deep findings", () => {
    const md = serializeSherlockSummary({ stats: STATS, summaries: DAY_SUMMARIES, deep: DEEP });
    assert.match(md, /^# SHERLOCK Summary/m);
    assert.match(md, /- Case: Team Alpha/);
    assert.match(md, /## SHERLOCK SUMMARY/);
    assert.match(md, /SHERLOCK indexed 12 artifacts/);
    assert.match(md, /## Investigation Outcome/);
    assert.match(md, /## Confidence/);
    assert.match(md, /High \(82%\)/);
    assert.match(md, /## Key Findings/);
    assert.match(md, /The team pivoted to a modular build\. \(82% \u00b7 3 sources \u00b7 1 conflict\)/);
    assert.match(md, /Milestones slipped by two weeks\./);
    assert.match(md, /## Unresolved Items/);
    assert.match(md, /Schedule conflicts with staffing notes\. \(unresolved\)/);
    assert.match(md, /## Recommended Next Actions/);
    assert.match(md, /Reconcile the staffing timeline\./);
    assert.match(md, /## Evidence Summary/);
    assert.match(md, /- Total Evidence: 12/);
});

test("serializes the initial breakdown sections", () => {
    const md = serializeSherlockSummary({ stats: STATS, summaries: DAY_SUMMARIES, deep: null });
    assert.match(md, /## SHERLOCK INITIAL BREAKDOWN/);
    assert.match(md, /## Chronological breakdown/);
    assert.match(md, /2026-08-01 \(4 records\): The team pivoted the architecture plan on day one\./);
    assert.match(md, /## Notable evidence-backed observations/);
    assert.match(md, /Chose modular build/);
    assert.match(md, /## Unanswered questions/);
    assert.match(md, /Who owns the API contract\?/);
    assert.match(md, /## Sources used/);
    assert.match(md, /- src-a/);
});

test("handles empty/absent data without payment or entitlement references", () => {
    const md = serializeSherlockSummary({ stats: null, summaries: [], deep: null });
    assert.match(md, /^# SHERLOCK Summary/m);
    assert.match(md, /- Case: Active case/);
    assert.match(md, /PENDING/);
    assert.match(md, /call WATSON/);
    for (const forbidden of ["$5", "Ticket", "entitlement", "purchase", "Buy 1 Ticket", "500 document"]) {
        assert.ok(!md.toLowerCase().includes(forbidden.toLowerCase()), `should not contain "${forbidden}"`);
    }
    assert.ok(!md.includes("undefined"), "markdown must not contain 'undefined'");
});