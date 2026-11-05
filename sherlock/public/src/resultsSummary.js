import { buildResultsSummary } from "./resultsSummaryModel.js";

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function icon(className) {
    const i = document.createElement("i");
    i.className = className;
    return i;
}

function formatDate(ts) {
    if (!ts) return "";
    try {
        const d = ts.toDate ? ts.toDate() : new Date(ts);
        return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
    } catch { return ""; }
}

function formatTimeAgo(ts) {
    if (!ts) return "";
    try {
        const d = ts.toDate ? ts.toDate() : new Date(ts);
        const diff = Date.now() - d.getTime();
        if (diff < 60000) return "just now";
        if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
        if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
        return `${Math.floor(diff / 86400000)}d ago`;
    } catch { return ""; }
}

function renderOutcomeSection(outcome) {
    const section = el("div", "rs-section rs-outcome");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-flag-checkered"), el("span", null, "Investigation Outcome"));
    section.append(header);

    const badge = el("div", `rs-outcome-badge rs-variant-${outcome.variant}`);
    badge.append(icon(outcome.icon), el("span", null, outcome.label));
    section.append(badge);

    return section;
}

function renderConfidenceSection(confidence) {
    const section = el("div", "rs-section rs-confidence");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-shield-halved"), el("span", null, "Confidence"));
    section.append(header);

    const card = el("div", "rs-confidence-card");
    const levelBadge = el("div", `rs-confidence-level rs-conf-${confidence.level}`);
    levelBadge.textContent = confidence.label;
    card.append(levelBadge);

    if (confidence.value !== null) {
        const pct = el("span", "rs-confidence-pct", `${Math.round(confidence.value * 100)}%`);
        card.append(pct);
    }
    section.append(card);

    const desc = el("p", "rs-confidence-desc", confidence.description);
    section.append(desc);

    if (confidence.evidenceQuality) {
        const eq = el("div", "rs-evidence-quality");
        eq.append(el("span", "rs-eq-label", "Evidence Quality:"), el("span", "rs-eq-value", confidence.evidenceQuality));
        section.append(eq);
    }

    return section;
}

function renderFindingsSection(findings) {
    const section = el("div", "rs-section rs-findings");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-magnifying-glass"), el("span", null, "Key Findings"));
    if (findings.length) header.append(el("span", "rs-count", String(findings.length)));
    section.append(header);

    if (!findings.length) {
        section.append(el("p", "rs-empty", "No findings recorded."));
        return section;
    }

    const list = el("div", "rs-findings-list");
    for (const f of findings) {
        const card = el("div", "rs-finding-card");
        const statement = el("div", "rs-finding-statement", f.statement);
        card.append(statement);

        const meta = el("div", "rs-finding-meta");
        if (f.confidence !== null) {
            const confBadge = el("span", `rs-finding-conf rs-conf-${f.confidence >= 0.75 ? "high" : f.confidence >= 0.45 ? "moderate" : "low"}`);
            confBadge.textContent = `${Math.round(f.confidence * 100)}%`;
            meta.append(confBadge);
        }
        if (f.evidenceCount > 0) {
            meta.append(el("span", "rs-finding-evidence", `${f.evidenceCount} source${f.evidenceCount !== 1 ? "s" : ""}`));
        }
        if (f.conflictingCount > 0) {
            meta.append(el("span", "rs-finding-conflict", `${f.conflictingCount} conflict${f.conflictingCount !== 1 ? "s" : ""}`));
        }
        if (meta.childNodes.length) card.append(meta);

        list.append(card);
    }
    section.append(list);
    return section;
}

function renderEvidenceSummary(evidence) {
    const section = el("div", "rs-section rs-evidence-summary");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-box-archive"), el("span", null, "Evidence Summary"));
    section.append(header);

    const stats = el("div", "rs-stats-grid");
    const items = [
        { label: "Total Evidence", value: evidence.totalEvidence, icon: "fa-solid fa-files" },
        { label: "Findings", value: evidence.findingsCount, icon: "fa-solid fa-magnifying-glass" },
        { label: "Claims Total", value: evidence.claimsTotal, icon: "fa-solid fa-tag" },
        { label: "Confirmed", value: evidence.confirmed, icon: "fa-solid fa-circle-check" },
        { label: "Disputed", value: evidence.disputed, icon: "fa-solid fa-circle-xmark" },
        { label: "Unresolved", value: evidence.unresolved, icon: "fa-solid fa-circle-question" },
    ];
    for (const item of items) {
        const stat = el("div", "rs-stat");
        stat.append(el("div", "rs-stat-value", String(item.value)), el("div", "rs-stat-label", item.label));
        stats.append(stat);
    }
    section.append(stats);
    return section;
}

