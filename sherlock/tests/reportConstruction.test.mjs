import test from "node:test";
import assert from "node:assert/strict";
import { 
    REPORT_SECTIONS, 
    DECISION_STATES, 
    evaluateReportSections,
    buildReportSections,
    getConstructionProgress 
} from "../src/reportConstructionModel.js";
import { specialistIdentity, normalizeSpecialistId } from "../src/specialistIdentity.js";

/* ─── Test data helpers ─── */

function createMockSynthesis(overrides = {}) {
    return {
        summary: "This investigation found significant evidence of coordinated activity across multiple participants. The recovered artifacts establish a clear pattern of communication and collaboration that spans the full investigation period.",
        conclusion: "Based on the evidence, we conclude that...",
        confidence: "HIGH",
        evidenceQuality: "Strong",
        keyFindings: ["Finding 1", "Finding 2", "Finding 3"],
        structuredFindings: [
            { id: "f1", statement: "Finding 1", confidence: 0.9, supportingEvidence: ["e1", "e2"], sourceSpecialist: "watson" },
            { id: "f2", statement: "Finding 2", confidence: 0.7, supportingEvidence: ["e3"], sourceSpecialist: "watson" }
        ],
        contradictions: ["Contradiction 1"],
        structuredContradictions: [
            { id: "c1", statement: "Contradiction 1", status: "unresolved", confidence: 0.8 }
        ],
        recommendations: [
            { statement: "Recommendation 1", basis: "Finding 1" },
            { statement: "Recommendation 2", basis: "Finding 2" }
        ],
        ...overrides
    };
}

function createMockData(overrides = {}) {
    return {
        evidence: [
            { id: "e1", type: "document", sourceId: "src1" },
            { id: "e2", type: "email", sourceId: "src1" },
            { id: "e3", type: "chat", sourceId: "src2" },
            { id: "e4", type: "document", sourceId: "src3" }
        ],
        findings: [
            { id: "f1", entities: ["entity1", "entity2"], participants: ["p1"] },
            { id: "f2", entities: ["entity3"], participants: ["p2", "p3"] },
            { id: "f3", entities: ["entity4", "entity5"], participants: ["p1"] }
        ],
        claims: [
            { id: "cl1", entities: ["entity1"], status: "confirmed" },
            { id: "cl2", entities: ["entity2"], status: "disputed" }
        ],
        tasks: [
            { id: "t1", completedAt: new Date("2024-01-01"), status: "complete" },
            { id: "t2", completedAt: new Date("2024-06-15"), status: "complete" }
        ],
        ...overrides
    };
}

/* ─── REPORT_SECTIONS registry ─── */

test("REPORT_SECTIONS defines 9 sections with required fields", () => {
    assert.equal(REPORT_SECTIONS.length, 9);
    
    for (const section of REPORT_SECTIONS) {
        assert.ok(section.id, "section must have id");
        assert.ok(section.title, "section must have title");
        assert.ok(section.icon, "section must have icon");
        assert.ok(section.responsibleAgent, "section must have responsibleAgent");
        assert.ok(section.description, "section must have description");
        assert.ok(section.evaluationCriteria, "section must have evaluationCriteria");
        assert.ok(typeof section.visualization === "boolean", "section must have visualization boolean");
        assert.ok(typeof section.weight === "number", "section must have numeric weight");
    }
});

test("REPORT_SECTIONS includes all required section IDs", () => {
    const ids = REPORT_SECTIONS.map(s => s.id);
    assert.ok(ids.includes("summary"));
    assert.ok(ids.includes("findings"));
    assert.ok(ids.includes("relationships"));
    assert.ok(ids.includes("timeline"));
    assert.ok(ids.includes("evidenceDistribution"));
    assert.ok(ids.includes("contradictions"));
    assert.ok(ids.includes("recommendations"));
    assert.ok(ids.includes("confidence"));
    assert.ok(ids.includes("conclusion"));
});

/* ─── DECISION_STATES ─── */

test("DECISION_STATES defines all required states", () => {
    const expectedStates = ["PENDING", "EVALUATING", "DECIDED_INCLUDE", "DECIDED_EXCLUDE", "GENERATING", "COMPLETE"];
    for (const stateKey of expectedStates) {
        assert.ok(DECISION_STATES[stateKey], `Missing state: ${stateKey}`);
        assert.ok(DECISION_STATES[stateKey].label, `State ${stateKey} missing label`);
        assert.ok(DECISION_STATES[stateKey].icon, `State ${stateKey} missing icon`);
    }
});

/* ─── specialistIdentity mapping ─── */

test("normalizeSpecialistId maps legacy aliases to evidence_association_specialist", () => {
    assert.equal(normalizeSpecialistId("wiggins"), "evidence_association_specialist");
    assert.equal(normalizeSpecialistId("47"), "evidence_association_specialist");
    assert.equal(normalizeSpecialistId("agent47"), "evidence_association_specialist");
    assert.equal(normalizeSpecialistId("WIGGINS"), "evidence_association_specialist");
});

