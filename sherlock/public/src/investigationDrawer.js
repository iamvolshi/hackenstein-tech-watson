import { collection, doc, limit, onSnapshot, orderBy, query } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";
import { db } from "./firebaseClient.js";
import { escapeHtml } from "./dashboard/shared.js";
import { boundedFindings, findingEvidenceIds, readableConfidence } from "./investigationModel.js";
import { normalizeSpecialistId, specialistIdentity } from "./specialistIdentity.js";
import { normalizeFinding, normalizeContradiction, normalizeRecommendation, normalizeConclusion, buildEvidenceCounts, isStructuredSynthesis, shouldShowEvidenceActions, getContradictionSummary, isLegacyItem, deduplicateIds, synthesizeProvenance } from "./provenanceModel.js";
import { createTraceCache, buildConclusionTrace, buildFindingTrace, buildContradictionTrace, buildRecommendationTrace } from "./reasoningTraceModel.js";

const TERMINAL = new Set(["complete", "complete_with_warnings", "failed", "cancelled"]);
const STATUS_LABELS = {
    ready_for_review: "Needs review",
    approved: "Approved",
    queued: "Queued",
    active: "Running",
    processing: "Running",
    complete: "Complete",
    complete_with_warnings: "Complete with warnings",
    failed: "Failed",
    cancelled: "Cancelled"
};
const PROGRESSIVE_PHASE_LABELS = {
    queued: "Queued",
    running: "Investigating",
    synthesizing: "Synthesizing",
    generating_questions: "Generating follow-up questions",
    investigating: "Deepening",
    refining: "Refining",
    completed: "Completed"
};

function sectionHeader(label) {
    return `<h3>${escapeHtml(label)}</h3>`;
}

function storageKey(uid, projectId) {
    return `sherlock-investigation:${uid || "none"}:${projectId || "none"}`;
}

function list(value) {
    return Array.isArray(value) ? value : [];
}

function readableEvidenceQuality(quality, fallback = "") {
    if (typeof fallback === "string" && fallback.trim()) return fallback.trim();
    if (typeof quality === "string" && quality.trim()) return quality.trim();
    if (!quality || typeof quality !== "object") return "Not rated";

    const direct = quality.label || quality.rating || quality.summary || quality.level || quality.tier;
    if (typeof direct === "string" && direct.trim()) return direct.trim();

    const average = Number(quality.average);
    if (Number.isFinite(average)) {
        if (average >= 0.75) return "Strong";
        if (average >= 0.5) return "Moderate";
        if (average > 0) return "Limited";
        return "Not rated";
    }

    return "Not rated";
}

