/* ============================================
   Free SHERLOCK Summary download.
   Serializes the EXISTING SHERLOCK Summary the user sees on the Summary
   surface into a Markdown file and downloads it. Pure client-side: no
   payment, no entitlement, no document export, no WATSON, no regeneration.
   Reuses the same summary data + aggregation helpers as the on-screen
   render (resultsSummary.js) so the artifact matches what is displayed.
   ============================================ */

import { buildResultsSummary } from "./resultsSummaryModel.js";
import {
    buildSummaryLede,
    aggregateBreakdownThemes,
    aggregateBreakdownByFrequency,
    breakdownCoverage,
    coverageComplete,
    isDaySummary,
    hasIndexedEvidence
} from "./resultsSummary.js";

function asList(value) {
    return Array.isArray(value) ? value : [];
}

function confidencePct(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return null;
    return `${Math.round(n * 100)}%`;
}

function buildBreakdownMarkdown(stats, summaries) {
    const out = [];
    const daySummaries = asList(summaries)
        .filter(isDaySummary)
        .sort((a, b) => String(a.dateKey || a.summaryId).localeCompare(String(b.dateKey || b.summaryId)));
    const artifactCount = Number(stats?.artifacts || 0);
    const hasSubstance = daySummaries.some((summary) =>
        Boolean(summary.narrative) ||
        Boolean(summary.sections && (
            (summary.sections.whatHappened || []).length ||
            (summary.sections.dominantThemes || []).length ||
            (summary.sections.majorIdeas || []).length
        )) ||
        Boolean(summary.wordFrequency && summary.wordFrequency.length)
    );

    if (artifactCount > 0 && daySummaries.length === 0) {
        out.push("", "Artifacts are indexed, but the initial evidence breakdown has not been generated yet. Chronos summary generation may still be running or may have failed.");
        return out;
    }
    if (!hasSubstance) {
        out.push("", "The chronological breakdown could not read artifact text. Only indexed metadata is available; no evidence-derived substance was extracted.");
        return out;
    }

    const coverage = breakdownCoverage(daySummaries, stats);
    const parts = [];
    if (coverage.totalArtifacts > 0) {
        parts.push(`covers ${coverage.coveredArtifacts.toLocaleString()} of ${coverage.totalArtifacts.toLocaleString()} artifacts`);
    }
    if (coverage.coveredStart && coverage.coveredEnd) {
        const rangeIncomplete = Boolean(coverage.fullStart && coverage.fullEnd
            && (coverage.coveredStart !== coverage.fullStart || coverage.coveredEnd !== coverage.fullEnd));
        const span = rangeIncomplete
            ? ` (${coverage.coveredStart} \u2013 ${coverage.coveredEnd} of ${coverage.fullStart} \u2013 ${coverage.fullEnd})`
            : ` (${coverage.coveredStart} \u2013 ${coverage.coveredEnd})`;
        if (parts.length) parts[parts.length - 1] = `${parts[parts.length - 1]}${span}`;
    }
    if (parts.length) out.push("", `This breakdown currently ${parts.join(" / ")}.`);

    const themes = aggregateBreakdownThemes(daySummaries);
    if (themes.length) {
        out.push("", "## Key topics detected");
        for (const theme of themes) out.push(`- ${theme}`);
    }

    const monthSummaries = summaries.filter((summary) => summary.tier === "month" || String(summary.summaryId || "").startsWith("month_"));
    const useMonths = daySummaries.length > 60 && monthSummaries.length > 0;
    const chronologicalSource = useMonths ? monthSummaries : daySummaries;
    const chronological = chronologicalSource.map((summary) => {
        const label = summary.dateKey || summary.summaryId;
        const count = summary.evidenceCount != null ? ` (${summary.evidenceCount} records)` : "";
        const body = summary.narrative
            || (summary.sections?.whatHappened || []).join("; ")
            || "Evidence indexed for this period.";
        return `${label}${count}: ${body}`;
    });
    if (chronological.length) {
        out.push("", `## ${useMonths ? "Chronological breakdown (monthly)" : "Chronological breakdown"}`);
        for (const item of chronological) out.push(`- ${item}`);
    }

    const observations = aggregateBreakdownByFrequency(daySummaries, ["decisionsMade", "milestones", "notableShifts"]);
    if (observations.length) {
        out.push("", "## Notable evidence-backed observations");
        for (const item of observations) out.push(`- ${item}`);
    }

    const conversations = aggregateBreakdownByFrequency(daySummaries, ["importantConversations"]);
    if (conversations.length) {
        out.push("", "## Important conversations");
        for (const item of conversations) out.push(`- ${item}`);
    }

    const questions = aggregateBreakdownByFrequency(daySummaries, ["openQuestions"]);
    if (questions.length) {
        out.push("", "## Unanswered questions");
        for (const item of questions) out.push(`- ${item}`);
    }

    const sourceIds = [...new Set(daySummaries.flatMap((summary) => summary.sourceIds || []))];
    if (sourceIds.length) {
        out.push("", "## Sources used");
        for (const id of sourceIds) out.push(`- ${id}`);
    }

    const covered = coverage.coveredArtifacts;
    if (covered > 0 && artifactCount > covered) {
        out.push("", `The chronological breakdown covers ${covered} of ${artifactCount} indexed artifacts. ${artifactCount - covered} artifacts are not represented in the breakdown.`);
    }

    if (!coverageComplete(coverage)) {
        out.push("", "This is a partial breakdown. Chronos summaries do not yet span the full indexed case record; the breakdown will expand as summary generation completes.");
    }

    return out;
}