test("specialistIdentity returns correct identity for each agent", () => {
    const identities = [
        { id: "smith", displayName: "Lestrade", role: "Evidence Integrity Specialist" },
        { id: "evidence_association_specialist", displayName: "Wiggins", role: "Evidence Association Specialist" },
        { id: "watson", displayName: "Mycroft", role: "Investigation Coordinator" },
        { id: "theco", displayName: "Mycroft", role: "Investigation Coordinator" },
        { id: "reasoning_specialist", displayName: "Moriarty & Adler", role: "Reasoning & Challenge Engine" },
        { id: "timeline_specialist", displayName: "Chronos Specialist", role: "Chronological Sequence Analyst" },
        { id: "claim_specialist", displayName: "Knowledge Specialist", role: "Claim & Knowledge Synthesizer" },
        { id: "sherlock", displayName: "SHERLOCK", role: "Investigative Conclusion" }
    ];
    
    for (const { id, displayName, role } of identities) {
        const identity = specialistIdentity(id);
        assert.equal(identity.displayName, displayName, `${id} displayName mismatch`);
        assert.equal(identity.roleTitle, role, `${id} roleTitle mismatch`);
        assert.ok(identity.color, `${id} missing color`);
        assert.ok(identity.icon, `${id} missing icon`);
    }
});

/* ─── evaluateReportSections ─── */

test("evaluateReportSections returns decisions for all 9 sections", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    
    assert.equal(decisions.length, 9);
    for (const d of decisions) {
        assert.ok(d.sectionId, "decision missing sectionId");
        assert.ok(d.agentId, "decision missing agentId");
        assert.ok(d.agentName, "decision missing agentName");
        assert.ok(d.agentRole, "decision missing agentRole");
        assert.ok(d.state, "decision missing state");
        assert.ok(d.reason, "decision missing reason");
        assert.ok(d.confidence, "decision missing confidence");
    }
});

test("Lestrade includes evidenceDistribution when evidence diversity is high", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({ 
        evidence: [
            { type: "document", sourceId: "src1" },
            { type: "email", sourceId: "src1" },
            { type: "chat", sourceId: "src2" },
            { type: "spreadsheet", sourceId: "src3" }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const dist = decisions.find(d => d.sectionId === "evidenceDistribution");
    
    assert.equal(dist.state.key, "DECIDED_INCLUDE");
    assert.ok(dist.evidenceCount >= 4);
    assert.ok(dist.reason.includes("Evidence spans"));
});

test("Lestrade excludes evidenceDistribution when evidence diversity is low", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({ 
        evidence: [
            { type: "document", sourceId: "src1" },
            { type: "document", sourceId: "src1" }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const dist = decisions.find(d => d.sectionId === "evidenceDistribution");
    
    assert.equal(dist.state.key, "DECIDED_EXCLUDE");
    assert.ok(dist.reason.includes("lacks diversity"));
});

test("Wiggins includes relationships when entity complexity is high", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        findings: [
            { entities: ["e1", "e2", "e3", "e4", "e5"], participants: ["p1", "p2"] },
            { entities: ["e6", "e7"], participants: ["p3"] }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const rel = decisions.find(d => d.sectionId === "relationships");
    
    assert.equal(rel.state.key, "DECIDED_INCLUDE");
    assert.ok(rel.entityCount >= 5);
    assert.ok(rel.reason.includes("linked entities"));
});

test("Wiggins excludes relationships when entity complexity is low", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        findings: [{ entities: ["e1"], participants: ["p1"] }],
        claims: []
    });
    const decisions = evaluateReportSections(synthesis, data);
    const rel = decisions.find(d => d.sectionId === "relationships");
    
    assert.equal(rel.state.key, "DECIDED_EXCLUDE");
    assert.ok(rel.reason.includes("Insufficient entity complexity"));
});

test("Wiggins includes timeline when events span sufficient time", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        tasks: [
            { completedAt: new Date("2024-01-01") },
            { completedAt: new Date("2024-06-15") },
            { completedAt: new Date("2024-12-20") },
            { completedAt: new Date("2025-01-01") },
            { completedAt: new Date("2025-06-01") }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const tl = decisions.find(d => d.sectionId === "timeline");
    
    assert.equal(tl.state.key, "DECIDED_INCLUDE");
    assert.ok(tl.timeSpan > 86400000); // > 1 day
    assert.ok(tl.reason.includes("span"));
});

test("Mycroft includes summary when synthesis has substantive content", () => {
    const synthesis = createMockSynthesis({ summary: "A".repeat(200) });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const summary = decisions.find(d => d.sectionId === "summary");
    
    assert.equal(summary.state.key, "DECIDED_INCLUDE");
});

test("Mycroft excludes summary when synthesis is thin", () => {
    const synthesis = createMockSynthesis({ summary: "Brief", keyFindings: [] });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const summary = decisions.find(d => d.sectionId === "summary");
    
    assert.equal(summary.state.key, "DECIDED_EXCLUDE");
});

test("Reasoning specialist includes contradictions when present", () => {
    const synthesis = createMockSynthesis({ 
        contradictions: ["C1"], 
        structuredContradictions: [{ status: "unresolved" }] 
    });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const contra = decisions.find(d => d.sectionId === "contradictions");
    
    assert.equal(contra.state.key, "DECIDED_INCLUDE");
    assert.equal(contra.evidenceCount, 2); // 1 simple + 1 structured
    assert.equal(contra.metadata.unresolved, 1);
    assert.equal(contra.metadata.count, 2);
});

test("Reasoning specialist excludes contradictions when none exist", () => {
    const synthesis = createMockSynthesis({ contradictions: [], structuredContradictions: [] });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const contra = decisions.find(d => d.sectionId === "contradictions");
    
    assert.equal(contra.state.key, "DECIDED_EXCLUDE");
    assert.ok(contra.reason.includes("No contradictions detected"));
});

test("Sherlock includes confidence when available", () => {
    const synthesis = createMockSynthesis({ confidence: "HIGH", evidenceQuality: "Strong" });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const conf = decisions.find(d => d.sectionId === "confidence");
    
    assert.equal(conf.state.key, "DECIDED_INCLUDE");
});

test("Sherlock includes conclusion when substantive and traceable", () => {
    const synthesis = createMockSynthesis({ conclusion: "B".repeat(100) });
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const conc = decisions.find(d => d.sectionId === "conclusion");
    
    assert.equal(conc.state.key, "DECIDED_INCLUDE");
});

/* ─── buildReportSections ─── */

test("buildReportSections creates content only for included sections", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const sections = buildReportSections(synthesis, data, decisions, null);
    
    // Only included sections should have content
    for (const section of sections) {
        const decision = decisions.find(d => d.sectionId === section.id);
        assert.equal(decision.state.key, "DECIDED_INCLUDE", 
            `Section ${section.id} built but decision was ${decision.state.key}`);
        assert.ok(section.content, `Section ${section.id} missing content`);
        assert.ok(section.decision, `Section ${section.id} missing decision`);
        assert.ok(section.provenance, `Section ${section.id} missing provenance`);
    }
});

