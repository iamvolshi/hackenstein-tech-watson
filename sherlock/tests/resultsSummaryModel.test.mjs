import test from "node:test";
import assert from "node:assert/strict";
import {
    buildInvestigationOutcome,
    buildConfidenceSummary,
    buildKeyFindings,
    buildEvidenceSummary,
    buildUnresolvedItems,
    buildRecommendations,
    buildAgentContributions,
    buildRecentTimeline,
    buildResultsSummary
} from "../src/resultsSummaryModel.js";

/* ─── buildInvestigationOutcome ─── */

test("buildInvestigationOutcome maps complete status to success variant", () => {
    const out = buildInvestigationOutcome({ status: "complete" });
    assert.equal(out.key, "COMPLETE");
    assert.equal(out.variant, "verified");
    assert.equal(out.isTerminal, true);
});

test("buildInvestigationOutcome maps failed status to contradiction variant", () => {
    const out = buildInvestigationOutcome({ status: "failed" });
    assert.equal(out.key, "FAILED");
    assert.equal(out.variant, "contradiction");
    assert.equal(out.isError, true);
});

test("buildInvestigationOutcome maps missing status to NOT_STARTED", () => {
    const out = buildInvestigationOutcome(null);
    assert.equal(out.key, "NOT_STARTED");
    assert.equal(out.isTerminal, false);
});

test("buildInvestigationOutcome maps active status to investigating", () => {
    const out = buildInvestigationOutcome({ status: "active" });
    assert.equal(out.key, "INVESTIGATING");
    assert.equal(out.isTerminal, false);
});

test("buildInvestigationOutcome maps complete_with_warnings correctly", () => {
    const out = buildInvestigationOutcome({ status: "complete", hasWarnings: true });
    assert.equal(out.key, "COMPLETE_WITH_WARNINGS");
    assert.equal(out.variant, "warning");
});

/* ─── buildConfidenceSummary ─── */

test("buildConfidenceSummary returns unknown for null synthesis", () => {
    const s = buildConfidenceSummary(null);
    assert.equal(s.level, "unknown");
    assert.equal(s.label, "Not rated");
    assert.equal(s.value, null);
});

test("buildConfidenceSummary maps high confidence", () => {
    const s = buildConfidenceSummary({ confidence: 0.85 });
    assert.equal(s.level, "high");
    assert.equal(s.label, "High");
    assert.equal(s.value, 0.85);
});

test("buildConfidenceSummary maps moderate confidence", () => {
    const s = buildConfidenceSummary({ confidence: 0.5 });
    assert.equal(s.level, "moderate");
    assert.equal(s.label, "Moderate");
});

test("buildConfidenceSummary maps low confidence", () => {
    const s = buildConfidenceSummary({ confidence: 0.2 });
    assert.equal(s.level, "low");
    assert.equal(s.label, "Low");
});

test("buildConfidenceSummary clamps out-of-range confidence values", () => {
    const high = buildConfidenceSummary({ confidence: 1.5 });
    assert.equal(high.value, 1);
    assert.equal(high.level, "high");

    const low = buildConfidenceSummary({ confidence: -0.3 });
    assert.equal(low.value, 0);
    assert.equal(low.level, "low");
});

test("buildConfidenceSummary includes evidenceQuality when present", () => {
    const s = buildConfidenceSummary({ confidence: 0.7, evidenceQuality: "strong" });
    assert.equal(s.evidenceQuality, "Strong");
});

test("buildConfidenceSummary returns null evidenceQuality when absent", () => {
    const s = buildConfidenceSummary({ confidence: 0.7 });
    assert.equal(s.evidenceQuality, null);
});

/* ─── buildKeyFindings ─── */

test("buildKeyFindings returns empty array for null synthesis", () => {
    assert.deepEqual(buildKeyFindings(null), []);
});

test("buildKeyFindings returns empty array for synthesis with no findings", () => {
    assert.deepEqual(buildKeyFindings({}), []);
});

test("buildKeyFindings maps string findings to objects", () => {
    const findings = buildKeyFindings({ keyFindings: ["First finding", "Second finding"] });
    assert.equal(findings.length, 2);
    assert.equal(findings[0].statement, "First finding");
    assert.equal(findings[1].statement, "Second finding");
    assert.equal(findings[0].id, "finding-0");
    assert.equal(findings[1].id, "finding-1");
});

test("buildKeyFindings attaches structured finding metadata when available", () => {
    const synthesis = {
        keyFindings: ["F1"],
        structuredFindings: [{ id: "sf-1", confidence: 0.8, supportingEvidence: ["e1"], conflictingEvidence: [], sourceSpecialist: "smith" }]
    };
    const findings = buildKeyFindings(synthesis);
    assert.equal(findings[0].id, "sf-1");
    assert.equal(findings[0].confidence, 0.8);
    assert.equal(findings[0].evidenceCount, 1);
    assert.equal(findings[0].specialist, "smith");
});

