const STATUS_CLASS_BY_TYPE = {
    cyan: "status-cyan",
    emerald: "status-emerald",
    rose: "status-rose",
    slate: "status-slate",
    amber: "status-amber",
    orange: "status-orange",
    gold: "status-gold",
    purple: "status-purple"
};

const DOT_CLASS_BY_TYPE = {
    cyan: "text-cyan-500",
    emerald: "text-emerald-500",
    rose: "text-rose-500",
    slate: "text-slate-500",
    amber: "text-amber-500",
    orange: "text-orange-500",
    gold: "text-yellow-500",
    purple: "text-purple-500"
};

import { extToClass, formatBytes } from "./ui/formatters.js";
import { escapeHtml } from "./ui/shared.js";
import { EVIDENCE_ASSOCIATION_SPECIALIST_ID, specialistIdentity } from "./specialistIdentity.js";
export { extToClass, formatBytes, groupEventsByDate, readingTime } from "./ui/formatters.js";
export { showCasePrompt } from "./ui/dialogs.js";

export function createConsoleLogger(consoleFeed) {
    return function addConsoleLog(tag, status, message, type = "cyan", telemetry = null) {
        if (!consoleFeed) return;

        const time = new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit"
        });

        const entry = document.createElement("div");
        entry.className = "console-entry";
        entry.setAttribute("tabindex", "0");
        entry.setAttribute("role", "button");
        if (telemetry) {
            entry.dataset.telemetry = JSON.stringify(telemetry);
        }
        entry.dataset.tag = tag;
        entry.dataset.status = status;
        entry.dataset.message = message;
        entry.dataset.type = type;
        entry.dataset.time = time;

        const left = document.createElement("div");
        left.className = "flex items-center gap-2 min-w-0";

        const timeEl = document.createElement("span");
        timeEl.className = "ce-time";
        timeEl.textContent = time;

        const badge = document.createElement("span");
        badge.className = `status-badge ${STATUS_CLASS_BY_TYPE[type] || STATUS_CLASS_BY_TYPE.cyan}`;
        badge.textContent = tag;

        const messageEl = document.createElement("span");
        messageEl.className = "ce-msg";
        messageEl.textContent = `[${status}] ${message}`;

        const dot = document.createElement("i");
        dot.className = `ce-dot ${DOT_CLASS_BY_TYPE[type] || DOT_CLASS_BY_TYPE.cyan}`;

        left.append(timeEl, badge, messageEl);
        entry.append(left, dot);

        entry.addEventListener("click", () => showConsoleDetail(entry));
        entry.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                showConsoleDetail(entry);
            }
        });

        consoleFeed.prepend(entry);
    };
}

function showConsoleDetail(entry) {
    const existing = document.getElementById("console-detail-overlay");
    if (existing) existing.remove();

    const tag = entry.dataset.tag || "";
    const status = entry.dataset.status || "";
    const message = entry.dataset.message || "";
    const type = entry.dataset.type || "cyan";
    const time = entry.dataset.time || "";
    let telemetry = null;
    try {
        telemetry = entry.dataset.telemetry ? JSON.parse(entry.dataset.telemetry) : null;
    } catch { /* ignore */ }

    const SENSITIVE_KEYS = [
        "apiKey", "api_key", "apikey",
        "token", "tokens",
        "authorization", "authHeader",
        "hiddenPrompt", "systemPrompt", "system_prompt",
        "privateReasoning", "private_reasoning",
        "stackTrace", "stack_trace",
    ];

    function isSensitive(key) {
        return SENSITIVE_KEYS.some((k) => key.toLowerCase().includes(k.toLowerCase()));
    }

    function fieldHtml(label, value, code = false) {
        if (value == null || value === "") return "";
        const cls = code ? "console-detail-field-value code" : "console-detail-field-value";
        return `
            <div class="console-detail-field">
                <div class="console-detail-field-label">${escapeHtml(label)}</div>
                <div class="${cls}">${escapeHtml(String(value))}</div>
            </div>
        `;
    }

    let bodyHtml = fieldHtml("Time", time);
    bodyHtml += fieldHtml("Category", tag);
    bodyHtml += fieldHtml("Event", status);
    bodyHtml += fieldHtml("Message", message);

    if (telemetry && typeof telemetry === "object") {
        const safeFields = [
            ["agent", "Agent"],
            ["status", "Status"],
            ["stage", "Stage"],
            ["investigationId", "Investigation ID"],
            ["sourceId", "Source ID"],
            ["jobId", "Job ID"],
            ["projectId", "Project ID"],
        ];
        for (const [key, label] of safeFields) {
            if (telemetry[key] != null) {
                bodyHtml += fieldHtml(label, String(telemetry[key]));
            }
        }

        for (const [key, value] of Object.entries(telemetry)) {
            if (safeFields.some(([k]) => k === key)) continue;
            if (key === "message" || key === "event" || key === "tag" || key === "type") continue;
            if (isSensitive(key)) continue;
            if (value == null) continue;
            if (typeof value === "object") {
                const str = JSON.stringify(value, null, 2);
                if (str.length > 2000) continue;
                bodyHtml += fieldHtml(key, str, true);
            } else if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
                const str = String(value);
                if (str.length > 2000) continue;
                bodyHtml += fieldHtml(key, str, str.length > 80);
            }
        }
    }

    const overlay = document.createElement("div");
    overlay.id = "console-detail-overlay";
    overlay.className = "console-detail-overlay";
    overlay.innerHTML = `
        <div class="console-detail-modal" role="dialog" aria-label="Console event details">
            <div class="console-detail-head">
                <h3>Event Details</h3>
                <button class="console-detail-close" id="console-detail-close-btn" aria-label="Close">&times;</button>
            </div>
            <div class="console-detail-body">${bodyHtml}</div>
        </div>
    `;

    document.body.appendChild(overlay);

    const modal = overlay.querySelector(".console-detail-modal");

    function close() {
        overlay.remove();
    }

    overlay.querySelector("#console-detail-close-btn").addEventListener("click", close);
    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) close();
    });
    document.addEventListener("keydown", onKeyDown);
    overlay._cleanup = () => document.removeEventListener("keydown", onKeyDown);

    function onKeyDown(e) {
        if (e.key === "Escape") {
            close();
        }
    }

    // Clean up event listener when overlay is removed
    const observer = new MutationObserver(() => {
        if (!document.body.contains(overlay)) {
            document.removeEventListener("keydown", onKeyDown);
            observer.disconnect();
        }
    });
    observer.observe(document.body, { childList: true });

    modal.focus();
}