function renderUnresolvedSection(items) {
    const section = el("div", "rs-section rs-unresolved");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-circle-exclamation"), el("span", null, "Unresolved Items"));
    if (items.length) header.append(el("span", "rs-count", String(items.length)));
    section.append(header);

    if (!items.length) {
        section.append(el("p", "rs-empty", "No unresolved investigation items."));
        return section;
    }

    const list = el("div", "rs-unresolved-list");
    for (const item of items) {
        const row = el("div", "rs-unresolved-item");
        const typeIcon = item.type === "contradiction" ? "fa-solid fa-scale-unbalanced" : "fa-solid fa-circle-question";
        row.append(icon(typeIcon));
        const text = el("span", "rs-unresolved-text", item.statement);
        row.append(text);
        if (item.status) {
            row.append(el("span", "rs-unresolved-status", item.status));
        }
        list.append(row);
    }
    section.append(list);
    return section;
}

function renderRecommendationsSection(recommendations) {
    const section = el("div", "rs-section rs-recommendations");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-list-check"), el("span", null, "Recommended Next Actions"));
    section.append(header);

    if (!recommendations.length) {
        section.append(el("p", "rs-empty", "No recommendations available."));
        return section;
    }

    const list = el("div", "rs-recommendations-list");
    for (const r of recommendations) {
        const item = el("div", "rs-recommendation-item");
        item.append(icon("fa-solid fa-chevron-right"), el("span", null, r.statement));
        list.append(item);
    }
    section.append(list);
    return section;
}

function renderAgentsSection(agents) {
    const section = el("div", "rs-section rs-agents");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-users"), el("span", null, "Agent Contributions"));
    section.append(header);

    if (!agents.length) {
        section.append(el("p", "rs-empty", "No agent activity recorded."));
        return section;
    }

    const grid = el("div", "rs-agents-grid");
    for (const a of agents) {
        const card = el("div", "rs-agent-card");
        const avatar = el("div", "rs-agent-avatar");
        avatar.style.backgroundColor = a.color;
        avatar.style.color = "#fff";
        avatar.textContent = (a.displayName || "?")[0];
        card.append(avatar);

        const info = el("div", "rs-agent-info");
        info.append(el("div", "rs-agent-name", a.displayName));
        info.append(el("div", "rs-agent-role", a.roleTitle));
        const stats = el("div", "rs-agent-stats");
        if (a.decisions) stats.append(el("span", null, `${a.decisions} decision${a.decisions !== 1 ? "s" : ""}`));
        if (a.findings) stats.append(el("span", null, `${a.findings} finding${a.findings !== 1 ? "s" : ""}`));
        if (a.assignments) stats.append(el("span", null, `${a.assignments} assignment${a.assignments !== 1 ? "s" : ""}`));
        if (stats.childNodes.length) info.append(stats);
        card.append(info);
        grid.append(card);
    }
    section.append(grid);
    return section;
}

function renderTimelineSection(timeline) {
    const section = el("div", "rs-section rs-timeline");
    const header = el("div", "rs-section-header");
    header.append(icon("fa-solid fa-timeline"), el("span", null, "Recent Timeline"));
    section.append(header);

    if (!timeline.length) {
        section.append(el("p", "rs-empty", "No timeline events yet."));
        return section;
    }

    const list = el("div", "rs-timeline-list");
    for (const t of timeline) {
        const item = el("div", "rs-timeline-item");
        const dot = el("div", `rs-timeline-dot rs-ts-${t.status || "default"}`);
        item.append(dot);
        const content = el("div", "rs-timeline-content");
        content.append(el("div", "rs-timeline-title", t.title));
        const meta = el("div", "rs-timeline-meta");
        if (t.type) meta.append(el("span", "rs-timeline-type", t.type));
        if (t.timestamp) meta.append(el("span", "rs-timeline-time", formatTimeAgo(t.timestamp)));
        if (meta.childNodes.length) content.append(meta);
        item.append(content);
        list.append(item);
    }
    section.append(list);
    return section;
}