/* ─── buildEvidenceSummary ─── */

test("buildEvidenceSummary returns zeros for empty data", () => {
    const s = buildEvidenceSummary({});
    assert.equal(s.totalEvidence, 0);
    assert.equal(s.findingsCount, 0);
    assert.equal(s.claimsTotal, 0);
});

test("buildEvidenceSummary counts evidence and findings", () => {
    const s = buildEvidenceSummary({ evidence: [1, 2, 3], findings: [1] });
    assert.equal(s.totalEvidence, 3);
    assert.equal(s.findingsCount, 1);
});

test("buildEvidenceSummary tallies claims by status", () => {
    const claims = [
        { status: "confirmed" },
        { status: "confirmed" },
        { status: "disputed" },
        { status: "unknown" }
    ];
    const s = buildEvidenceSummary({ claims });
    assert.equal(s.claimsTotal, 4);
    assert.equal(s.confirmed, 2);
    assert.equal(s.disputed, 1);
    assert.equal(s.unresolved, 1);
});

test("buildEvidenceSummary treats 'supported' claims as confirmed", () => {
    const s = buildEvidenceSummary({ claims: [{ status: "supported" }] });
    assert.equal(s.confirmed, 1);
});

test("buildEvidenceSummary treats 'contradicted' claims as disputed", () => {
    const s = buildEvidenceSummary({ claims: [{ status: "contradicted" }] });
    assert.equal(s.disputed, 1);
});

/* ─── buildUnresolvedItems ─── */

test("buildUnresolvedItems returns empty for no synthesis or data", () => {
    assert.deepEqual(buildUnresolvedItems(null, null), []);
});

test("buildUnresolvedItems includes contradictions as items", () => {
    const items = buildUnresolvedItems({ contradictions: ["C1", "C2"] }, {});
    assert.equal(items.length, 2);
    assert.equal(items[0].type, "contradiction");
    assert.equal(items[0].statement, "C1");
    assert.equal(items[1].statement, "C2");
});

test("buildUnresolvedItems includes structured contradictions not already in plain list", () => {
    const items = buildUnresolvedItems(
        { structuredContradictions: [{ statement: "SC1", status: "open" }] },
        {}
    );
    assert.equal(items.length, 1);
    assert.equal(items[0].statement, "SC1");
});

test("buildUnresolvedItems includes disputed claims", () => {
    const items = buildUnresolvedItems({}, { claims: [{ status: "disputed", statement: "D1" }] });
    assert.equal(items.length, 1);
    assert.equal(items[0].type, "disputed-claim");
    assert.equal(items[0].statement, "D1");
});

test("buildUnresolvedItems deduplicates structured contradictions that match plain contradictions", () => {
    const items = buildUnresolvedItems(
        { contradictions: ["C1"], structuredContradictions: [{ statement: "C1" }] },
        {}
    );
    assert.equal(items.length, 1);
});

/* ─── buildRecommendations ─── */

test("buildRecommendations returns empty for null synthesis", () => {
    assert.deepEqual(buildRecommendations(null), []);
});

test("buildRecommendations maps string recommendations", () => {
    const recs = buildRecommendations({ recommendations: ["Do X", "Do Y"] });
    assert.equal(recs.length, 2);
    assert.equal(recs[0].statement, "Do X");
    assert.equal(recs[0].id, "rec-0");
});

test("buildRecommendations maps object recommendations", () => {
    const recs = buildRecommendations({ recommendations: [{ statement: "Check A", basis: "evidence quality" }] });
    assert.equal(recs[0].statement, "Check A");
    assert.equal(recs[0].basis, "evidence quality");
});

/* ─── buildAgentContributions ─── */

test("buildAgentContributions returns empty for no data", () => {
    assert.deepEqual(buildAgentContributions({}), []);
});

test("buildAgentContributions aggregates decisions and findings by specialist", () => {
    const data = {
        decisions: [{ agent: "smith" }, { agent: "smith" }, { agent: "sherlock" }],
        findings: [{ agent: "sherlock" }, { agent: "sherlock" }, { agent: "sherlock" }],
        assignments: []
    };
    const agents = buildAgentContributions(data);
    assert.equal(agents.length, 2);
    assert.equal(agents[0].agentId, "sherlock");
    assert.equal(agents[0].decisions, 1);
    assert.equal(agents[0].findings, 3);
    assert.equal(agents[1].agentId, "smith");
    assert.equal(agents[1].decisions, 2);
    assert.equal(agents[1].findings, 0);
});

test("buildAgentContributions includes displayName from specialist identity", () => {
    const agents = buildAgentContributions({ decisions: [{ agent: "smith" }] });
    assert.equal(agents[0].displayName, "Lestrade");
    assert.equal(agents[0].roleTitle, "Evidence Integrity Specialist");
});