export function resetDropZone(dropZone) {
    if (!dropZone) return;
    dropZone.setAttribute("aria-busy", "false");
    dropZone.innerHTML = `
        <div id="drop-zone-content" class="ops-drop-content">
            <div class="ops-drop-label">Add evidence to this case</div>
            <div class="ops-drop-text">Drag and drop, or <span class="ops-drop-link">choose files</span></div>
            <div class="ops-drop-hint">.zip .json .txt .md .csv PDF images</div>
        </div>
    `;
}

/* ------------------------------------------------------------------ */
/*  Telemetry-to-Operational interpretation layer                      */
/* ------------------------------------------------------------------ */

const ROUTE_TIERS = {
    economy:   { display: "ECONOMY",   var: "var(--economy)" },
    single_model: { display: "STANDARD",  var: "var(--standard)" },
    reasoning: { display: "REASONING", var: "var(--reasoning)" },
    research:  { display: "RESEARCH",  var: "var(--research)" },
    panel:     { display: "PANEL",     var: "var(--panel)" },
    aggregate: { display: "AGGREGATE", var: "var(--aggregate)" },
    fallback:  { display: "FALLBACK",  var: "var(--fallback)" },
    escalate:  { display: "ESCALATED", var: "var(--danger)" },
    deny:      { display: "DENIED",    var: "var(--danger)" }
};

function parseCostBossDetail(detail) {
    if (!detail || typeof detail !== "string") return { provider: null, model: null, strategy: null };
    const m = detail.match(/^(.+?)\/(.+?)\s+\((\w+)\)$/);
    if (m) {
        return { provider: m[1].trim(), model: m[2].trim(), strategy: m[3].toLowerCase() };
    }
    return { provider: null, model: null, strategy: null };
}

function routeTierClass(strategy) {
    const tier = ROUTE_TIERS[strategy];
    return tier ? tier.display.toLowerCase() : "";
}

function parseDecisionDetail(detail) {
    if (!detail || typeof detail !== "string") return { decision: null, confidence: null };
    const m = detail.match(/^(\S+?)\s+confidence=(\S+)/);
    if (m) return { decision: m[1], confidence: m[2] };
    return { decision: detail, confidence: null };
}

function pluralize(count, singular, plural = `${singular}s`) {
    return `${count} ${Number(count) === 1 ? singular : plural}`;
}

function parseFirstNumber(pattern, text) {
    const match = text?.match(pattern);
    return match ? Number(match[1]) : null;
}

function formatCountLine(count, singular, plural = `${singular}s`, suffix = "") {
    if (count == null || Number.isNaN(count)) return null;
    return `${pluralize(count, singular, plural)}${suffix}`;
}

function failureOpLabel(detail) {
    const d = String(detail || "").toLowerCase();
    if (d.includes("task_not_claimable") || d.includes("claim")) return "CLAIM FAILED";
    if (d.includes("dispatch")) return "DISPATCH FAILED";
    if (d.includes("write") || d.includes("firestore") || d.includes("permission")) return "WRITE FAILED";
    return "TASK FAILED";
}

function formatSmithDetail(code, detail, message) {
    const text = String(detail || "");
    if (code === "ARTIFACT_ASSESSED") {
        const match = text.match(/^(.+?):\s+(.+?)\s+confidence=([^\s]+)\s+\+(\d+)\/-(\d+)/);
        if (!match) return null;
        const [, artifact, status, confidence, positive, negative] = match;
        return `
            <div class="agent-thought-op agent-thought-op--dim">INTEGRITY</div>
            <div class="agent-thought-body">${escapeHtml(status)} — confidence=${escapeHtml(confidence)}</div>
            <div class="agent-thought-outcome">${escapeHtml(artifact)} · ${escapeHtml(positive)} positive / ${escapeHtml(negative)} negative signals</div>
        `;
    }
    if (code === "AGGREGATE_SUMMARY") {
        const total = parseFirstNumber(/(\d+)\s+total/, text);
        const verified = parseFirstNumber(/(\d+)\s+verified/, text);
        const flagged = parseFirstNumber(/(\d+)\s+flagged/, text);
        const unsupported = parseFirstNumber(/(\d+)\s+unsupported/, text);
        const parts = [
            formatCountLine(total, "artifact"),
            formatCountLine(verified, "verified artifact", "verified artifacts"),
            formatCountLine(flagged, "flagged artifact", "flagged artifacts"),
            formatCountLine(unsupported, "unsupported artifact", "unsupported artifacts")
        ].filter(Boolean);
        if (!parts.length) return null;
        return `
            <div class="agent-thought-op">SUMMARY</div>
            <div class="agent-thought-body">${escapeHtml(parts[0])}</div>
            <div class="agent-thought-outcome">${escapeHtml(parts.slice(1).join(" · "))}</div>
        `;
    }
    return null;
}