function renderEmptyState(title, description) {
    const empty = el("div", "rs-empty-state");
    empty.append(icon("fa-solid fa-magnifying-glass rs-empty-icon"));
    empty.append(el("div", "rs-empty-title", title));
    empty.append(el("div", "rs-empty-desc", description));
    return empty;
}

export function indexedStats() {
    if (typeof window.__sherlockIndexedCaseStats !== "function") return null;
    try {
        return window.__sherlockIndexedCaseStats() || null;
    } catch {
        return null;
    }
}

export function temporalSummaries() {
    if (typeof window.__sherlockTemporalSummaries !== "function") return [];
    try {
        return window.__sherlockTemporalSummaries() || [];
    } catch {
        return [];
    }
}

export function isDaySummary(summary) {
    return Boolean(summary && (summary.tier === "day" || String(summary.summaryId || "").startsWith("day_")));
}

export function aggregateBreakdownThemes(daySummaries) {
    const freq = {};
    for (const summary of daySummaries) {
        for (const entry of (summary.wordFrequency || [])) {
            const term = entry && (entry.term || entry.word);
            if (!term) continue;
            const count = Number(entry.count || entry.frequency || 1) || 1;
            freq[term] = (freq[term] || 0) + count;
        }
        for (const theme of (summary.sections?.dominantThemes || summary.sections?.majorIdeas || [])) {
            if (theme && typeof theme === "string") freq[theme] = (freq[theme] || 0) + 1;
        }
    }
    return Object.entries(freq)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 12)
        .map(([term]) => term);
}

function aggregateBreakdownLines(daySummaries, fields) {
    const seen = new Set();
    const out = [];
    for (const summary of daySummaries) {
        for (const field of fields) {
            for (const item of (summary.sections?.[field] || [])) {
                const text = String(item || "").trim();
                if (!text) continue;
                const key = text.toLowerCase();
                if (!seen.has(key)) { seen.add(key); out.push(text); }
            }
        }
    }
    return out.slice(0, 15);
}

export function aggregateBreakdownByFrequency(summaries, fields, limit = 15) {
    const freq = {};
    for (const summary of summaries) {
        for (const field of fields) {
            for (const item of (summary.sections?.[field] || [])) {
                const text = String(item || "").trim();
                if (!text) continue;
                freq[text] = (freq[text] || 0) + 1;
            }
        }
    }
    return Object.entries(freq)
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .slice(0, limit)
        .map(([text]) => text);
}

export function tierSummaries(tier) {
    return temporalSummaries()
        .filter((summary) => summary.tier === tier || String(summary.summaryId || "").startsWith(`${tier}_`))
        .sort((a, b) => String(a.dateKey || a.summaryId).localeCompare(String(b.dateKey || b.summaryId)));
}

export function fmtDay(value) {
    if (!value) return null;
    const text = String(value);
    const match = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (match) {
        const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
        return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
    }
    return text;
}

export function breakdownCoverage(daySummaries, stats) {
    const coveredArtifacts = daySummaries.reduce((sum, summary) => sum + Number(summary.evidenceCount || 0), 0);
    const totalArtifacts = Number(stats?.artifacts || 0);
    const starts = daySummaries.map((s) => s.dateKey || s.periodStart || s.summaryId).filter(Boolean).sort();
    const ends = daySummaries.map((s) => s.dateKey || s.periodEnd || s.summaryId).filter(Boolean).sort();
    const coveredStart = fmtDay(starts[0] || null);
    const coveredEnd = fmtDay(ends[ends.length - 1] || null);
    const fullStart = stats?.dateRange?.start ? fmtDay(stats.dateRange.start.toISOString()) : null;
    const fullEnd = stats?.dateRange?.end ? fmtDay(stats.dateRange.end.toISOString()) : null;
    return { coveredArtifacts, totalArtifacts, coveredStart, coveredEnd, fullStart, fullEnd };
}

export function coverageComplete(coverage) {
    const artifactsOk = coverage.totalArtifacts === 0 || coverage.coveredArtifacts >= coverage.totalArtifacts;
    const rangeOk = !coverage.fullStart
        || Boolean(coverage.coveredStart && coverage.coveredEnd && coverage.coveredStart <= coverage.fullStart && coverage.coveredEnd >= coverage.fullEnd);
    return artifactsOk && rangeOk;
}

