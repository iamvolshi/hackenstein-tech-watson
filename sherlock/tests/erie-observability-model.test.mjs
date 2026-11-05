import test from "node:test";
import assert from "node:assert/strict";
import {
    SOURCE_ERIE,
    SOURCE_AGENT,
    normalizeErieObservability,
    filterObservability,
    erieEmptyStateMessage
} from "../src/erieObservabilityModel.js";

test("empty state produces zero records, never fabricated cognition", () => {
    const records = normalizeErieObservability({});
    assert.deepEqual(records, []);
    assert.deepEqual(normalizeErieObservability({ commitments: [] }), []);
});

test("events normalize with canonical ids and evidence refs preserved", () => {
    const records = normalizeErieObservability({
        events: [{
            eventId: "ev-123",
            eventClass: "works_for",
            subject: { noun: "Alice" },
            values: [{ noun: "Acme", role: "object" }],
            evidenceRefs: [{ artifactId: "art-9" }, { artifactId: "art-10" }]
        }]
    });
    assert.equal(records.length, 1);
    const r = records[0];
    assert.equal(r.source, SOURCE_ERIE);
    assert.equal(r.type, "EVENT");
    assert.equal(r.id, "ev-123");
    assert.equal(r.canonicalRef, "ev-123");
    assert.match(r.label, /Alice/);
    assert.deepEqual(r.evidenceRefs, ["art-9", "art-10"]);
    assert.ok(!("timestamp" in r), "ERIE records must never carry timestamps");
});

test("known unknowns surface as UNRESOLVED UNKNOWN, never guessed", () => {
    const records = normalizeErieObservability({
        projections: [{
            projectionId: "p-1",
            subject: { noun: "Alice" },
            relation: "works_for",
            object: { state: "known_unknown" }
        }]
    });
    assert.equal(records.length, 1);
    assert.equal(records[0].type, "UNKNOWN");
    assert.equal(records[0].status, "UNRESOLVED");
    assert.match(records[0].label, /______/);
});

test("contradictions surface candidates without picking a winner", () => {
    const records = normalizeErieObservability({
        projections: [{
            projectionId: "p-2",
            subject: { noun: "Alice" },
            relation: "works_for",
            object: { state: "conflicted", candidates: [{ noun: "Acme" }, { noun: "Beta" }] }
        }]
    });
    assert.equal(records[0].type, "CONTRADICTION");
    assert.equal(records[0].status, "CONFLICTED");
    assert.match(records[0].detail, /Acme/);
    assert.match(records[0].detail, /Beta/);
});

test("supersession history surfaces as SUPERSESSION with prior values", () => {
    const records = normalizeErieObservability({
        projections: [{
            projectionId: "p-3",
            subject: { noun: "Alice" },
            relation: "works_for",
            object: { state: "established", noun: "Beta" },
            resolutionHistory: [
                { stage: "superseded", previousDisplay: "Acme" }
            ]
        }]
    });
    assert.equal(records[0].type, "SUPERSESSION");
    assert.match(records[0].detail, /Acme/);
});

test("established projections without history stay PROJECTION", () => {
    const records = normalizeErieObservability({
        projections: [{
            projectionId: "p-4",
            subject: { noun: "Alice" },
            relation: "works_for",
            object: { noun: "Acme" }
        }]
    });
    assert.equal(records[0].type, "PROJECTION");
});

test("causal dependencies surface as CAUSALITY, temporal as DEPENDENCY", () => {
    const records = normalizeErieObservability({
        dependencies: [
            { dependencyId: "d-1", sourceEventId: "ev-aaa111", targetEventId: "ev-bbb222", relation: "causes", causalBasis: { normalizedMarker: "because" } },
            { dependencyId: "d-2", sourceEventId: "ev-ccc333", targetEventId: "ev-ddd444", relation: "precedes", temporalBasis: { normalizedMarker: "after" } }
        ]
    });
    assert.equal(records[0].type, "CAUSALITY");
    assert.match(records[0].detail, /because/);
    assert.equal(records[1].type, "DEPENDENCY");
    assert.match(records[1].detail, /after/);
});

test("targets read satisfaction state, never recompute it", () => {
    const records = normalizeErieObservability({
        targets: [{ targetId: "t-1", target: "Launch the product", satisfactionState: "partial", criteriaCompleteness: "0/2" }]
    });
    assert.equal(records[0].type, "TARGET");
    assert.equal(records[0].status, "PARTIAL");
    assert.match(records[0].detail, /criteria completeness: 0\/2/);
});

test("criteria read state and evidence refs", () => {
    const records = normalizeErieObservability({
        criteria: [{
            criterionId: "c-1",
            criterion: "Customer exists",
            state: "satisfied",
            requirementStrength: "strong",
            criterionEvidenceRefs: [{ artifactId: "art-7" }]
        }]
    });
    assert.equal(records[0].type, "CRITERION");
    assert.equal(records[0].status, "SATISFIED");
    assert.deepEqual(records[0].evidenceRefs, ["art-7"]);
});