test("buildAgentContributions counts assignments", () => {
    const agents = buildAgentContributions({ assignments: [{ agent: "watson" }, { agent: "watson" }] });
    assert.equal(agents.length, 1);
    assert.equal(agents[0].assignments, 2);
});

test("buildAgentContributions normalizes legacy agent aliases", () => {
    const agents = buildAgentContributions({ decisions: [{ agent: "wiggins" }] });
    assert.equal(agents[0].agentId, "evidence_association_specialist");
    assert.equal(agents[0].displayName, "Wiggins");
});

/* ─── buildRecentTimeline ─── */

test("buildRecentTimeline returns empty for no data", () => {
    assert.deepEqual(buildRecentTimeline({}), []);
});

test("buildRecentTimeline includes completed tasks and findings", () => {
    const data = {
        tasks: [
            { id: "t1", title: "Task 1", status: "complete", completedAt: { toMillis: () => 100 } },
            { id: "t2", title: "Task 2", status: "in_progress", createdAt: { toMillis: () => 50 } }
        ],
        findings: [{ id: "f1", statement: "Finding 1", createdAt: { toMillis: () => 200 } }]
    };
    const timeline = buildRecentTimeline(data);
    assert.equal(timeline.length, 2);
    assert.equal(timeline[0].title, "Finding 1");
    assert.equal(timeline[0].type, "finding");
    assert.equal(timeline[1].title, "Task 1");
    assert.equal(timeline[1].type, "task");
});

test("buildRecentTimeline limits results to 10 items", () => {
    const tasks = Array.from({ length: 15 }, (_, i) => ({
        id: `t${i}`, title: `Task ${i}`, status: "complete", completedAt: { toMillis: () => i * 100 }
    }));
    const timeline = buildRecentTimeline({ tasks });
    assert.equal(timeline.length, 10);
});

test("buildRecentTimeline includes failed and escalated tasks", () => {
    const tasks = [
        { id: "t1", title: "F1", status: "failed", completedAt: { toMillis: () => 200 } },
        { id: "t2", title: "E1", status: "escalated", completedAt: { toMillis: () => 300 } },
        { id: "t3", title: "A1", status: "active" }
    ];
    const timeline = buildRecentTimeline({ tasks });
    assert.equal(timeline.length, 2);
    assert.equal(timeline[0].title, "E1");
    assert.equal(timeline[1].title, "F1");
});

/* ─── buildResultsSummary (integration) ─── */

test("buildResultsSummary composes all sections from complete data", () => {
    const data = {
        investigation: { id: "inv-1", status: "complete", title: "Test Investigation" },
        synthesis: {
            summary: "The evidence points to...",
            conclusion: "Concluded that...",
            confidence: 0.82,
            evidenceQuality: "strong",
            keyFindings: ["Finding A", "Finding B"],
            recommendations: ["Check C"],
            contradictions: ["D1"]
        },
        evidence: [{ id: "e1" }, { id: "e2" }],
        findings: [{ id: "f1" }],
        claims: [{ status: "confirmed" }, { status: "disputed", statement: "Claim D" }],
        decisions: [{ agent: "smith" }],
        tasks: []
    };
    const result = buildResultsSummary(data);
    assert.equal(result.investigationId, "inv-1");
    assert.equal(result.title, "Test Investigation");
    assert.equal(result.outcome.key, "COMPLETE");
    assert.equal(result.outcome.variant, "verified");
    assert.equal(result.confidence.level, "high");
    assert.equal(result.confidence.value, 0.82);
    assert.equal(result.keyFindings.length, 2);
    assert.equal(result.evidence.totalEvidence, 2);
    assert.equal(result.evidence.confirmed, 1);
    assert.equal(result.unresolved.length, 2);
    assert.equal(result.recommendations.length, 1);
    assert.equal(result.agents.length, 1);
    assert.equal(result.summary, "The evidence points to...");
    assert.equal(result.conclusion, "Concluded that...");
});

test("buildResultsSummary handles minimal data gracefully", () => {
    const result = buildResultsSummary({ investigation: { id: "inv-2" } });
    assert.equal(result.investigationId, "inv-2");
    assert.equal(result.outcome.key, "NOT_STARTED");
    assert.equal(result.confidence.level, "unknown");
    assert.equal(result.keyFindings.length, 0);
    assert.equal(result.evidence.totalEvidence, 0);
    assert.equal(result.unresolved.length, 0);
    assert.equal(result.recommendations.length, 0);
    assert.equal(result.agents.length, 0);
    assert.equal(result.summary, null);
    assert.equal(result.conclusion, null);
});

test("buildResultsSummary uses question as fallback title", () => {
    const result = buildResultsSummary({ investigation: { id: "inv-3", question: "What happened?" } });
    assert.equal(result.title, "What happened?");
});

test("buildResultsSummary handles missing investigation", () => {
    const result = buildResultsSummary({});
    assert.equal(result.investigationId, null);
    assert.equal(result.title, "");
});