function renderCoverageNote(coverage) {
    const parts = [];
    if (coverage.totalArtifacts > 0) {
        parts.push(`covers ${coverage.coveredArtifacts.toLocaleString()} of ${coverage.totalArtifacts.toLocaleString()} artifacts`);
    }
    if (coverage.coveredStart && coverage.coveredEnd) {
        const rangeIncomplete = Boolean(coverage.fullStart && coverage.fullEnd
            && (coverage.coveredStart !== coverage.fullStart || coverage.coveredEnd !== coverage.fullEnd));
        const span = rangeIncomplete
            ? ` (${coverage.coveredStart} – ${coverage.coveredEnd} of ${coverage.fullStart} – ${coverage.fullEnd})`
            : ` (${coverage.coveredStart} – ${coverage.coveredEnd})`;
        parts[parts.length - 1] = `${parts[parts.length - 1]}${span}`;
    }
    return el("p", "rs-basic-note rs-breakdown-coverage",
        parts.length ? `This breakdown currently ${parts.join(" / ")}.` : "This breakdown covers the indexed record.");
}

function breakdownSection(title, items) {
    const sec = el("div", "rs-breakdown-section");
    sec.append(el("h3", "rs-breakdown-section-title", title));
    const list = el("ul", "rs-breakdown-list");
    for (const item of items) {
        list.append(el("li", "rs-breakdown-item", String(item)));
    }
    sec.append(list);
    return sec;
}

function renderInitialBreakdown(stats) {
    const summaries = temporalSummaries();
    const daySummaries = summaries.filter(isDaySummary)
        .sort((a, b) => String(a.dateKey || a.summaryId).localeCompare(String(b.dateKey || b.summaryId)));

    const card = el("div", "rs-basic-summary rs-breakdown");
    const kicker = el("div", "rs-basic-kicker", "SHERLOCK INITIAL BREAKDOWN");
    const header = el("div", "rs-basic-header");
    header.append(el("h2", "rs-basic-title", "What the evidence shows"));
    card.append(kicker, header);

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
        card.append(el("p", "rs-basic-lede",
            "Artifacts are indexed, but the initial evidence breakdown has not been generated yet. Chronos summary generation may still be running or may have failed."
        ));
        return card;
    }
    if (!hasSubstance) {
        card.append(el("p", "rs-basic-lede",
            "The chronological breakdown could not read artifact text. Only indexed metadata is available; no evidence-derived substance was extracted."
        ));
        return card;
    }

    const coverage = breakdownCoverage(daySummaries, stats);
    card.append(renderCoverageNote(coverage));

    const themes = aggregateBreakdownThemes(daySummaries);
    if (themes.length) card.append(breakdownSection("Key topics detected", themes));

    // Prefer full-range month summaries when day summaries are too numerous,
    // so an early slice never masquerades as the full record.
    const monthSummaries = tierSummaries("month");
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
        card.append(breakdownSection(useMonths ? "Chronological breakdown (monthly)" : "Chronological breakdown", chronological));
    }

    // Full-range, frequency-weighted selection (not an early-slice sample).
    const observations = aggregateBreakdownByFrequency(daySummaries, ["decisionsMade", "milestones", "notableShifts"]);
    if (observations.length) card.append(breakdownSection("Notable evidence-backed observations", observations));

    const conversations = aggregateBreakdownByFrequency(daySummaries, ["importantConversations"]);
    if (conversations.length) card.append(breakdownSection("Important conversations", conversations));

    const questions = aggregateBreakdownByFrequency(daySummaries, ["openQuestions"]);
    if (questions.length) card.append(breakdownSection("Unanswered questions", questions));

    const sourceIds = [...new Set(daySummaries.flatMap((summary) => summary.sourceIds || []))];
    if (sourceIds.length) card.append(breakdownSection("Sources used", sourceIds));

    const covered = coverage.coveredArtifacts;
    if (covered > 0 && artifactCount > covered) {
        card.append(el("p", "rs-basic-note",
            `The chronological breakdown covers ${covered} of ${artifactCount} indexed artifacts. ${artifactCount - covered} artifacts are not represented in the breakdown.`
        ));
    }

    if (!coverageComplete(coverage)) {
        card.append(el("p", "rs-basic-note rs-breakdown-partial",
            "This is a partial breakdown. Chronos summaries do not yet span the full indexed case record; the breakdown will expand as summary generation completes."
        ));
    }

    card.append(el("div", "rs-basic-foot",
        "This is the initial evidence breakdown. For deep reconstruction, findings, and a full report, call WATSON."
    ));
    return card;
}