function buildDeepMarkdown(deep) {
    const out = [];
    if (!deep) return out;

    out.push("", "## Investigation Outcome", "");
    out.push(deep.outcome?.label || "Not available", "");

    out.push("## Confidence", "");
    const confPct = deep.confidence?.value != null ? ` (${confidencePct(deep.confidence.value)})` : "";
    out.push(`${deep.confidence?.label || "Not rated"}${confPct}`);
    if (deep.confidence?.description) out.push("", deep.confidence.description);
    if (deep.confidence?.evidenceQuality) out.push("", `Evidence Quality: ${deep.confidence.evidenceQuality}`);
    out.push("");

    if (deep.summary || deep.conclusion) {
        out.push("## Summary", "");
        if (deep.summary) out.push(deep.summary);
        if (deep.conclusion && deep.conclusion !== deep.summary) out.push("", deep.conclusion);
        out.push("");
    }

    const findings = asList(deep.keyFindings);
    out.push("## Key Findings", "");
    if (!findings.length) {
        out.push("No findings recorded.");
    } else {
        for (const f of findings) {
            const meta = [];
            if (f.confidence !== null) meta.push(confidencePct(f.confidence));
            if (f.evidenceCount > 0) meta.push(`${f.evidenceCount} source${f.evidenceCount !== 1 ? "s" : ""}`);
            if (f.conflictingCount > 0) meta.push(`${f.conflictingCount} conflict${f.conflictingCount !== 1 ? "s" : ""}`);
            out.push(`- ${f.statement}${meta.length ? ` (${meta.join(" \u00b7 ")})` : ""}`);
        }
    }
    out.push("");

    const evidence = deep.evidence || {};
    out.push("## Evidence Summary", "");
    out.push(`- Total Evidence: ${Number(evidence.totalEvidence || 0).toLocaleString()}`);
    out.push(`- Findings: ${Number(evidence.findingsCount || 0).toLocaleString()}`);
    out.push(`- Claims Total: ${Number(evidence.claimsTotal || 0).toLocaleString()}`);
    out.push(`- Confirmed: ${Number(evidence.confirmed || 0).toLocaleString()}`);
    out.push(`- Disputed: ${Number(evidence.disputed || 0).toLocaleString()}`);
    out.push(`- Unresolved: ${Number(evidence.unresolved || 0).toLocaleString()}`);
    out.push("");

    const unresolved = asList(deep.unresolved);
    out.push("## Unresolved Items", "");
    if (!unresolved.length) {
        out.push("No unresolved investigation items.");
    } else {
        for (const item of unresolved) {
            out.push(`- ${item.statement}${item.status ? ` (${item.status})` : ""}`);
        }
    }
    out.push("");

    const recommendations = asList(deep.recommendations);
    out.push("## Recommended Next Actions", "");
    if (!recommendations.length) {
        out.push("No recommendations available.");
    } else {
        for (const r of recommendations) out.push(`- ${r.statement}`);
    }
    out.push("");

    const agents = asList(deep.agents);
    out.push("## Agent Contributions", "");
    if (!agents.length) {
        out.push("No agent activity recorded.");
    } else {
        for (const a of agents) {
            const stats = [];
            if (a.decisions) stats.push(`${a.decisions} decision${a.decisions !== 1 ? "s" : ""}`);
            if (a.findings) stats.push(`${a.findings} finding${a.findings !== 1 ? "s" : ""}`);
            if (a.assignments) stats.push(`${a.assignments} assignment${a.assignments !== 1 ? "s" : ""}`);
            out.push(`- ${a.displayName}${a.roleTitle ? ` (${a.roleTitle})` : ""}${stats.length ? ` \u2014 ${stats.join(", ")}` : ""}`);
        }
    }
    out.push("");

    const timeline = asList(deep.timeline);
    out.push("## Recent Timeline", "");
    if (!timeline.length) {
        out.push("No timeline events yet.");
    } else {
        for (const t of timeline) {
            out.push(`- ${t.title}${t.status ? ` (${t.status})` : ""}`);
        }
    }

    return out;
}