function formatWigginsDetail(code, detail) {
    const text = String(detail || "");
    if (code === "STRUCTURE_ASSESSED") {
        const match = text.match(/^(.+?):\s+(\d+)\s+speakers?,\s+(\d+)\s+threads?,\s+(\d+)\s+dates?,\s+(\d+)\s+sections?(?:\s+\+(\d+)\s+refs?)?(?:\s+\+(\d+)\s+urls?)?/);
        if (!match) return null;
        const [, evidenceId, speakers, threads, dates, sections, refs, urls] = match;
        const outcomes = [
            formatCountLine(Number(threads), "conversation thread"),
            formatCountLine(Number(dates), "date anchor"),
            formatCountLine(Number(sections), "section"),
            refs != null ? formatCountLine(Number(refs), "reference linked", "references linked") : null,
            urls != null ? formatCountLine(Number(urls), "URL linked", "URLs linked") : null
        ].filter(Boolean);
        return `
            <div class="agent-thought-op agent-thought-op--dim">STRUCTURE</div>
            <div class="agent-thought-body">${escapeHtml(formatCountLine(Number(speakers), "speaker", "speakers"))}</div>
            <div class="agent-thought-outcome">${escapeHtml(`${evidenceId} · ${outcomes.join(" · ")}`)}</div>
        `;
    }
    if (code === "CROSS_EVIDENCE_ANALYSIS") {
        const contradictions = parseFirstNumber(/(\d+)\s+contradictions?/, text);
        const gaps = parseFirstNumber(/(\d+)\s+sequence gaps?/, text);
        const lines = [];
        if (contradictions != null) {
            lines.push(contradictions === 0 ? "No structural contradictions detected" : formatCountLine(contradictions, "structural contradiction", "structural contradictions"));
        }
        if (gaps != null) {
            lines.push(gaps === 0 ? "No sequence gaps detected" : formatCountLine(gaps, "sequence gap", "sequence gaps", " detected"));
        }
        if (!lines.length) return null;
        return `
            <div class="agent-thought-op">CROSS_REF</div>
            <div class="agent-thought-body">${escapeHtml(lines[0])}</div>
            ${lines[1] ? `<div class="agent-thought-outcome">${escapeHtml(lines.slice(1).join(" · "))}</div>` : ""}
        `;
    }
    if (code === "GROUPS_FORMED") {
        const groups = parseFirstNumber(/(\d+)\s+evidence groups?/, text);
        if (groups == null) return null;
        return `
            <div class="agent-thought-op">GROUP</div>
            <div class="agent-thought-body">${escapeHtml(formatCountLine(groups, "evidence group", "evidence groups", " formed"))}</div>
        `;
    }
    return null;
}

function formatWatsonDetail(code, detail) {
    const text = String(detail || "");
    if (code === "CHRONOLOGY_BUILT") {
        const records = parseFirstNumber(/(\d+)\s+items?\s+ordered/, text);
        const gaps = parseFirstNumber(/(\d+)\s+gap/, text);
        const lines = [];
        if (records != null) lines.push(`Chronological chain built — ${pluralize(records, "record")}`);
        if (gaps != null) lines.push(gaps === 0 ? "No chronology gaps detected" : formatCountLine(gaps, "chronology gap", "chronology gaps", " detected"));
        if (!lines.length) return null;
        return `
            <div class="agent-thought-op">CHRONOLOGY</div>
            <div class="agent-thought-body">${escapeHtml(lines[0])}</div>
            ${lines[1] ? `<div class="agent-thought-outcome">${escapeHtml(lines.slice(1).join(" · "))}</div>` : ""}
        `;
    }
    if (code === "MILESTONES_FOUND") {
        const match = text.match(/(\d+)\s+milestone\(s\)(?::\s*(.+))?/);
        if (!match) return null;
        const count = Number(match[1]);
        const types = match[2] ? ` — ${match[2]}` : "";
        return `
            <div class="agent-thought-op">MILESTONE</div>
            <div class="agent-thought-body">${escapeHtml(formatCountLine(count, "milestone", "milestones", " identified"))}</div>
            ${types ? `<div class="agent-thought-outcome">${escapeHtml(types.slice(3))}</div>` : ""}
        `;
    }
    if (code === "CROSS_AGENT_ISSUE") {
        const match = text.match(/(\d+)\s+issue\(s\)(?::\s*(.+))?/);
        if (!match) return null;
        const count = Number(match[1]);
        const types = match[2] ? ` — ${match[2]}` : "";
        return `
            <div class="agent-thought-op agent-thought-op--error">CONTRADICTION</div>
            <div class="agent-thought-body">${escapeHtml(formatCountLine(count, "cross-agent issue", "cross-agent issues"))}</div>
            ${types ? `<div class="agent-thought-outcome">${escapeHtml(types.slice(3))}</div>` : ""}
        `;
    }
    if (code === "EVIDENCE_QUALITY_RESULT") {
        if (!text) return null;
        return `
            <div class="agent-thought-op">QUALITY</div>
            <div class="agent-thought-body">Evidence quality: ${escapeHtml(text)}</div>
        `;
    }
    return null;
}

