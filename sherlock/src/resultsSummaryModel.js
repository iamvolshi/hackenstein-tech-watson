import { getCaseStatusPresentation } from "./workspacePresentationModel.js";
import { specialistIdentity, normalizeSpecialistId } from "./specialistIdentity.js";

function list(value) {
    return Array.isArray(value) ? value : [];
}

function clampConfidence(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return null;
    return Math.max(0, Math.min(1, n));
}

function confidenceLevel(value) {
    const n = clampConfidence(value);
    if (n === null) return "unknown";
    if (n >= 0.75) return "high";
    if (n >= 0.45) return "moderate";
    return "low";
}

function confidenceLabel(value) {
    const level = confidenceLevel(value);
    if (level === "unknown") return "Not rated";
    return level.charAt(0).toUpperCase() + level.slice(1);
}

function confidenceDescription(value, evidenceQuality) {
    const level = confidenceLevel(value);
    if (level === "unknown") return "Confidence data is not yet available.";
    if (level === "high") return "Supported by multiple independent evidence sources.";
    if (level === "moderate") return "Some claims may require additional verification.";
    return "Significant gaps remain in the evidence base.";
}

function evidenceQualityLabel(quality) {
    if (!quality) return null;
    const q = String(quality).toLowerCase();
    if (q === "strong" || q === "high") return "Strong";
    if (q === "moderate" || q === "medium") return "Moderate";
    if (q === "weak" || q === "low") return "Weak";
    return quality;
}

export function buildInvestigationOutcome(investigation) {
    const pres = getCaseStatusPresentation(investigation);
    return {
        key: pres.key,
        label: pres.label,
        variant: pres.variant,
        icon: pres.icon,
        isTerminal: pres.isTerminal,
        isError: pres.isError,
    };
}

export function buildConfidenceSummary(synthesis) {
    if (!synthesis) return { level: "unknown", label: "Not rated", value: null, description: "No synthesis available.", evidenceQuality: null };
    const raw = synthesis.confidence;
    const value = clampConfidence(raw);
    const level = confidenceLevel(raw);
    const description = confidenceDescription(raw, synthesis.evidenceQuality);
    const eqLabel = evidenceQualityLabel(synthesis.evidenceQuality);
    return {
        level,
        label: confidenceLabel(raw),
        value,
        description,
        evidenceQuality: eqLabel,
        rawConfidence: raw,
    };
}

export function buildKeyFindings(synthesis) {
    const findings = list(synthesis?.keyFindings);
    const structured = list(synthesis?.structuredFindings);
    return findings.map((text, index) => {
        const s = structured[index] || null;
        return {
            id: s?.id || `finding-${index}`,
            statement: typeof text === "string" ? text : String(text),
            confidence: s?.confidence != null ? clampConfidence(s.confidence) : null,
            evidenceCount: list(s?.supportingEvidence).length,
            conflictingCount: list(s?.conflictingEvidence).length,
            specialist: s?.sourceSpecialist || null,
            unresolved: list(s?.unresolvedQuestions),
        };
    });
}

export function buildEvidenceSummary(data) {
    const evidence = list(data?.evidence);
    const findings = list(data?.findings);
    const claims = list(data?.claims);
    const total = evidence.length;
    const findingsCount = findings.length;
    const claimsTotal = claims.length;
    const claimsByStatus = {};
    for (const claim of claims) {
        const s = (claim.status || "unknown").toLowerCase();
        claimsByStatus[s] = (claimsByStatus[s] || 0) + 1;
    }
    return {
        totalEvidence: total,
        findingsCount,
        claimsTotal,
        claimsByStatus,
        confirmed: (claimsByStatus.confirmed || 0) + (claimsByStatus.supported || 0),
        disputed: (claimsByStatus.disputed || 0) + (claimsByStatus.contradicted || 0),
        unresolved: claimsByStatus.unknown || 0,
    };
}

export function buildUnresolvedItems(synthesis, data) {
    const items = [];
    const contradictions = list(synthesis?.contradictions);
    for (const c of contradictions) {
        items.push({
            type: "contradiction",
            statement: typeof c === "string" ? c : c?.statement || String(c),
            status: c?.status || "unresolved",
        });
    }
    const structuredContradictions = list(synthesis?.structuredContradictions);
    for (const sc of structuredContradictions) {
        const alreadyIncluded = items.some((i) => i.statement === sc?.statement);
        if (!alreadyIncluded) {
            items.push({
                type: "contradiction",
                statement: sc?.statement || "",
                status: sc?.status || "unresolved",
            });
        }
    }
    const claims = list(data?.claims);
    const disputed = claims.filter((c) => ["disputed", "contradicted"].includes((c.status || "").toLowerCase()));
    for (const d of disputed) {
        const alreadyIncluded = items.some((i) => i.statement === (d.statement || d.claim || ""));
        if (!alreadyIncluded) {
            items.push({
                type: "disputed-claim",
                statement: d.statement || d.claim || "",
                status: d.status,
            });
        }
    }
    return items;
}