export function mountInvestigationDrawer({ chatPanel, user, projectId, caseId, onOpenEvidence, onInvestigationChange }) {
    const shell = document.createElement("div");
    shell.className = "investigation-workspace-shell";
    chatPanel.parentNode.insertBefore(shell, chatPanel);
    shell.appendChild(chatPanel);
    const drawer = document.createElement("aside");
    drawer.className = "investigation-drawer is-closed";
    drawer.setAttribute("aria-label", "Investigation Plan");
    drawer.setAttribute("aria-hidden", "true");
    drawer.innerHTML = `
      <button class="investigation-drawer-tab" type="button" aria-expanded="false">
        <i class="fa-solid fa-chevron-left"></i><b>Draft</b>
      </button>
      <div class="investigation-drawer-panel" role="dialog" aria-modal="false" aria-labelledby="investigation-drawer-title">
        <header><h2 id="investigation-drawer-title">Investigation</h2>
          <button type="button" data-plan-action="collapse" aria-label="Close investigation panel">✕</button></header>
        <div class="investigation-drawer-live sr-only" role="status" aria-live="polite"></div>
        <div class="investigation-drawer-body"><p class="investigation-empty">Ask SHERLOCK an evidence question to prepare a plan.</p></div>
      </div>`;
    shell.appendChild(drawer);

    const body = drawer.querySelector(".investigation-drawer-body");
    const tab = drawer.querySelector(".investigation-drawer-tab");
    const live = drawer.querySelector(".investigation-drawer-live");
    const unsubscribers = [];
    let investigationId = null;
    let investigation = null;
    let plan = null;
    let assignments = [];
    let findings = [];
    let evidenceMap = {};
    let synthesis = null;
    let open = false;
    let editing = false;
    let lastStatus = null;
    let previousFocus = null;

    function stopListeners() {
        while (unsubscribers.length) unsubscribers.pop()?.();
    }

    function setOpen(next, focus = true) {
        open = next;
        drawer.classList.toggle("is-open", open);
        drawer.classList.toggle("is-closed", !open);
        drawer.setAttribute("aria-hidden", String(!open));
        drawer.querySelector(".investigation-drawer-panel").setAttribute(
            "aria-modal",
            String(open && window.matchMedia("(max-width: 700px)").matches)
        );
        tab.setAttribute("aria-expanded", String(open));
        if (open && focus) {
            previousFocus = document.activeElement;
            drawer.querySelector("header button")?.focus();
        } else if (!open && focus) {
            previousFocus?.focus?.();
        }
    }

    function renderList(title, values, className = "") {
        if (!values.length) return `<section class="${className}">${title ? sectionHeader(title) : ""}<p class="investigation-muted">None recorded.</p></section>`;
        return `<section class="${className}">${title ? sectionHeader(title) : ""}<ul>${values.map((item) => `<li>${escapeHtml(String(item))}</li>`).join("")}</ul></section>`;
    }

    function renderInvestigationRoles() {
        const roleIds = ["smith", "evidence_association_specialist", "theco", "sherlock"];
        return `<section>${sectionHeader("Investigation roles")}<div class="investigation-role-map">${roleIds.map((agentId) => {
            const identity = specialistIdentity(agentId);
            return `<article><div><strong>${escapeHtml(identity.displayName)}</strong>
              <span>${escapeHtml(identity.roleTitle)}</span>
              <p>${escapeHtml(identity.description || "")}</p></div></article>`;
        }).join("")}</div></section>`;
    }

    function renderAssignments() {
        const findingCounts = findings.reduce((counts, finding) => {
            const agentId = normalizeSpecialistId(finding.agent);
            counts[agentId] = (counts[agentId] || 0) + 1;
            return counts;
        }, {});
        const visibleAssignments = assignments.length ? assignments : list(plan?.assignments);
        return `<section>${sectionHeader("Specialist assignments")}<div class="investigation-assignments">${visibleAssignments.map((assignment) => `
          <article><div><strong>${escapeHtml(specialistIdentity(assignment.agent).displayName)}</strong>
          <span>${escapeHtml(specialistIdentity(assignment.agent).roleTitle)}</span></div>
          <b data-status="${escapeHtml(assignment.status || "pending")}">${escapeHtml(STATUS_LABELS[assignment.status] || assignment.status || "Pending")}</b>
          <small>${Number(findingCounts[normalizeSpecialistId(assignment.agent)] || 0)} findings · ${Number(assignment.attempts || 0)} attempts</small></article>`).join("") || '<p class="investigation-muted">Assignments begin after approval.</p>'}</div></section>`;
    }

    function renderFindings() {
        return `<section>${sectionHeader("Findings")} <span class="investigation-findings-count">${findings.length}</span>
          <div class="investigation-findings">${boundedFindings(findings).map((finding) => {
            const refs = findingEvidenceIds(finding, evidenceMap);
            return `<article><header><strong>${escapeHtml(finding.summary || finding.type || "Specialist finding")}</strong>
              <b>${escapeHtml(specialistIdentity(finding.agent || "sherlock").displayName)}</b></header>
              <div class="investigation-finding-meta"><span>Status: ${escapeHtml(finding.status || "Observation")}</span>
              <span>Confidence: ${readableConfidence(finding.confidence)}</span>
              <span>Evidence quality: ${escapeHtml(readableEvidenceQuality(finding.evidenceQuality))}</span></div>
              <div class="investigation-evidence-links">${refs.map((id) => `<button type="button" data-artifact-id="${escapeHtml(id)}">Open evidence ${escapeHtml(id.slice(0, 12))}</button>`).join("") || '<span>Evidence reference unavailable</span>'}</div></article>`;
        }).join("") || '<p class="investigation-muted">Findings will appear from authoritative specialist records.</p>'}</div></section>`;
    }

    function renderBrief() {
        if (!synthesis) return "";
        const provenance = synthesisProvenance(synthesis, findings);
        const synthesisEvidenceQuality = readableEvidenceQuality(synthesis.evidenceQuality, synthesis.evidenceQualityLabel);
        return `<section class="investigation-brief">${sectionHeader("Investigation brief")}
          <h4>Executive finding</h4><p>${escapeHtml(synthesis.summary || "No summary available.")}</p>
          <h4>What the evidence establishes</h4>${renderProvenanceFindings(provenance.findings)}
          <h4>Supported interpretation</h4><p>${escapeHtml(synthesis.conclusion || "No interpretation recorded.")}</p>
          ${renderProvenanceContradictions(provenance.contradictions)}
          ${renderProvenanceRecommendations(provenance.recommendations)}
          <div class="investigation-brief-meta"><span>Confidence: ${escapeHtml(String(synthesis.confidence || "unknown"))}</span>
          <span>Evidence quality: ${escapeHtml(synthesisEvidenceQuality)}</span>
          ${renderProvenanceConclusion(provenance.conclusion)}</div></section>`;
    }

    function synthesisProvenance(synthesis, localFindings) {
        return synthesizeProvenance(synthesis, localFindings);
    }

    function renderProvenanceFindings(items) {
        if (!items || !items.length) return `<section><p class="investigation-muted">None recorded.</p></section>`;
        return `<section><ul>${items.map(function(item, idx) {
            var counts = buildEvidenceCounts([item]);
            var parts = [escapeHtml(item.statement)];
            if (item.sourceSpecialist) parts.push('<span class="provenance-specialist">Source: ' + escapeHtml(specialistIdentity(item.sourceSpecialist).displayName || item.sourceSpecialist) + '</span>');
            if (counts.supporting || counts.conflicting) parts.push('<span class="provenance-evidence">Evidence: ' + counts.supporting + ' supporting' + (counts.conflicting ? ' · ' + counts.conflicting + ' conflicting' : '') + '</span>');
            else parts.push('<span class="provenance-evidence provenance-evidence--none">No linked evidence</span>');
            if (item.evidenceSufficiency && item.evidenceSufficiency !== "unknown") parts.push('<span class="provenance-sufficiency">Sufficiency: ' + escapeHtml(item.evidenceSufficiency) + '</span>');
            if (item.unresolvedQuestions && item.unresolvedQuestions.length) parts.push('<span class="provenance-unresolved">' + item.unresolvedQuestions.length + ' unresolved</span>');
            if (isLegacyItem(item)) parts.push('<span class="provenance-legacy-tag">Legacy</span>');
            var evidenceHtml = '';
            if (shouldShowEvidenceActions(item)) {
                var allIds = deduplicateIds((item.supportingEvidence || []).concat(item.conflictingEvidence || []));
                evidenceHtml = ' <span class="provenance-evidence-actions">' + allIds.slice(0, 3).map(function(id) {
                    return '<button type="button" data-artifact-id="' + escapeHtml(id) + '" class="provenance-evidence-btn">Evidence ' + escapeHtml(id.slice(0, 8)) + '</button>';
                }).join('') + '</span>';
            }
            var traceBtn = renderTraceButton(item, "finding", idx);
            var traceId = "reasoning-trace-" + safeItemId(item, "finding_" + idx);
            var traceContent = renderTraceContent(buildTraceForItem(item, "finding"));
            return '<li>' + parts.join(' ') + evidenceHtml + traceBtn + '<div id="' + escapeHtml(traceId) + '" class="reasoning-trace-region" role="region" aria-label="Reasoning trace for finding" hidden>' + traceContent + '</div></li>';
        }).join("")}</ul></section>`;
    }

    function renderProvenanceContradictions(items) {
        if (!items || !items.length) return "";
        return `<section class="investigation-contradictions">${sectionHeader("Contradictions")}<ul>${items.map(function(item, idx) {
            var parts = [escapeHtml(item.statement)];
            if (item.sourceSpecialists && item.sourceSpecialists.length) parts.push('<span class="provenance-specialist">Between: ' + item.sourceSpecialists.map(function(s) { return escapeHtml(specialistIdentity(s).displayName || s); }).join(", ") + '</span>');
            if (item.status) parts.push('<span class="provenance-status provenance-status--' + escapeHtml(item.status) + '">' + escapeHtml(item.status) + '</span>');
            var summary = getContradictionSummary(item);
            if (summary.total > 0) parts.push('<span class="provenance-evidence">Evidence: ' + summary.forA + ' for A · ' + summary.forB + ' for B</span>');
            var bothHtml = '';
            if (summary.bothSides) {
                var allIds = deduplicateIds((item.evidenceForA || []).concat(item.evidenceForB || []));
                bothHtml = ' <span class="provenance-evidence-actions">' +
                    '<button type="button" data-artifact-id="' + escapeHtml(allIds[0]) + '" class="provenance-evidence-btn">View Both</button></span>';
            }
            var traceBtn = renderTraceButton(item, "contradiction", idx);
            var traceId = "reasoning-trace-" + safeItemId(item, "contradiction_" + idx);
            var traceContent = renderTraceContent(buildTraceForItem(item, "contradiction"));
            return '<li>' + parts.join(' ') + bothHtml + traceBtn + '<div id="' + escapeHtml(traceId) + '" class="reasoning-trace-region" role="region" aria-label="Reasoning trace for contradiction" hidden>' + traceContent + '</div></li>';
        }).join("")}</ul></section>`;
    }

    function renderProvenanceRecommendations(items) {
        if (!items || !items.length) return "";
        return `<section>${sectionHeader("Limitations and next questions")}<ul>${items.map(function(item, idx) {
            var parts = [escapeHtml(item.statement)];
            if (item.basis && item.basis !== "unknown") parts.push('<span class="provenance-basis">Basis: ' + escapeHtml(item.basis) + '</span>');
            if (item.sourceSpecialist) parts.push('<span class="provenance-specialist">Source: ' + escapeHtml(specialistIdentity(item.sourceSpecialist).displayName || item.sourceSpecialist) + '</span>');
            var traceBtn = renderTraceButton(item, "recommendation", idx);
            var traceId = "reasoning-trace-" + safeItemId(item, "recommendation_" + idx);
            var traceContent = renderTraceContent(buildTraceForItem(item, "recommendation"));
            return '<li>' + parts.join(' ') + traceBtn + '<div id="' + escapeHtml(traceId) + '" class="reasoning-trace-region" role="region" aria-label="Reasoning trace for recommendation" hidden>' + traceContent + '</div></li>';
        }).join("")}</ul></section>`;
    }

    function renderProvenanceConclusion(conclusion) {
        if (!conclusion) return "";
        var parts = [];
        if (conclusion.evidenceSufficiency && conclusion.evidenceSufficiency !== "unknown") parts.push('<span>Sufficiency: ' + escapeHtml(conclusion.evidenceSufficiency) + '</span>');
        if (conclusion.unresolvedQuestions && conclusion.unresolvedQuestions.length) parts.push('<span>Unresolved: ' + conclusion.unresolvedQuestions.length + '</span>');
        var traceBtn = renderTraceButton({ id: "conclusion:structured" }, "conclusion", 0);
        var traceId = "reasoning-trace-conclusion_structured";
        var traceContent = renderTraceContent(buildTraceForItem(null, "conclusion"));
        return (parts.length ? parts.join('') : "") + traceBtn + '<div id="' + escapeHtml(traceId) + '" class="reasoning-trace-region" role="region" aria-label="Reasoning trace for conclusion" hidden>' + traceContent + '</div>';
    }

    /* ─── Reasoning trace cache ─── */
    let traceCache = null;
    let lastSynthesisRef = null;
    let lastCaseId = null;
    let lastInvestigationId = null;

    function ensureTraceService() {
        if (!synthesis) return null;
        if (caseId !== lastCaseId || investigationId !== lastInvestigationId || synthesis !== lastSynthesisRef) {
            traceCache = createTraceCache();
            lastSynthesisRef = synthesis;
            lastCaseId = caseId;
            lastInvestigationId = investigationId;
        }
        return traceCache.build(synthesis, findings);
    }

    function safeItemId(item, fallback) {
        if (item && item.id) return String(item.id).replace(/[^a-zA-Z0-9_-]/g, "_");
        return "item_" + String(fallback);
    }

    function renderTraceButton(item, itemType, itemIndex) {
        var id = safeItemId(item, itemType + "_" + itemIndex);
        var targetId = "reasoning-trace-" + id;
        return ' <button type="button" class="reasoning-trace-btn" aria-expanded="false" aria-controls="' + escapeHtml(targetId) + '" data-trace-item-id="' + escapeHtml(id) + '" data-trace-type="' + escapeHtml(itemType) + '">Trace reasoning</button>';
    }

    function renderTraceContent(trace) {
        if (!trace) return "";
        var rows = [];
        if (trace.findings && trace.findings.length > 0) rows.push({ label: "Derived from", count: trace.findings.length, unit: "finding" });
        if (trace.supportingEvidence && trace.supportingEvidence.length > 0) {
            var evHtml = trace.supportingEvidence.map(function(ev) {
                if (ev && ev.id) return '<button type="button" data-artifact-id="' + escapeHtml(ev.id) + '" class="reasoning-trace-ev-btn" aria-label="Open supporting evidence: ' + escapeHtml(ev.label || ev.id) + '">' + escapeHtml(ev.label || ev.id.slice(0, 16)) + '</button>';
                return '<span class="reasoning-trace-unavailable">Evidence unavailable</span>';
            }).join("");
            rows.push({ label: "Supported by", customHtml: evHtml });
        }
        if (trace.conflictingEvidence && trace.conflictingEvidence.length > 0) {
            var cevHtml = trace.conflictingEvidence.map(function(ev) {
                if (ev && ev.id) return '<button type="button" data-artifact-id="' + escapeHtml(ev.id) + '" class="reasoning-trace-ev-btn" aria-label="Open conflicting evidence: ' + escapeHtml(ev.label || ev.id) + '">' + escapeHtml(ev.label || ev.id.slice(0, 16)) + '</button>';
                return '<span class="reasoning-trace-unavailable">Evidence unavailable</span>';
            }).join("");
            rows.push({ label: "Challenged by", customHtml: cevHtml });
        }
        if (trace.specialists && trace.specialists.length > 0) {
            rows.push({ label: "Produced by", customHtml: trace.specialists.map(function(s) { return '<span class="reasoning-trace-spec">' + escapeHtml(s.label || s.id) + '</span>'; }).join(", ") });
        }
        if (trace.specialist) rows.push({ label: "Produced by", customHtml: '<span class="reasoning-trace-spec">' + escapeHtml(trace.specialist.label || trace.specialist.id) + '</span>' });
        if (trace.unresolvedQuestions && trace.unresolvedQuestions.length > 0) rows.push({ label: "Unresolved", count: trace.unresolvedQuestions.length, unit: "question" });
        if (trace.basis) rows.push({ label: "Basis", customHtml: '<span class="reasoning-trace-basis">' + escapeHtml(trace.basis) + '</span>' });
        if (trace.sideA && trace.sideA.evidence && trace.sideA.evidence.length > 0) {
            rows.push({ label: "Side A — " + escapeHtml(trace.sideA.label), customHtml: trace.sideA.evidence.map(function(ev) {
                if (ev && ev.id) return '<button type="button" data-artifact-id="' + escapeHtml(ev.id) + '" class="reasoning-trace-ev-btn">' + escapeHtml(ev.label || ev.id.slice(0, 16)) + '</button>';
                return '<span class="reasoning-trace-unavailable">Evidence unavailable</span>';
            }).join("") });
        }
        if (trace.sideB && trace.sideB.evidence && trace.sideB.evidence.length > 0) {
            rows.push({ label: "Side B — " + escapeHtml(trace.sideB.label), customHtml: trace.sideB.evidence.map(function(ev) {
                if (ev && ev.id) return '<button type="button" data-artifact-id="' + escapeHtml(ev.id) + '" class="reasoning-trace-ev-btn">' + escapeHtml(ev.label || ev.id.slice(0, 16)) + '</button>';
                return '<span class="reasoning-trace-unavailable">Evidence unavailable</span>';
            }).join("") });
        }

        if (rows.length === 0) {
            var fallbackParts = ['<span class="reasoning-trace-unavailable">Reasoning path unavailable.</span>'];
            if (trace.subject && trace.subject.label && trace.subject.label.indexOf("Legacy") !== -1) fallbackParts.push('<span class="reasoning-trace-fallback">This item was preserved from an earlier synthesis format.</span>');
            return fallbackParts.join(" ");
        }

        return rows.map(function(r) {
            if (r.customHtml) {
                var countLabel = r.count ? ' <span class="reasoning-trace-count">' + r.count + ' ' + r.unit + (r.count !== 1 ? "s" : "") + '</span>' : "";
                return '<div class="reasoning-trace-row"><span class="reasoning-trace-label">' + escapeHtml(r.label) + ':</span>' + countLabel + '<span class="reasoning-trace-value">' + r.customHtml + '</span></div>';
            }
            return '<div class="reasoning-trace-row"><span class="reasoning-trace-label">' + escapeHtml(r.label) + ':</span> <span class="reasoning-trace-count">' + r.count + ' ' + r.unit + (r.count !== 1 ? "s" : "") + '</span></div>';
        }).join("");
    }

    function buildTraceForItem(item, itemType) {
        var svc = ensureTraceService();
        if (!svc) return null;
        if (itemType === "conclusion") return buildConclusionTrace(svc, "conclusion:structured");
        if (itemType === "finding") return buildFindingTrace(svc, item.id);
        if (itemType === "contradiction") return buildContradictionTrace(svc, item.id);
        if (itemType === "recommendation") return buildRecommendationTrace(svc, item.id);
        return null;
    }

    /* ─── end reasoning trace ─── */

    function authoritativeContradictions() {
        return findings.flatMap((finding) => [
            ...list(finding.contradictions),
            ...list(finding.crossAgentContradictions)
        ]).map((item) => typeof item === "string"
            ? item
            : item?.description || item?.summary || item?.type || "Specialists recorded conflicting evidence."
        ).filter(Boolean).slice(0, 20);
    }

    function render() {
        const status = investigation?.status || plan?.status || "draft";
        const progressivePhase = investigation?.progressivePhase;
        const displayStatus = progressivePhase ? (PROGRESSIVE_PHASE_LABELS[progressivePhase] || STATUS_LABELS[status] || "Draft") : (STATUS_LABELS[status] || "Draft");
        tab.querySelector("b").textContent = findings.length ? `${findings.length} findings` : displayStatus;
        if (status !== lastStatus && lastStatus) live.textContent = `Investigation status changed to ${STATUS_LABELS[status] || status}.`;
        lastStatus = status;
        if (!investigationId || !plan) {
            body.innerHTML = '<p class="investigation-empty">Ask SHERLOCK an evidence question to prepare a plan.</p>';
            return;
        }
        const review = ["draft", "ready_for_review"].includes(plan.status);
        const progressiveHtml = progressivePhase ? `<div class="investigation-progressive-phase"><span class="progressive-indicator ${escapeHtml(progressivePhase)}"></span>Phase: ${escapeHtml(PROGRESSIVE_PHASE_LABELS[progressivePhase] || progressivePhase)}${investigation?.investigationDepth ? ` · Depth ${investigation.investigationDepth}` : ""}${investigation?.reportRevision ? ` · Revision ${investigation.reportRevision}` : ""}</div>` : "";
        body.innerHTML = `
          ${progressiveHtml}
          <section class="investigation-plan-overview">
            <span class="investigation-status">${escapeHtml(STATUS_LABELS[status] || status)}</span>
            ${editing ? `<label>Title<input name="title" maxlength="160" value="${escapeHtml(plan.title || "")}"></label>
            <label>Question<textarea name="question" maxlength="2000">${escapeHtml(plan.question || "")}</textarea></label>
            <label>Scope<textarea name="scope" maxlength="1000">${escapeHtml(plan.scope || "")}</textarea></label>
            <label>Open questions, one per line<textarea name="openQuestions" maxlength="3600">${escapeHtml(list(plan.openQuestions).join("\n"))}</textarea></label>
            <label>Excluded assumptions, one per line<textarea name="exclusions" maxlength="3600">${escapeHtml(list(plan.exclusions).join("\n"))}</textarea></label>` :
            `<h3>${escapeHtml(plan.title || investigation.title || "Investigation")}</h3><p>${escapeHtml(plan.question || investigation.question || "")}</p>
            <h4>Scope</h4><p>${escapeHtml(plan.scope || "Current case evidence.")}</p>`}
          </section>
          <hr class="section-divider">
          ${renderList("Evidence targets", list(plan.evidenceTargets))}
          <hr class="section-divider">
          ${renderInvestigationRoles()}
          <hr class="section-divider">
          ${renderAssignments()}
          ${list(plan.openQuestions).length ? `<hr class="section-divider">${renderList("Open questions", list(plan.openQuestions), "investigation-open-questions")}` : ""}
          ${list(plan.exclusions).length ? `<hr class="section-divider">${renderList("Excluded assumptions", list(plan.exclusions))}` : ""}
          ${status === "active" || TERMINAL.has(status) ? `<hr class="section-divider">${renderFindings()}` : ""}
          ${status === "active" || TERMINAL.has(status) ? list(authoritativeContradictions()).length ? `<hr class="section-divider">${renderList("Contradictions", authoritativeContradictions(), "investigation-contradictions")}` : "" : ""}
          ${renderBrief() ? `<hr class="section-divider">${renderBrief()}` : ""}
          <footer class="investigation-drawer-actions">
            ${review && !editing && plan.status === "ready_for_review" ? '<button type="button" data-plan-action="approve" class="primary">Begin Investigation</button><button type="button" data-plan-action="draft">Save Draft</button><button type="button" data-plan-action="edit">Edit Plan</button><button type="button" data-plan-action="cancel" class="destructive">Cancel</button>' : ""}
            ${review && !editing && plan.status === "draft" ? '<button type="button" data-plan-action="review" class="primary">Review Plan</button><button type="button" data-plan-action="edit">Edit Plan</button><button type="button" data-plan-action="cancel" class="destructive">Cancel</button>' : ""}
            ${editing ? '<button type="button" data-plan-action="save" class="primary">Save Plan</button><button type="button" data-plan-action="discard">Discard</button>' : ""}
          </footer>`;
    }

    function subscribe(id) {
        stopListeners();
        investigationId = id;
        onInvestigationChange?.(id);
        localStorage.setItem(storageKey(user?.uid, projectId), id);
        const root = doc(db, "investigations", id);
        unsubscribers.push(onSnapshot(root, (snapshot) => {
            investigation = snapshot.exists() ? { id: snapshot.id, ...snapshot.data() } : null;
            render();
        }));
        unsubscribers.push(onSnapshot(doc(root, "plans", "user_review"), (snapshot) => {
            plan = snapshot.exists() ? { id: snapshot.id, ...snapshot.data() } : null;
            render();
        }));
        unsubscribers.push(onSnapshot(query(collection(root, "assignments"), orderBy("createdAt", "asc"), limit(10)), (snapshot) => {
            assignments = snapshot.docs.map((item) => ({ id: item.id, ...item.data() }));
            render();
        }));
        unsubscribers.push(onSnapshot(query(collection(root, "findings"), orderBy("createdAt", "desc"), limit(50)), (snapshot) => {
            findings = snapshot.docs.map((item) => ({ id: item.id, ...item.data() }));
            render();
        }));
        unsubscribers.push(onSnapshot(query(collection(root, "evidence"), limit(30)), (snapshot) => {
            evidenceMap = Object.fromEntries(snapshot.docs.map((item) => [item.id, item.data().artifactId]).filter(([, id]) => id));
            render();
        }));
        unsubscribers.push(onSnapshot(doc(root, "synthesis", "latest"), (snapshot) => {
            synthesis = snapshot.exists() ? snapshot.data() : null;
            render();
        }));
    }

    async function call(name, payload = {}) {
        const callable = httpsCallable(getFunctions(), name);
        return callable({ investigationId, planId: plan?.id || "user_review", caseId, projectId, ...payload });
    }

    drawer.addEventListener("click", async (event) => {
        const artifactButton = event.target.closest("[data-artifact-id]");
        if (artifactButton) return onOpenEvidence?.(artifactButton.dataset.artifactId);
        const traceBtn = event.target.closest("[data-trace-item-id]");
        if (traceBtn) {
            const targetId = traceBtn.getAttribute("aria-controls");
            const region = targetId && drawer.querySelector("#" + CSS.escape(targetId));
            if (region) {
                const expanded = traceBtn.getAttribute("aria-expanded") === "true";
                traceBtn.setAttribute("aria-expanded", String(!expanded));
                region.hidden = expanded;
            }
            return;
        }
        const action = event.target.closest("[data-plan-action]")?.dataset.planAction;
        if (!action) return;
        if (action === "collapse") return setOpen(false);
        if (action === "edit") { editing = true; return render(); }
        if (action === "discard") { editing = false; return render(); }
        if (action === "save") {
            const updates = {
                title: body.querySelector('[name="title"]').value,
                question: body.querySelector('[name="question"]').value,
                scope: body.querySelector('[name="scope"]').value,
                openQuestions: body.querySelector('[name="openQuestions"]').value.split("\n"),
                exclusions: body.querySelector('[name="exclusions"]').value.split("\n")
            };
            await call("updateInvestigationPlan", { updates });
            editing = false;
        }
        if (action === "approve") {
            body.querySelector('[data-plan-action="approve"]').disabled = true;
            await call("approveInvestigationPlan");
        }
        if (action === "draft" || action === "review") {
            await call("updateInvestigationPlan", {
                updates: {
                    title: plan.title,
                    question: plan.question,
                    scope: plan.scope,
                    evidenceTargets: list(plan.evidenceTargets),
                    openQuestions: list(plan.openQuestions),
                    exclusions: list(plan.exclusions)
                },
                saveAsDraft: action === "draft"
            });
        }
        if (action === "cancel") await call("cancelInvestigationPlan");
    });
    tab.addEventListener("click", () => setOpen(!open));
    drawer.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !["active", "approved"].includes(investigation?.status)) setOpen(false);
        if (event.key === "Tab" && open && window.matchMedia("(max-width: 700px)").matches) {
            const focusable = [...drawer.querySelectorAll("button:not([disabled]), input:not([disabled]), textarea:not([disabled])")]
                .filter((item) => item.offsetParent !== null);
            if (!focusable.length) return;
            const first = focusable[0];
            const last = focusable[focusable.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        }
    });
    const restored = localStorage.getItem(storageKey(user?.uid, projectId));
    if (restored) subscribe(restored);
    render();
    return {
        open(id) {
            if (id && id !== investigationId) subscribe(id);
            setOpen(true);
        },
        destroy() {
            stopListeners();
            shell.parentNode?.insertBefore(chatPanel, shell);
            shell.remove();
        }
    };
}