const OP_PRIORITY = {
    TASK_RECEIVED:        { sem: "sem-accept",  tier: "quiet",     op: null },
    TASK_STARTED:         { sem: "sem-active",  tier: "quiet",     op: null },
    LOADING_EVIDENCE:     { sem: "sem-active",  tier: "quiet",     op: null },
    INVALID_EVIDENCE:     { sem: "sem-error",   tier: "error",     op: "INVALID" },
    REQUESTING_CAPABILITY:{ sem: "sem-model",   tier: "quiet",     op: null },
    COST_BOSS_SELECTED:   { sem: "sem-cost",    tier: "elevated",  op: "MODEL_ROUTE" },
    MODEL_TIMEOUT:        { sem: "sem-warn",    tier: "warn",      op: "MODEL_TIMEOUT" },
    MODEL_COMPLETE:       { sem: "sem-ok",      tier: "normal",    op: "MODEL_RESPONSE" },
    WRITING_FINDING:      { sem: "",            tier: "quiet",     op: null },
    WRITING_DECISION:     { sem: "sem-decision",tier: "highest",   op: "DECISION" },
    TASK_COMPLETE:        { sem: "sem-complete",tier: "normal",    op: "COMPLETE" },
    TASK_FAILED:          { sem: "sem-error",   tier: "error",     op: "FAILED" },
    TASK_ESCALATED:       { sem: "sem-error",   tier: "error",     op: "ESCALATED" },
    NO_ROUTE:             { sem: "sem-error",   tier: "error",     op: "NO_ROUTE" }
};

/* Lestrade-specific codes */
OP_PRIORITY.DETERMINISTIC_ASSESSMENT_STARTED = { sem: "sem-active", tier: "elevated",op: "ASSESS" };
OP_PRIORITY.ARTIFACT_ASSESSED           = { sem: "",            tier: "quiet",   op: null };
OP_PRIORITY.AGGREGATE_SUMMARY           = { sem: "sem-ok",      tier: "normal",  op: "SUMMARY" };
OP_PRIORITY.DETERMINISTIC_ASSESSMENT_COMPLETE = { sem: "sem-complete",tier: "normal",op: "COMPLETE" };

/* Wiggins-specific codes */
OP_PRIORITY.DETERMINISTIC_ANALYSIS_STARTED = { sem: "sem-active", tier: "elevated",op: "ANALYZE" };
OP_PRIORITY.STRUCTURE_ASSESSED          = { sem: "",            tier: "quiet",   op: null };
OP_PRIORITY.CROSS_EVIDENCE_ANALYSIS     = { sem: "sem-active",  tier: "normal",  op: "CROSS_REF" };
OP_PRIORITY.GROUPS_FORMED               = { sem: "sem-ok",      tier: "normal",  op: "GROUP" };
OP_PRIORITY.DETERMINISTIC_ANALYSIS_COMPLETE = { sem: "sem-complete",tier: "normal",op: "COMPLETE" };

/* Mycroft reconstruction codes */
OP_PRIORITY.ASSIGNMENT_RECEIVED          = { sem: "sem-accept",  tier: "quiet",   op: null };
OP_PRIORITY.READING_STRUCTURAL_FINDINGS  = { sem: "sem-active",  tier: "quiet",   op: null };
OP_PRIORITY.READING_INTEGRITY_FINDINGS   = { sem: "sem-active",  tier: "quiet",   op: null };
OP_PRIORITY.DETERMINISTIC_RECONSTRUCTION_STARTED = { sem: "sem-active", tier: "elevated",op: "RECONSTRUCT" };
OP_PRIORITY.CHRONOLOGY_BUILT            = { sem: "sem-ok",      tier: "normal",  op: "CHRONOLOGY" };
OP_PRIORITY.MILESTONES_FOUND            = { sem: "sem-ok",      tier: "normal",  op: "MILESTONE" };
OP_PRIORITY.CROSS_AGENT_ISSUE           = { sem: "sem-warn",    tier: "warn",    op: "CONTRADICTION" };
OP_PRIORITY.EVIDENCE_QUALITY_RESULT     = { sem: "",            tier: "normal",  op: "QUALITY" };
OP_PRIORITY.DETERMINISTIC_RECONSTRUCTION_COMPLETE = { sem: "sem-complete",tier: "normal",op: "COMPLETE" };
OP_PRIORITY.WRITING_FINDINGS             = { sem: "",            tier: "quiet",   op: null };
OP_PRIORITY.WRITING_DECISIONS            = { sem: "sem-decision",tier: "highest", op: "DECISION" };
OP_PRIORITY.ASSIGNMENT_COMPLETE          = { sem: "sem-complete",tier: "normal",  op: "COMPLETE" };