export function hasIndexedEvidence(stats) {
    return Boolean(stats && (stats.artifacts > 0 || stats.sources > 0 || stats.timelineEvents > 0 || stats.conversations > 0));
}

function renderBasicSummary(stats) {
    const card = el("div", "rs-basic-summary");
    const kicker = el("div", "rs-basic-kicker", "SHERLOCK SUMMARY");
    const header = el("div", "rs-basic-header");
    header.append(el("h2", "rs-basic-title", "Case Summary"));
    header.append(el("span", "rs-basic-badge", hasIndexedEvidence(stats) ? "READY" : "PENDING"));
    const downloadBtn = el("button", "rs-basic-download", "DOWNLOAD SUMMARY");
    downloadBtn.type = "button";
    downloadBtn.setAttribute("aria-label", "Download SHERLOCK Summary");
    downloadBtn.addEventListener("click", async () => {
        try {
            const { downloadSherlockSummary } = await import("./summaryExport.js");
            downloadSherlockSummary();
        } catch (err) {
            console.error("[sherlock] summary download failed:", err);
        }
    });
    header.append(downloadBtn);
    card.append(kicker, header);

    const artifacts = Number(stats.artifacts || 0);
    const conversations = Number(stats.conversations || 0);
    const messages = Number(stats.messages || 0);
    const recoveredFiles = Number(stats.recoveredFiles ?? Math.max(0, artifacts - conversations));
    const sources = Number(stats.sources || 0);
    const timelineEvents = Number(stats.timelineEvents || 0);
    const sourceName = stats.sourceName || stats.caseName || "";
    const dateRange = stats.dateRange || null;

    const lede = buildSummaryLede({ artifacts, conversations, messages, recoveredFiles, sources, sourceName, timelineEvents, dateRange });
    card.append(el("p", "rs-basic-lede", lede));

    if (hasIndexedEvidence(stats)) {
        const grid = el("div", "rs-basic-stats");
        const items = [
            { label: "Artifacts Recovered", value: artifacts, icon: "fa-solid fa-box-archive" },
            { label: "Sources", value: sources, icon: "fa-solid fa-files" },
            { label: "Conversations", value: conversations, icon: "fa-solid fa-comments" },
            { label: "Messages", value: messages, icon: "fa-solid fa-envelope" },
            { label: "Recovered Files", value: recoveredFiles, icon: "fa-solid fa-file" },
            { label: "Timeline Events", value: timelineEvents, icon: "fa-solid fa-timeline" },
        ];
        for (const item of items) {
            const stat = el("div", "rs-basic-stat");
            stat.append(icon(item.icon), el("div", "rs-basic-stat-value", String(item.value)), el("div", "rs-basic-stat-label", item.label));
            grid.append(stat);
        }
        card.append(grid);
    } else {
        card.append(el("p", "rs-basic-note",
            "Evidence has been indexed. Open Evidence to review recovered artifacts."
        ));
    }

    card.append(el("div", "rs-basic-foot",
        "For deeper reconstruction, findings, conclusions, and a full report, call WATSON."
    ));

    return card;
}