test("commitments carry evaluation reason; zero stays zero", () => {
    const records = normalizeErieObservability({
        commitments: [{
            commitmentId: "cm-1",
            actor: { noun: "Alice" },
            obligation: "send Bob the contract",
            recipient: { noun: "Bob" },
            deadlineRaw: "Friday",
            state: "unfulfilled",
            evaluationReason: "explicit non-fulfillment",
            commitmentEvidenceRefs: [{ artifactId: "art-3" }]
        }]
    });
    assert.equal(records.length, 1);
    assert.equal(records[0].type, "COMMITMENT");
    assert.equal(records[0].status, "UNFULFILLED");
    assert.match(records[0].label, /Alice/);
    assert.match(records[0].label, /by Friday/);
    assert.match(records[0].detail, /explicit non-fulfillment/);
    assert.deepEqual(records[0].evidenceRefs, ["art-3"]);
});

test("noun universe surfaces as summary state only, never noun docs", () => {
    const records = normalizeErieObservability({
        nounState: { discoveredNounCount: 402, materializedNounCount: 60 }
    });
    assert.equal(records.length, 1);
    assert.equal(records[0].type, "NOUN");
    assert.match(records[0].label, /402 discovered/);
    assert.match(records[0].detail, /60 materialized/);
    assert.equal(records[0].canonicalRef, null);
});

test("chronos temporal hierarchy surfaces as bounded state counts only", () => {
    const records = normalizeErieObservability({
        chronosState: { status: "complete", counts: { day: 12, week: 3, month: 2, year: 1 } }
    });
    assert.equal(records.length, 1);
    assert.equal(records[0].type, "CHRONOS");
    assert.match(records[0].label, /12 days \/ 3 weeks \/ 2 months \/ 1 years/);
    assert.equal(records[0].status, "COMPLETE");
    assert.equal(records[0].canonicalRef, null);
});

test("absent chronos state produces no record", () => {
    const records = normalizeErieObservability({});
    assert.equal(records.some((r) => r.type === "CHRONOS"), false);
});

test("deterministic stable ordering: type groups, then canonical id", () => {
    const records = normalizeErieObservability({
        events: [
            { eventId: "ev-b", eventClass: "works_for", subject: { noun: "Zed" } },
            { eventId: "ev-a", eventClass: "hired_by", subject: { noun: "Ann" } }
        ],
        targets: [{ targetId: "t-1", target: "Launch", satisfactionState: "unknown" }]
    });
    assert.deepEqual(records.map((r) => r.type), ["EVENT", "EVENT", "TARGET"]);
    assert.deepEqual(records.map((r) => r.id), ["ev-a", "ev-b", "t-1"]);
});

test("filterObservability is pure and never mutates input", () => {
    const records = normalizeErieObservability({
        events: [{ eventId: "ev-a", eventClass: "works_for", subject: { noun: "Ann" } }]
    });
    const snapshot = JSON.stringify(records);
    const agentOnly = filterObservability(records, SOURCE_AGENT);
    assert.deepEqual(agentOnly, []);
    const erieOnly = filterObservability(records, SOURCE_ERIE);
    assert.equal(erieOnly.length, 1);
    const all = filterObservability(records, "ALL");
    assert.equal(all.length, 1);
    assert.notEqual(all, records, "ALL must return a copy, not the input array");
    assert.equal(JSON.stringify(records), snapshot, "input must be untouched");
});

test("records carry no timestamps: no fabricated chronology", () => {
    const records = normalizeErieObservability({
        events: [{ eventId: "ev-a", eventClass: "works_for", subject: { noun: "Ann" } }],
        commitments: [{ commitmentId: "cm-1", actor: { noun: "Alice" }, obligation: "x" }],
        targets: [{ targetId: "t-1", target: "y", satisfactionState: "unknown" }]
    });
    for (const r of records) {
        assert.ok(!("timestamp" in r));
        assert.ok(!("createdAt" in r));
        assert.ok(!("occurredAt" in r));
    }
});

test("erieEmptyStateMessage distinguishes loading, successful zero, and failure", () => {
    assert.equal(erieEmptyStateMessage({}), "Reading ERIE cognition…");
    assert.equal(erieEmptyStateMessage({ erieLoaded: false, erieFailed: false }), "Reading ERIE cognition…");
    assert.equal(erieEmptyStateMessage({ erieLoaded: true }), "No ERIE cognition has been observed for this case yet.");
    // A failed read must NEVER be presented as an honest zero.
    assert.equal(erieEmptyStateMessage({ erieFailed: true }), "ERIE state could not be loaded.");
    assert.equal(erieEmptyStateMessage({ erieLoaded: true, erieFailed: true }), "ERIE state could not be loaded.");
});