/* Codes that should stay quiet (no op badge) */
OP_PRIORITY.BUILDING_RECONSTRUCTION_CANDIDATES = { sem: "sem-active", tier: "normal", op: "RECONSTRUCT" };
OP_PRIORITY.REQUESTING_QUARTERMASTER_CAPABILITY = { sem: "sem-model", tier: "quiet", op: null };
OP_PRIORITY.EXECUTING_RECONSTRUCTION     = { sem: "sem-active",  tier: "elevated",op: "RECONSTRUCT" };

function renderBodyFromCode(code, message, detail) {
    const cfg = OP_PRIORITY[code];
    if (!cfg) {
        return `<div class="agent-thought-body">${escapeHtml(message)}</div>`;
    }

    const specialistDetail =
        formatSmithDetail(code, detail, message) ||
        formatWigginsDetail(code, detail) ||
        formatWatsonDetail(code, detail);
    if (specialistDetail) return specialistDetail;

    if (cfg.tier === "quiet") {
        return `<div class="agent-thought-body agent-thought-body--quiet">${escapeHtml(message)}</div>`;
    }

    /* COST_BOSS_SELECTED — rich MODEL_ROUTE block */
    if (code === "COST_BOSS_SELECTED") {
        const p = parseCostBossDetail(detail);
        const strategy = p.strategy && ROUTE_TIERS[p.strategy] ? p.strategy : null;
        const tierDisplay = strategy ? ROUTE_TIERS[strategy].display : "";
        const tierCls = strategy ? `tier-${ROUTE_TIERS[strategy].display.toLowerCase()}` : "";
        return `
            <div class="agent-thought-op">MODEL_ROUTE</div>
            <div class="agent-thought-body">${p.model ? escapeHtml(p.model) : escapeHtml(message)}</div>
            ${tierDisplay ? `<div class="agent-thought-outcome ${tierCls}">${tierDisplay}</div>` : ""}
        `;
    }

    /* WRITING_DECISION / WRITING_DECISIONS — DECISION block */
    if (code === "WRITING_DECISION" || code === "WRITING_DECISIONS") {
        const p = parseDecisionDetail(detail);
        return `
            <div class="agent-thought-op">DECISION</div>
            <div class="agent-thought-body">${p.decision ? escapeHtml(p.decision) : escapeHtml(message)}</div>
            ${p.confidence ? `<div class="agent-thought-outcome">confidence ${escapeHtml(p.confidence)}</div>` : ""}
        `;
    }

    /* MODEL_COMPLETE — MODEL_RESPONSE block */
    if (code === "MODEL_COMPLETE") {
        return `
            <div class="agent-thought-op agent-thought-op--dim">MODEL_RESPONSE</div>
            <div class="agent-thought-body agent-thought-body--dim">${escapeHtml(detail || message)}</div>
        `;
    }

    /* Other operational ops: show operation label as token + message */
    if (cfg.op) {
        const opClass = (cfg.tier === "error" || cfg.tier === "warn") ? "agent-thought-op agent-thought-op--error" : "agent-thought-op";
        const opLabel = code === "TASK_FAILED" ? failureOpLabel(detail || message) : cfg.op;
        return `
            <div class="${opClass}">${escapeHtml(opLabel)}</div>
            <div class="agent-thought-body">${escapeHtml(message)}</div>
        `;
    }

    /* Fallback */
    return `<div class="agent-thought-body">${escapeHtml(message)}</div>`;
}