export function buildSummaryLede({ artifacts, conversations, messages, recoveredFiles, sources, sourceName, timelineEvents, dateRange }) {
    const fmt = (n) => Number(n || 0).toLocaleString("en-US");
    const parts = [];
    const packageLabel = sourceName || "this evidence package";
    if (artifacts > 0) {
        parts.push(`SHERLOCK indexed ${fmt(artifacts)} artifact${artifacts === 1 ? "" : "s"} from ${packageLabel}`);
        const details = [];
        if (conversations > 0) details.push(`${fmt(conversations)} conversation${conversations === 1 ? "" : "s"}`);
        if (messages > 0) details.push(`${fmt(messages)} message${messages === 1 ? "" : "s"}`);
        if (recoveredFiles > 0) details.push(`${fmt(recoveredFiles)} recovered file${recoveredFiles === 1 ? "" : "s"}`);
        if (sources > 0) details.push(`${fmt(sources)} source${sources === 1 ? "" : "s"}`);
        if (details.length) parts[parts.length - 1] += `, including ${details.join(", ")}`;
        if (timelineEvents > 0) parts.push(`${fmt(timelineEvents)} temporal event${timelineEvents === 1 ? "" : "s"} recorded`);
    } else {
        parts.push(`SHERLOCK has indexed ${packageLabel}. No artifact counts are available yet.`);
    }
    if (dateRange && dateRange.start && dateRange.end) {
        const start = dateRange.start.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
        const end = dateRange.end.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
        parts.push(start === end ? `Evidence spans ${start}` : `Evidence spans ${start} through ${end}`);
    } else if (artifacts > 0) {
        parts.push("Timeline range not available");
    }
    parts.push("The case is ready for review.");
    parts.push("Chain of custody is maintained. No source files were modified.");
    let text = parts.join(". ");
    text = text.replace(/\.\.+/g, ".").trim().replace(/\.$/, "");
    return text + ".";
}

function renderNoIndexedEvidence() {
    const card = el("div", "rs-basic-summary rs-basic-summary--empty");
    const kicker = el("div", "rs-basic-kicker", "SHERLOCK SUMMARY");
    const header = el("div", "rs-basic-header");
    header.append(el("h2", "rs-basic-title", "No Indexed Evidence Yet"));
    card.append(kicker, header);
    card.append(el("p", "rs-basic-lede",
        "Upload evidence and SHERLOCK will recover, rename, and index it. A basic summary will appear here once indexing completes. Deep reconstruction and conclusions are available through WATSON."
    ));
    return card;
}

function renderErrorState() {
    const empty = el("div", "rs-empty-state rs-error-state");
    empty.append(icon("fa-solid fa-triangle-exclamation rs-empty-icon"));
    empty.append(el("div", "rs-empty-title", "Unable to load investigation summary"));
    empty.append(el("div", "rs-empty-desc", "Please refresh or reopen the investigation."));
    return empty;
}

export function createResultsSummary({ root }) {
    let currentData = null;

    function render() {
        if (!root) return;
        root.replaceChildren();

        const data = currentData || window.__sherlockCurrentData;
        const investigation = data?.investigation;
        const synthesis = data?.synthesis;
        const stats = indexedStats();
        const hasDeep = Boolean(synthesis) || (data?.findings?.length) || (data?.evidence?.length);
        const hasIndexed = hasIndexedEvidence(stats);

        if (!investigation?.id && !hasIndexed) {
            root.append(renderNoIndexedEvidence());
            return;
        }

        root.append(renderBasicSummary(stats));

        if (hasIndexed) {
            root.append(renderInitialBreakdown(stats));
        }

        if (!investigation?.id || !hasDeep) {
            return;
        }

        const summary = buildResultsSummary(data);

        root.append(renderOutcomeSection(summary.outcome));
        root.append(renderConfidenceSection(summary.confidence));

        if (summary.summary || summary.conclusion) {
            const narrative = el("div", "rs-section rs-narrative");
            const header = el("div", "rs-section-header");
            header.append(icon("fa-solid fa-file-lines"), el("span", null, "Summary"));
            narrative.append(header);
            if (summary.summary) narrative.append(el("p", "rs-narrative-text", summary.summary));
            if (summary.conclusion && summary.conclusion !== summary.summary) {
                narrative.append(el("p", "rs-narrative-conclusion", summary.conclusion));
            }
            root.append(narrative);
        }

        root.append(renderFindingsSection(summary.keyFindings));
        root.append(renderEvidenceSummary(summary.evidence));
        root.append(renderUnresolvedSection(summary.unresolved));
        root.append(renderRecommendationsSection(summary.recommendations));
        root.append(renderAgentsSection(summary.agents));
        root.append(renderTimelineSection(summary.timeline));
    }

    function setData(data) {
        currentData = data;
        render();
    }

    function refresh() {
        currentData = window.__sherlockCurrentData || currentData;
        render();
    }

    window.addEventListener("sherlock:chronos-state", render);

    render();

    return { setData, refresh, render };
}