export function serializeSherlockSummary({ stats = null, summaries = [], deep = null, generatedAt = null } = {}) {
    const md = [];
    const caseName = stats?.caseName || stats?.sourceName || deep?.title || "Active case";
    md.push("# SHERLOCK Summary", "");
    md.push(`- Case: ${caseName}`);
    md.push(`- Generated: ${generatedAt || new Date().toLocaleString("en-US")}`);
    md.push("");

    md.push("## SHERLOCK SUMMARY", "");
    md.push(hasIndexedEvidence(stats) ? "READY" : "PENDING", "");

    const artifacts = Number(stats?.artifacts || 0);
    const conversations = Number(stats?.conversations || 0);
    const messages = Number(stats?.messages || 0);
    const recoveredFiles = Number(stats?.recoveredFiles ?? Math.max(0, artifacts - conversations));
    const sources = Number(stats?.sources || 0);
    const timelineEvents = Number(stats?.timelineEvents || 0);
    const sourceName = stats?.sourceName || stats?.caseName || "";
    const dateRange = stats?.dateRange || null;
    const lede = buildSummaryLede({ artifacts, conversations, messages, recoveredFiles, sources, sourceName, timelineEvents, dateRange });
    md.push(lede, "");

    if (hasIndexedEvidence(stats)) {
        md.push("| Metric | Value |", "| --- | --- |");
        const items = [
            { label: "Artifacts Recovered", value: artifacts },
            { label: "Sources", value: sources },
            { label: "Conversations", value: conversations },
            { label: "Messages", value: messages },
            { label: "Recovered Files", value: recoveredFiles },
            { label: "Timeline Events", value: timelineEvents },
        ];
        for (const item of items) md.push(`| ${item.label} | ${Number(item.value || 0).toLocaleString()} |`);
        md.push("");
    } else {
        md.push("Evidence has been indexed. Open Evidence to review recovered artifacts.", "");
    }
    md.push("> For deeper reconstruction, findings, conclusions, and a full report, call WATSON.");

    const breakdown = buildBreakdownMarkdown(stats, summaries);
    if (breakdown.length) {
        md.push("", "## SHERLOCK INITIAL BREAKDOWN");
        md.push(...breakdown);
    }

    const deepMd = buildDeepMarkdown(deep);
    if (deepMd.length) md.push(...deepMd);

    return md.join("\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

export function downloadSherlockSummary() {
    let stats = null;
    if (typeof window.__sherlockIndexedCaseStats === "function") {
        try { stats = window.__sherlockIndexedCaseStats() || null; } catch (_) { stats = null; }
    }
    let summaries = [];
    if (typeof window.__sherlockTemporalSummaries === "function") {
        try { summaries = window.__sherlockTemporalSummaries() || []; } catch (_) { summaries = []; }
    }
    const data = window.__sherlockCurrentData || null;
    let deep = null;
    if (data && (data.synthesis || (data.findings?.length) || (data.evidence?.length))) {
        try { deep = buildResultsSummary(data); } catch (_) { deep = null; }
    }

    const markdown = serializeSherlockSummary({ stats, summaries, deep });

    const casePart = String(stats?.caseName || stats?.sourceName || deep?.title || "case")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "") || "case";
    const filename = `SHERLOCK-Summary-${casePart}.md`;

    const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}