export function buildAgentThoughtEntry({ agent, message, detail, timestamp, code }) {
    const identity = specialistIdentity(agent);
    const agentLabel = identity.displayName;
    const avatarLetter = identity.avatarLetter || agentLabel.charAt(0);
    const specColor = identity.color || "#9aabbf";
    const timeStr = timestamp
        ? new Date(timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
        : new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const cfg = code ? OP_PRIORITY[code] : null;
    const opLabel = cfg && cfg.op ? cfg.op : "";
    const hasDetail = Boolean(detail && detail !== "null" && detail !== "undefined");
    const entryId = `entry-${escapeHtml(agent)}-${timeStr.replace(/:/g, "")}-${(message || "").slice(0, 20).replace(/\s+/g, "-")}`;
    const tierClass = cfg ? `at-tier-${cfg.tier}` : "at-tier-normal";
    return `
        <div class="at-entry ${tierClass}" data-agent="${escapeHtml(agent)}" data-entry-id="${entryId}">
            <div class="at-entry-row">
                <span class="at-entry-time">${escapeHtml(timeStr)}</span>
                <span class="at-entry-spec" style="--spec-bg:${specColor}">${escapeHtml(avatarLetter)}</span>
                <span class="at-entry-msg">${escapeHtml(message || "")}</span>
                ${opLabel ? `<span class="at-entry-op">${escapeHtml(opLabel)}</span>` : ""}
                ${hasDetail ? `<button class="at-entry-expand" data-entry-id="${entryId}" aria-label="Expand details"><i class="fa-solid fa-chevron-down"></i></button>` : ""}
            </div>
        </div>
    `;
}

export function buildAgentTerminal() {
    return `
        <div id="agent-terminal" class="agent-terminal">
            <div class="at-header">
                <div class="at-header-primary">
                    <i class="fa-solid fa-microchip"></i>
                    <span class="at-title">Raw Agent Terminal</span>
                </div>
                <div class="at-header-meta">
                    <span class="at-case-label" id="at-case-name">—</span>
                    <span class="at-event-count" id="at-event-count">0 events</span>
                    <span class="at-stream-state" id="at-stream-state">
                        <span class="at-stream-dot"></span>
                        <span class="at-stream-label">Idle</span>
                    </span>
                </div>
            </div>

            <div class="at-filters" id="at-filters">
                <button class="at-filter at-filter--active" data-filter="all">All</button>
                <button class="at-filter" data-filter="smith">Lestrade</button>
                <button class="at-filter" data-filter="evidence_association_specialist">Wiggins</button>
                <button class="at-filter" data-filter="watson">Mycroft</button>
            </div>

            <div class="at-stream" id="agent-feed">
                <div class="at-empty" id="at-empty">
                    <i class="fa-solid fa-microchip at-empty-icon"></i>
                    <p class="at-empty-title">No agent records</p>
                    <p class="at-empty-desc">Upload sources and start an investigation to populate the terminal.</p>
                </div>
            </div>

            <div class="at-drawer" id="at-drawer" hidden>
                <div class="at-drawer-header">
                    <span class="at-drawer-title">Event Details</span>
                    <button class="at-drawer-close" id="at-drawer-close" aria-label="Close details">&times;</button>
                </div>
                <div class="at-drawer-body" id="at-drawer-body"></div>
            </div>

            <div class="at-footer" id="at-footer">
                <label class="at-follow-toggle">
                    <input type="checkbox" id="at-follow-cb" checked>
                    <span>Follow Stream</span>
                </label>
            </div>

            <div hidden id="agent-feed-smith"></div>
            <div hidden id="agent-feed-evidence-association"></div>
            <div hidden id="agent-feed-watson"></div>
        </div>
    `;
}

export function buildOpsMetrics(metrics) {
    return metrics.map((m) => `
        <div class="ops-metric">
            <span class="ops-metric-label">${escapeHtml(m.label)}</span>
            <span class="ops-metric-value">${escapeHtml(String(m.value))}</span>
        </div>
    `).join("");
}

export function renderUploadProgress(dropZone, file) {
    if (!dropZone) return;

    dropZone.setAttribute("aria-busy", "true");
    dropZone.innerHTML = `
        <div class="ops-drop-content">
            <div class="ops-upload-file" id="upload-file-name"></div>
            <div class="ops-upload-stage" id="upload-stage-text">Transferring to storage</div>
            <div class="ops-upload-progress" role="progressbar" aria-valuenow="0" aria-valuemin="0" aria-valuemax="100" aria-label="Upload progress">
                <div class="ops-upload-bar" id="upload-progress-bar" style="width:0%"></div>
            </div>
            <div class="ops-upload-bytes" id="upload-bytes-text">Preparing...</div>
        </div>
    `;

    const fileName = document.getElementById("upload-file-name");
    if (fileName) fileName.textContent = file.name;
}

export function updateUploadProgress(bytesTransferred, totalBytes) {
    const safeTotal = totalBytes || 1;
    const progress = Math.max(0, Math.min(100, (bytesTransferred / safeTotal) * 100));
    const progressBar = document.getElementById("upload-progress-bar");
    const bytesText = document.getElementById("upload-bytes-text");
    const progressContainer = progressBar?.closest(".ops-upload-progress");

    if (progressContainer) {
        progressContainer.setAttribute("aria-valuenow", String(Math.round(progress)));
    }
    if (progressBar) progressBar.style.width = `${progress}%`;
    if (bytesText) bytesText.textContent = `${formatBytes(bytesTransferred)} / ${formatBytes(totalBytes)}`;
}

export function renderUploadQueued(dropZone, message = "Queued for processing") {
    if (!dropZone) return;
    dropZone.setAttribute("aria-busy", "false");
    dropZone.innerHTML = `
        <div id="drop-zone-content" class="ops-drop-content">
            <div class="ops-drop-label">${escapeHtml(message)}</div>
            <div class="ops-drop-text" style="font-size:0.65rem;color:var(--sherlock-faint)">Waiting to be assigned to specialists.</div>
        </div>
    `;
}

export function renderUploadFailure(dropZone, errorMessage = "Upload failed") {
    if (!dropZone) return;
    dropZone.setAttribute("aria-busy", "false");
    dropZone.setAttribute("aria-invalid", "true");
    dropZone.innerHTML = `
        <div class="ops-drop-content ops-drop-failed">
            <div class="ops-upload-file">Upload failed</div>
            <div class="ops-upload-stage" id="upload-error-text">${escapeHtml(errorMessage)}</div>
            <div class="ops-drop-retry-hint">Click to retry, or drag a file here</div>
        </div>
    `;
}

function formatMetricValue(value) {
    if (typeof value === "number" && Number.isFinite(value)) {
        return value.toLocaleString();
    }
    if (value === null || value === undefined) return "\u2014";
    return String(value);
}

export function buildReconstructionStats({ filesProcessed, timelineEvents, chronologyBuckets, recoveredSessions, unresolvedFragments, confidence, artifactRecords, artifactMessages, artifactCharacters, unresolvedFragmentsLabel }) {
    const stats = [
        { label: "Conversation Records", value: filesProcessed, css: "recon-stat--emerald", icon: "fa-comments" },
        { label: "Artifact Records", value: artifactRecords, css: "recon-stat--cyan", icon: "fa-file-lines" },
        { label: "Timeline Events", value: timelineEvents, css: "recon-stat--cyan", icon: "fa-timeline" },
        { label: "Chronology Buckets", value: chronologyBuckets, css: "recon-stat--cyan", icon: "fa-folder-tree" },
        { label: "Recovered Sessions", value: recoveredSessions, css: "recon-stat--gold", icon: "fa-receipt" },
        { label: unresolvedFragmentsLabel || "Unresolved Fragments", value: unresolvedFragments, css: "recon-stat--amber", icon: "fa-puzzle-piece" },
        { label: "Reconstruction Confidence", value: confidence, css: "recon-stat--emerald", icon: "fa-chart-line" }
    ];
    if (artifactMessages != null) {
        stats.splice(2, 0, { label: "Messages", value: artifactMessages, css: "recon-stat--cyan", icon: "fa-message" });
    }
    if (artifactCharacters != null) {
        stats.splice(3, 0, { label: "Characters", value: artifactCharacters, css: "recon-stat--cyan", icon: "fa-font" });
    }
    return stats.map((s) => ({ ...s, value: formatMetricValue(s.value) }));
}

export function buildReconstructionSummary(summary) {
    return buildReconstructionStats(summary).map((s) => `
        <div class="recon-stat ${s.css}">
            <span class="recon-stat-label"><i class="fa-solid ${s.icon}"></i> ${s.label}</span>
            <span class="recon-stat-value">${escapeHtml(String(s.value))}</span>
        </div>
    `).join("");
}

export {
  buildChronosArtifactCard, buildChronosCandidateSessionGroup, buildChronosCandidateSessionInspector,
  buildChronosDistStrip, buildChronosEmptyState, buildChronosFeedEmpty, buildChronosFeedToggle,
  buildChronosGridEmpty, buildChronosHourGrid, buildChronosNotice, buildChronosSourceGroup,
  buildChronosSourceInspector, buildEvidenceInspector, buildEvidenceInspectorPlaceholder,
  buildRecoveredSessionPlaceholder, getArtifactTimestamp, getChronosTimestampInfo, matchChronosTime
} from "./ui/chronos.js";
export { renderDashboardHeader } from "./ui/navigation.js";

export function renderStatusTicker(uploads) {
    if (!uploads || uploads.length === 0) {
        return `<span class="ticker-standby">System standby — no active ingestion</span>`;
    }

    const uniqueUploads = Array.from(new Map(uploads.map(u => [u.id, u])).values());

    const statusMap = {
        "uploaded": "Ingested",
        "text_extracted": "Extracting",
        "processing": "Processing",
        "completed": "Recovered"
    };

    return uniqueUploads.map((u) => {
        const flag = statusMap[u.status] || u.status;
        return `<span class="ticker-segment"><span class="ticker-file">${escapeHtml(u.fileName)}</span> <span class="ticker-status">${flag}</span></span>`;
    }).join(`<span class="ticker-divider"></span>`);
}

export function renderRecoveryBrief({ jobs = [], sources = [], scanResults = [], timelineEvents = [], chronologyBuckets = [], recoveryBrief = null } = {}) {
    const brief = recoveryBrief || {};
    const totalSessions = brief.totalSessions;
    const timelineCount = brief.totalTimelineEvents ?? timelineEvents.length;
    const bucketCount = chronologyBuckets.length;
    const highSignal = brief.highSignalSessions;
    const unresolved = brief.unresolvedFragments;
    const confidence = brief.confidenceScore;
    const activePeriods = Array.isArray(brief.activeWorkPeriods) ? brief.activeWorkPeriods : [];
    const hasLiveData = brief.totalSessions !== undefined;

    function safeMetric(value, unit = "") {
        if (value === null || value === undefined) return "\u2014";
        return String(value) + unit;
    }

    const verdictLine = hasLiveData
        ? `Sherlock rebuilt ${safeMetric(totalSessions)} work sessions across ${activePeriods.length} active work periods, with ${safeMetric(timelineCount)} timeline events and ${safeMetric(highSignal)} high-signal clusters (${safeMetric(confidence, "%")} confidence).`
        : `Recovery Brief is being populated. Upload a file to begin reconstruction.`;

    const workPeriodHtml = activePeriods.length > 0
        ? activePeriods.slice(0, 5).map((day) => {
            const d = new Date(day + "T00:00:00");
            const label = d.toLocaleDateString([], { month: "short", day: "numeric" });
            return `
                <div class="recovery-brief-dateitem">
                    <i class="fa-regular fa-calendar-check"></i>
                    <span class="recovery-brief-dateitem-label">${escapeHtml(label)}</span>
                    <span class="recovery-brief-dateitem-count">High activity</span>
                </div>`;
          }).join("")
        : `
            <div class="recovery-brief-dateitem">
                <i class="fa-regular fa-calendar-check"></i>
                <span class="recovery-brief-dateitem-label">Awaiting data</span>
                <span class="recovery-brief-dateitem-count">—</span>
            </div>`;

    return `
        <div class="recovery-brief">
            <div class="recovery-brief-verdict">
                <div class="recovery-brief-verdict-icon">
                    <i class="fa-solid fa-check-double"></i>
                </div>
                <h2 class="recovery-brief-verdict-title">Workspace Recovered</h2>
                <p class="recovery-brief-verdict-sub">${escapeHtml(verdictLine)}</p>
            </div>

            <div class="recovery-brief-stats">
                <div class="timeline-summary-grid" style="grid-template-columns:repeat(3,1fr)">
                    <div class="timeline-stat">
                        <span>Conversations Recovered</span>
                        <strong>${escapeHtml(safeMetric(totalSessions))}</strong>
                    </div>
                    <div class="timeline-stat">
                        <span>Timeline Events Detected</span>
                        <strong>${escapeHtml(safeMetric(timelineCount))}</strong>
                    </div>
                    <div class="timeline-stat">
                        <span>Chronos Day/Hour Buckets</span>
                        <strong>${escapeHtml(safeMetric(bucketCount))}</strong>
                    </div>
                    <div class="timeline-stat">
                        <span>Candidate Work Sessions</span>
                        <strong>${escapeHtml(safeMetric(totalSessions))}</strong>
                    </div>
                    <div class="timeline-stat">
                        <span>High-Signal Periods</span>
                        <strong>${escapeHtml(safeMetric(highSignal))}</strong>
                    </div>
                    <div class="timeline-stat">
                        <span>Unresolved Fragments</span>
                        <strong>${escapeHtml(safeMetric(unresolved))}</strong>
                    </div>
                </div>
            </div>

            <section class="recovery-brief-section">
                <div class="recovery-brief-section-head">
                    <h4>Likely Important Work</h4>
                    <p>${hasLiveData ? "Sherlock identified these as the most significant recovered activity clusters." : "Clusters will appear after files are processed by the Chronos Mapper."}</p>
                </div>
                <div class="recovery-brief-cards">
                    ${hasLiveData ? `
                    <article class="recovery-brief-card">
                        <div class="recovery-brief-card-header">
                            <span class="recovery-brief-card-kind">RECOVERED</span>
                            <span class="recovery-brief-card-tag recovery-brief-card-tag--high">${escapeHtml(String(highSignal))} high-signal</span>
                        </div>
                        <h5 class="recovery-brief-card-title">Chronos Reconstruction</h5>
                        <p class="recovery-brief-card-desc">${escapeHtml(totalSessions)} candidate sessions grouped from ${escapeHtml(String(brief.totalArtifacts || 0))} artifacts across ${escapeHtml(String(activePeriods.length))} active work periods.</p>
                        <div class="recovery-brief-card-meta">
                            <span><i class="fa-regular fa-calendar"></i> ${activePeriods.length} periods</span>
                            <span><i class="fa-regular fa-message"></i> ${escapeHtml(String(brief.totalArtifacts || 0))} artifacts</span>
                            <span><i class="fa-regular fa-clock"></i> ${escapeHtml(String(totalSessions))} sessions</span>
                        </div>
                    </article>
                    ` : `
                    <article class="recovery-brief-card">
                        <div class="recovery-brief-card-header">
                            <span class="recovery-brief-card-kind">PENDING</span>
                            <span class="recovery-brief-card-tag">Awaiting data</span>
                        </div>
                        <h5 class="recovery-brief-card-title">No sessions recovered yet</h5>
                        <p class="recovery-brief-card-desc">Upload a file to trigger extraction and Chronos mapping.</p>
                        <div class="recovery-brief-card-meta">
                            <span><i class="fa-regular fa-clock"></i> Waiting</span>
                        </div>
                    </article>
                    `}
                </div>
            </section>

            <section class="recovery-brief-section">
                <div class="recovery-brief-section-head">
                    <h4>Most activity found on</h4>
                </div>
                <div class="recovery-brief-datelist">
                    ${workPeriodHtml}
                </div>
                <button class="recovery-brief-open-console" id="brief-open-console-btn">
                    <i class="fa-solid fa-rotate-left"></i> Open Chronos Recovery Console
                </button>
            </section>

            <section class="recovery-brief-section">
                <div class="recovery-brief-section-head">
                    <h4>Ask Sherlock</h4>
                    <p>Ask Sherlock what it found...</p>
                </div>
                <div class="recovery-brief-ask">
                    <div class="recovery-brief-ask-input-wrap">
                        <i class="fa-solid fa-magnifying-glass"></i>
                        <input type="text" class="recovery-brief-ask-input" id="brief-ask-input" placeholder="Ask Sherlock what it found..." />
                    </div>
                    <div class="recovery-brief-suggestions">
                        <button class="recovery-brief-suggestion" data-prompt="Show me everything about Chronos.">Show me everything about Chronos.</button>
                        <button class="recovery-brief-suggestion" data-prompt="Find my investor deck work.">Find my investor deck work.</button>
                        <button class="recovery-brief-suggestion" data-prompt="What did I say about BRUNEL memory?">What did I say about BRUNEL memory?</button>
                    </div>
                </div>
            </section>
        </div>
    `;
}

/* ================================
   Chambers workspace builders
   ================================ */

export { buildChambersWorkspace } from "./ui/chambers.js";