test("buildReportSections assigns correct content types", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData();
    const decisions = evaluateReportSections(synthesis, data);
    const sections = buildReportSections(synthesis, data, decisions, null);
    
    const summary = sections.find(s => s.id === "summary");
    assert.equal(summary.content.type, "narrative");
    
    const findings = sections.find(s => s.id === "findings");
    assert.equal(findings.content.type, "findings");
    assert.ok(Array.isArray(findings.content.items));
    
    const relationships = sections.find(s => s.id === "relationships");
    if (relationships) {
        assert.equal(relationships.content.type, "visualization");
        assert.equal(relationships.content.visualizationType, "relationshipGraph");
    }
});

/* ─── getConstructionProgress ─── */

test("getConstructionProgress calculates correct metrics", () => {
    const decisions = [
        { state: { key: "DECIDED_INCLUDE" } },
        { state: { key: "DECIDED_INCLUDE" } },
        { state: { key: "DECIDED_EXCLUDE" } },
        { state: { key: "PENDING" } }
    ];
    
    const progress = getConstructionProgress(decisions);
    assert.equal(progress.total, 4);
    assert.equal(progress.evaluated, 3); // INCLUDE + INCLUDE + EXCLUDE
    assert.equal(progress.included, 2);
    assert.equal(progress.excluded, 1);
    assert.equal(progress.percentEvaluated, 75);
    assert.equal(progress.isComplete, false);
});

test("getConstructionProgress reports complete when all decided", () => {
    const decisions = [
        { state: { key: "DECIDED_INCLUDE" } },
        { state: { key: "DECIDED_EXCLUDE" } },
        { state: { key: "DECIDED_INCLUDE" } }
    ];
    
    const progress = getConstructionProgress(decisions);
    assert.equal(progress.isComplete, true);
    assert.equal(progress.percentEvaluated, 100);
});

/* ─── Visualization decisions ─── */

test("Wiggins includes visualization for timeline when time span sufficient", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        tasks: [
            { completedAt: new Date("2024-01-01") },
            { completedAt: new Date("2024-12-31") }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const tl = decisions.find(d => d.sectionId === "timeline");
    
    assert.ok(tl.visualization === "timelineGraph");
    assert.ok(tl.visualizationReason);
});

test("Wiggins includes visualization for relationships when complex", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        findings: [{ entities: ["e1","e2","e3","e4","e5"], participants: ["p1"] }]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const rel = decisions.find(d => d.sectionId === "relationships");
    
    assert.ok(rel.visualization === "relationshipGraph");
    assert.ok(rel.visualizationReason);
});

test("Lestrade includes visualization for evidence distribution when diverse", () => {
    const synthesis = createMockSynthesis();
    const data = createMockData({
        evidence: [
            { type: "document", sourceId: "src1" },
            { type: "email", sourceId: "src1" },
            { type: "chat", sourceId: "src2" }
        ]
    });
    const decisions = evaluateReportSections(synthesis, data);
    const dist = decisions.find(d => d.sectionId === "evidenceDistribution");
    
    assert.ok(dist.visualization === "evidenceDistributionChart");
    assert.ok(dist.visualizationReason);
});