export function buildRecommendations(synthesis) {
    return list(synthesis?.recommendations).map((r, index) => ({
        id: `rec-${index}`,
        statement: typeof r === "string" ? r : r?.statement || String(r),
        basis: r?.basis || null,
    }));
}

export function buildAgentContributions(data) {
    const decisions = list(data?.decisions);
    const findings = list(data?.findings);
    const assignments = list(data?.assignments);

    const agentStats = {};
    for (const d of decisions) {
        const agent = normalizeSpecialistId(d.agent || d.specialist || "");
        if (!agent) continue;
        if (!agentStats[agent]) agentStats[agent] = { agent, decisions: 0, findings: 0, assignments: 0 };
        agentStats[agent].decisions++;
    }
    for (const f of findings) {
        const agent = normalizeSpecialistId(f.agent || f.specialist || "");
        if (!agent) continue;
        if (!agentStats[agent]) agentStats[agent] = { agent, decisions: 0, findings: 0, assignments: 0 };
        agentStats[agent].findings++;
    }
    for (const a of assignments) {
        const agent = normalizeSpecialistId(a.agent || a.specialist || "");
        if (!agent) continue;
        if (!agentStats[agent]) agentStats[agent] = { agent, decisions: 0, findings: 0, assignments: 0 };
        agentStats[agent].assignments++;
    }

    const KNOWN_AGENTS = ["smith", "evidence_association_specialist", "watson", "sherlock"];
    for (const agentId of KNOWN_AGENTS) {
        if (!agentStats[agentId]) {
            agentStats[agentId] = { agent: agentId, decisions: 0, findings: 0, assignments: 0 };
        }
    }

    return Object.values(agentStats)
        .filter((s) => s.decisions > 0 || s.findings > 0 || s.assignments > 0)
        .map((s) => {
            const identity = specialistIdentity(s.agent);
            return {
                agentId: s.agent,
                displayName: identity?.displayName || s.agent,
                roleTitle: identity?.roleTitle || "",
                color: identity?.color || "#888",
                icon: identity?.icon || "fa-solid fa-user",
                decisions: s.decisions,
                findings: s.findings,
                assignments: s.assignments,
            };
        })
        .sort((a, b) => (b.decisions + b.findings) - (a.decisions + a.findings));
}

export function buildRecentTimeline(data) {
    const tasks = list(data?.tasks);
    const findings = list(data?.findings);
    const evidence = list(data?.evidence);

    const milestones = [];
    for (const t of tasks) {
        if (["complete", "completed", "failed", "escalated"].includes((t.status || "").toLowerCase())) {
            milestones.push({
                id: t.id,
                title: t.title || t.description || "Task",
                status: t.status,
                timestamp: t.completedAt || t.updatedAt || t.createdAt,
                type: "task",
            });
        }
    }
    for (const f of findings) {
        milestones.push({
            id: f.id,
            title: f.statement || f.title || "Finding",
            status: "recorded",
            timestamp: f.createdAt,
            type: "finding",
        });
    }
    return milestones
        .sort((a, b) => {
            const ta = a.timestamp?.toMillis?.() || 0;
            const tb = b.timestamp?.toMillis?.() || 0;
            return tb - ta;
        })
        .slice(0, 10);
}

export function buildResultsSummary(data) {
    const investigation = data?.investigation || {};
    const synthesis = data?.synthesis || null;

    return {
        outcome: buildInvestigationOutcome(investigation),
        confidence: buildConfidenceSummary(synthesis),
        keyFindings: buildKeyFindings(synthesis),
        evidence: buildEvidenceSummary(data),
        unresolved: buildUnresolvedItems(synthesis, data),
        recommendations: buildRecommendations(synthesis),
        agents: buildAgentContributions(data),
        timeline: buildRecentTimeline(data),
        summary: synthesis?.summary || null,
        conclusion: synthesis?.conclusion || null,
        investigationId: investigation.id || null,
        title: investigation.title || investigation.question || "",
    };
}
