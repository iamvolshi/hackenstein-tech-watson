/* ============================================
   SHERLOCK — Agent Decision Ledger
   Evidentiary surface for specialist decisions,
   actions, and escalations.
   ============================================ */

import { collection, doc, onSnapshot, query, orderBy, limit } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db } from "./firebaseClient.js";
import { specialistIdentity } from "./specialistIdentity.js";
import {
    DECISION_LABELS,
    formatDecisionLabel,
    classifyEvent,
    normalizeDecision,
    normalizeTask,
    normalizeClaim,
    normalizeSynthesis,
    normalizeAllEntries,
    formatTimestamp,
    filterByEventType,
    deduplicationKey,
    SOURCE_ORDER,
    toMillis
} from "./decisionLedgerModel.js";

export { DECISION_LABELS, formatDecisionLabel, classifyEvent, normalizeDecision, normalizeTask, normalizeClaim, normalizeSynthesis, normalizeAllEntries, formatTimestamp, filterByEventType, deduplicationKey, SOURCE_ORDER, toMillis };

/* ─── Event type display config ─── */
const EVENT_TYPE_CONFIG = Object.freeze({
    decision: { icon: "fa-solid fa-gavel", label: "Decision" },
    action: { icon: "fa-solid fa-bolt", label: "Action" },
    escalation: { icon: "fa-solid fa-triangle-exclamation", label: "Escalation" }
});

const FILTERS = [
    { key: "all", label: "All" },
    { key: "decision", label: "Decisions" },
    { key: "action", label: "Actions" },
    { key: "escalation", label: "Escalations" }
];

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function escapeHtml(str) {
    return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

/* ─── Render entry DOM ─── */
function renderEntry(entry) {
    const identity = specialistIdentity(entry.agent);
    const typeConfig = EVENT_TYPE_CONFIG[entry.eventType] || EVENT_TYPE_CONFIG.action;
    const card = el("div", `ledger-entry ledger-entry--${entry.eventType}`);
    card.setAttribute("role", "article");
    card.setAttribute("aria-label", `${identity.displayName}: ${entry.label}`);

    /* Header */
    const header = el("div", "ledger-entry-header");

    const agentBlock = el("div", "ledger-entry-agent");
    const avatar = el("span", "ledger-avatar");
    avatar.style.background = identity.color;
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = identity.avatarLetter;
    const nameSpan = el("span", "ledger-agent-name", identity.displayName);
    const roleSpan = el("span", "ledger-agent-role", identity.roleTitle);
    agentBlock.append(avatar, nameSpan, roleSpan);

    const badge = el("span", `ledger-badge ledger-badge--${entry.eventType}`);
    const badgeIcon = el("i", typeConfig.icon);
    badgeIcon.setAttribute("aria-hidden", "true");
    badge.append(badgeIcon, ` ${typeConfig.label}`);

    const ts = el("time", "ledger-timestamp");
    ts.setAttribute("datetime", new Date(entry.timestamp).toISOString());
    ts.textContent = formatTimestamp(entry.timestamp);

    header.append(agentBlock, badge, ts);
    card.append(header);

    /* Body */
    const body = el("div", "ledger-entry-body");
    body.append(el("div", "ledger-decision-label", entry.label));

    if (entry.summary) {
        body.append(el("div", "ledger-decision-summary", entry.summary));
    }

    const metaRow = el("div", "ledger-meta-row");
    if (entry.evidenceCount > 0) {
        const evSpan = el("span", "ledger-evidence-count");
        const evIcon = el("i", "fa-solid fa-file-lines");
        evIcon.setAttribute("aria-hidden", "true");
        evSpan.append(evIcon, ` ${entry.evidenceCount} evidence item${entry.evidenceCount === 1 ? "" : "s"}`);
        metaRow.append(evSpan);
    } else if (entry.sourceCollection === "synthesis") {
        const synSpan = el("span", "ledger-evidence-count", "Synthesis");
        metaRow.append(synSpan);
    }
    if (entry.confidence !== null) {
        const conf = el("span", "ledger-confidence", `${Math.round(entry.confidence * 100)}%`);
        if (entry.confidence < 0.5) conf.classList.add("is-low");
        metaRow.append(conf);
    }
    if (entry.durationMs !== null) {
        const dur = el("span", "ledger-duration", `${Math.round(entry.durationMs)}ms`);
        metaRow.append(dur);
    }
    if (entry.status) {
        metaRow.append(el("span", `ledger-status-tag ledger-status-tag--${entry.status}`, entry.status));
    }
    const sourceTag = el("span", "ledger-source-tag", entry.sourceCollection);
    metaRow.append(sourceTag);

    if (metaRow.childNodes.length > 0) body.append(metaRow);

    if (entry.reasonCodes.length > 0) {
        const codes = el("div", "ledger-reason-codes");
        for (const code of entry.reasonCodes) {
            codes.append(el("span", "ledger-reason-code", code));
        }
        body.append(codes);
    }

    card.append(body);

    /* Provenance row */
    const provenance = el("div", "ledger-provenance");
    provenance.append(provenanceItem("Agent", entry.agent));
    provenance.append(provenanceItem("Event", entry.eventType));
    provenance.append(provenanceItem("Source", entry.sourceCollection));
    provenance.append(provenanceItem("Document", entry.sourceDocument));
    if (entry.decisionCode) {
        provenance.append(provenanceItem("Code", entry.decisionCode));
    }
    card.append(provenance);

    /* Human review indicator */
    if (entry.humanReviewRequired) {
        const review = el("div", "ledger-human-review");
        review.setAttribute("role", "alert");
        review.innerHTML = '<i class="fa-solid fa-triangle-exclamation" aria-hidden="true"></i> Human review required';
        card.append(review);
    }

    /* Next action / resulting state */
    if (entry.nextAction) {
        const next = el("div", "ledger-next-action");
        next.innerHTML = `<i class="fa-solid fa-arrow-right" aria-hidden="true"></i> ${escapeHtml(entry.nextAction)}`;
        card.append(next);
    }

    /* Expandable evidence basis */
    if (entry.evidenceIds.length > 0 || entry.findingSummary || entry.findingFlags.length > 0 || entry._isSynthesis) {
        const expandBtn = el("button", "ledger-expand-btn");
        expandBtn.setAttribute("aria-expanded", "false");
        const chevron = el("i", "fa-solid fa-chevron-right");
        chevron.setAttribute("aria-hidden", "true");
        expandBtn.append(chevron, " Evidence Basis");

        const basis = el("div", "ledger-evidence-basis");
        basis.setAttribute("role", "region");
        basis.setAttribute("aria-label", "Evidence basis details");

        if (entry.evidenceIds.length > 0) {
            basis.append(el("div", "ledger-basis-label", "Evidence References"));
            const idList = el("div", "ledger-evidence-id-list");
            for (const id of entry.evidenceIds) {
                idList.append(el("span", "ledger-evidence-id", id));
            }
            basis.append(idList);
        } else if (!entry.findingSummary && entry.sourceCollection !== "synthesis") {
            basis.append(el("div", "ledger-evidence-unavailable", "Evidence basis unavailable"));
        }

        if (entry.findingSummary) {
            basis.append(el("div", "ledger-basis-label", "Finding"));
            basis.append(el("div", "ledger-finding-summary", entry.findingSummary));
        }

        if (entry.findingFlags.length > 0) {
            basis.append(el("div", "ledger-basis-label", "Flags"));
            const flagList = el("div", "ledger-finding-flags");
            for (const flag of entry.findingFlags) {
                flagList.append(el("span", "ledger-finding-flag", flag));
            }
            basis.append(flagList);
        }

        expandBtn.addEventListener("click", () => {
            const isOpen = basis.classList.toggle("is-open");
            expandBtn.setAttribute("aria-expanded", String(isOpen));
        });

        card.append(expandBtn, basis);
    } else {
        card.append(el("div", "ledger-evidence-unavailable", "Evidence basis unavailable"));
    }

    return card;
}

function provenanceItem(label, value) {
    const item = el("span", "ledger-provenance-item");
    const lbl = el("span", "ledger-provenance-label", `${label}: `);
    lbl.setAttribute("aria-hidden", "true");
    item.append(lbl);
    item.append(document.createTextNode(String(value)));
    return item;
}

/* ─── Panel states ─── */

function renderNoInvestigation() {
    const wrap = el("div", "ledger-empty");
    wrap.append(el("div", "ledger-empty-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-scale-balanced" aria-hidden="true"></i>';
    wrap.append(el("div", "ledger-empty-title", "No scope selected"));
    wrap.append(el("div", "ledger-empty-desc", "Select a case or investigation to view agent decisions."));
    return wrap;
}

function renderEmpty() {
    const wrap = el("div", "ledger-empty");
    wrap.append(el("div", "ledger-empty-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-scale-balanced" aria-hidden="true"></i>';
    wrap.append(el("div", "ledger-empty-title", "No agent events recorded yet"));
    wrap.append(el("div", "ledger-empty-desc", "Decisions, actions, and escalations will appear here as the investigation or ingestion progresses."));
    return wrap;
}

function renderFilteredEmpty(filter) {
    const wrap = el("div", "ledger-empty");
    wrap.append(el("div", "ledger-empty-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-filter" aria-hidden="true"></i>';
    const filterLabel = FILTERS.find((f) => f.key === filter)?.label || filter;
    wrap.append(el("div", "ledger-empty-title", `No ${filterLabel.toLowerCase()} recorded for this investigation.`));
    wrap.append(el("div", "ledger-empty-desc", "Try selecting a different filter or check back later."));
    return wrap;
}

function renderLoading() {
    const wrap = el("div", "ledger-loading");
    wrap.append(el("div", "ledger-loading-spinner"));
    wrap.append(el("div", "ledger-loading-text", "Loading decision ledger\u2026"));
    return wrap;
}

function renderPermissionFailure() {
    const wrap = el("div", "ledger-error");
    wrap.append(el("div", "ledger-error-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-lock" aria-hidden="true"></i>';
    wrap.append(el("div", "ledger-error-title", "Decision Ledger unavailable"));
    wrap.append(el("div", "ledger-error-desc", "SHERLOCK could not access the investigation records."));
    return wrap;
}

function renderListenerFailure(message, retryFn) {
    const wrap = el("div", "ledger-error");
    wrap.append(el("div", "ledger-error-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-circle-exclamation" aria-hidden="true"></i>';
    wrap.append(el("div", "ledger-error-title", "Live updates interrupted"));
    wrap.append(el("div", "ledger-error-desc", message || "Existing entries may be incomplete or out of date."));
    if (retryFn) {
        const btn = el("button", "ledger-retry-btn", "Retry");
        btn.addEventListener("click", retryFn);
        wrap.append(btn);
    }
    return wrap;
}

function renderOffline() {
    const wrap = el("div", "ledger-empty");
    wrap.append(el("div", "ledger-empty-icon"));
    wrap.lastChild.innerHTML = '<i class="fa-solid fa-wifi" aria-hidden="true"></i>';
    wrap.append(el("div", "ledger-empty-title", "Connection lost"));
    wrap.append(el("div", "ledger-empty-desc", "Reconnect to the network to view agent decisions."));
    return wrap;
}

/* ─── Connection state tracking ─── */

const STREAM_NAMES = ["decisions", "tasks", "claims", "synthesis"];

function buildConnectionState() {
    const s = {};
    for (const name of STREAM_NAMES) s[name] = "idle";
    return s;
}

function computeOverallConnection(conn) {
    const vals = Object.values(conn);
    if (vals.some((v) => v === "error")) return "error";
    if (vals.every((v) => v === "live")) return "live";
    if (vals.some((v) => v === "connecting" || v === "live")) return "connecting";
    return "idle";
}

const CONNECTION_UI = Object.freeze({
    idle: { dotClass: "is-idle", label: "Idle" },
    connecting: { dotClass: "is-connecting", label: "Connecting" },
    live: { dotClass: "is-listening", label: "Live" },
    error: { dotClass: "is-error", label: "Error" },
    offline: { dotClass: "is-offline", label: "Offline" }
});

/* ─── Panel Module ─── */
export function createDecisionLedger({ root }) {
    const state = {
        user: null,
        investigationId: null,
        projectId: null,
        scope: null,
        data: { decisions: [], findings: [], tasks: [], claims: [], synthesis: null },
        unsubscribers: [],
        connection: buildConnectionState(),
        connectionMode: "idle",
        filter: "all",
        offline: false,
        loading: false
    };

    /* DOM references for status bar (set once during construction) */
    const statusDot = root?.closest(".view-pane")?.querySelector("#ledger-status-dot");
    const statusText = root?.closest(".view-pane")?.querySelector("#ledger-status-text");
    const scopeChip = root?.closest(".view-pane")?.querySelector("#ledger-scope");
    const entryCount = root?.closest(".view-pane")?.querySelector("#ledger-entry-count");
    const filterBar = root?.closest(".view-pane")?.querySelector("#ledger-filter-bar");

    function updateScopeChip() {
        if (!scopeChip) return;
        if (state.scope === "project") {
            scopeChip.textContent = "Project scope — ingestion";
            scopeChip.classList.add("is-project");
            scopeChip.classList.remove("is-investigation");
        } else if (state.scope === "investigation") {
            scopeChip.textContent = "Investigation scope — reasoning";
            scopeChip.classList.add("is-investigation");
            scopeChip.classList.remove("is-project");
        } else {
            scopeChip.textContent = "";
            scopeChip.classList.remove("is-project", "is-investigation");
        }
    }

    function updateStatusBar() {
        if (!statusDot || !statusText) return;

        if (state.offline) {
            statusDot.className = "ledger-status-dot is-offline";
            statusText.textContent = "Offline";
            updateScopeChip();
            return;
        }

        const overall = computeOverallConnection(state.connection);
        state.connectionMode = overall;
        const ui = CONNECTION_UI[overall] || CONNECTION_UI.idle;
        statusDot.className = `ledger-status-dot ${ui.dotClass}`;
        statusText.textContent = ui.label;
        updateScopeChip();
    }

    function updateEntryCount(count) {
        if (entryCount) entryCount.textContent = count !== undefined ? `${count} entries` : "";
    }

    function setActiveFilter(key) {
        state.filter = key;
        /* Update filter button active states */
        if (filterBar) {
            for (const btn of filterBar.querySelectorAll(".ledger-filter-btn")) {
                btn.classList.toggle("is-active", btn.dataset.filter === key);
                btn.setAttribute("aria-pressed", btn.dataset.filter === key ? "true" : "false");
            }
        }
        render();
    }

    function stopStreams() {
        while (state.unsubscribers.length) {
            const unsub = state.unsubscribers.pop();
            try { unsub(); } catch (_) { /* best effort */ }
        }
        for (const name of STREAM_NAMES) state.connection[name] = "idle";
    }

    function render() {
        if (!root) return;
        root.replaceChildren();

        if (state.offline) {
            root.append(renderOffline());
            updateEntryCount();
            updateStatusBar();
            return;
        }

        if (!state.user) {
            root.append(renderNoInvestigation());
            updateEntryCount();
            updateStatusBar();
            return;
        }

        if (!state.scope) {
            root.append(renderNoInvestigation());
            updateEntryCount();
            updateStatusBar();
            return;
        }

        if (state.loading) {
            root.append(renderLoading());
            updateEntryCount();
            updateStatusBar();
            return;
        }

        /* Check for permission failure (all streams errored or no data at all with an error) */
        const hasError = Object.values(state.connection).some((v) => v === "error");
        const hasLive = Object.values(state.connection).some((v) => v === "live");
        if (hasError && !hasLive) {
            root.append(renderPermissionFailure());
            updateEntryCount();
            updateStatusBar();
            return;
        }

        const allEntries = normalizeAllEntries(state.data);
        const filteredEntries = filterByEventType(allEntries, state.filter);

        /* Update filter counts in the bar */
        if (filterBar) {
            const counts = { all: allEntries.length, decision: 0, action: 0, escalation: 0 };
            for (const e of allEntries) {
                if (counts[e.eventType] !== undefined) counts[e.eventType]++;
            }
            for (const btn of filterBar.querySelectorAll(".ledger-filter-btn")) {
                const key = btn.dataset.filter;
                const countEl = btn.querySelector(".ledger-filter-count");
                if (countEl && counts[key] !== undefined) countEl.textContent = String(counts[key]);
            }
        }

        if (allEntries.length === 0) {
            root.append(renderEmpty());
            updateEntryCount(0);
            updateStatusBar();
            return;
        }

        if (filteredEntries.length === 0) {
            root.append(renderFilteredEmpty(state.filter));
            updateEntryCount(0);
            updateStatusBar();
            return;
        }

        const list = el("div", "ledger-scroll");
        list.setAttribute("role", "feed");
        list.setAttribute("aria-label", "Agent decision entries");
        for (const entry of filteredEntries) {
            list.append(renderEntry(entry));
        }
        root.append(list);

        updateEntryCount(filteredEntries.length);
        updateStatusBar();
    }

    function subscribe(investigationId) {
        stopStreams();
        state.scope = "investigation";
        state.investigationId = investigationId;
        state.projectId = null;
        state.data = { decisions: [], findings: [], tasks: [], claims: [], synthesis: null };
        state.loading = true;

        /* Reset connection states */
        state.connection = buildConnectionState();
        state.connection.decisions = "connecting";
        state.connection.tasks = "connecting";
        state.connection.claims = "connecting";
        state.connection.synthesis = "connecting";

        /* Online/offline detection */
        function onOffline() { state.offline = true; render(); }
        function onOnline() { state.offline = false; render(); }
        window.addEventListener("offline", onOffline);
        window.addEventListener("online", onOnline);

        render();

        const STREAMS = [
            { name: "decisions", limit: 50 },
            { name: "tasks", limit: 50 },
            { name: "claims", limit: 50 }
        ];

        let loaded = 0;
        const totalStreams = STREAMS.length + 1; /* +1 for synthesis */

        function onLoadComplete() {
            loaded++;
            if (loaded >= totalStreams) {
                state.loading = false;
                render();
            }
        }

        for (const stream of STREAMS) {
            let streamLoaded = false;
            const markStreamLoaded = () => {
                if (streamLoaded) return;
                streamLoaded = true;
                onLoadComplete();
            };
            try {
                const unsub = onSnapshot(
                    query(
                        collection(db, "investigations", investigationId, stream.name),
                        orderBy("createdAt", "desc"),
                        limit(stream.limit)
                    ),
                    (snapshot) => {
                        state.data[stream.name] = snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
                        state.connection[stream.name] = "live";
                        markStreamLoaded();
                        render();
                    },
                    (error) => {
                        state.connection[stream.name] = "error";
                        state.data[stream.name] = [];
                        markStreamLoaded();
                        render();
                    }
                );
                state.unsubscribers.push(unsub);
            } catch (err) {
                state.connection[stream.name] = "error";
                state.data[stream.name] = [];
                markStreamLoaded();
                render();
            }
        }

        /* Subscribe to synthesis/latest */
        let synthesisLoaded = false;
        const markSynthesisLoaded = () => {
            if (synthesisLoaded) return;
            synthesisLoaded = true;
            onLoadComplete();
        };
        try {
            const synthUnsub = onSnapshot(
                doc(db, "investigations", investigationId, "synthesis", "latest"),
                (snapshot) => {
                    state.data.synthesis = snapshot.exists() ? { id: snapshot.id, ...snapshot.data() } : null;
                    state.connection.synthesis = "live";
                    markSynthesisLoaded();
                    render();
                },
                (error) => {
                    /* Synthesis permission failure is non-fatal */
                    state.data.synthesis = null;
                    state.connection.synthesis = "live"; /* treat as live with null data */
                    markSynthesisLoaded();
                    render();
                }
            );
            state.unsubscribers.push(synthUnsub);
        } catch (err) {
            state.connection.synthesis = "live";
            markSynthesisLoaded();
        }
    }

    /**
     * Subscribe to the project-scoped decision stream
     * (users/{uid}/projects/{projectId}/decisions).
     * Chronos and other ingestion-phase agents publish here.
     */
    function subscribeProject({ userId, projectId } = {}) {
        if (!userId || !projectId) return;
        stopStreams();
        state.scope = "project";
        state.userId = userId;
        state.projectId = projectId;
        state.investigationId = null;
        state.data = { decisions: [], findings: [], tasks: [], claims: [], synthesis: null };
        state.loading = true;

        state.connection = buildConnectionState();
        state.connection.decisions = "connecting";
        state.connection.tasks = "live";
        state.connection.claims = "live";
        state.connection.synthesis = "live";

        render();

        try {
            const unsub = onSnapshot(
                query(
                    collection(db, "users", userId, "projects", projectId, "decisions"),
                    orderBy("createdAt", "desc"),
                    limit(50)
                ),
                (snapshot) => {
                    state.data.decisions = snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
                    state.connection.decisions = "live";
                    state.loading = false;
                    render();
                },
                () => {
                    state.connection.decisions = "error";
                    state.data.decisions = [];
                    state.loading = false;
                    render();
                }
            );
            state.unsubscribers.push(unsub);
        } catch (err) {
            state.connection.decisions = "error";
            state.data.decisions = [];
            state.loading = false;
            render();
        }
    }

    function refresh() {
        if (state.scope === "project" && state.userId && state.projectId) {
            subscribeProject({ userId: state.userId, projectId: state.projectId });
        } else if (state.investigationId) {
            subscribe(state.investigationId);
        }
    }

    function setSession(user) {
        state.user = user;
        if (!user) {
            stopStreams();
            state.data = { decisions: [], findings: [], tasks: [], claims: [], synthesis: null };
            state.investigationId = null;
            state.projectId = null;
            state.userId = null;
            state.scope = null;
            state.filter = "all";
            state.offline = false;
            state.connection = buildConnectionState();
            state.connectionMode = "idle";
        }
        render();
    }

    function destroy() {
        stopStreams();
    }

    /* Wire up filter buttons */
    if (filterBar) {
        for (const btn of filterBar.querySelectorAll(".ledger-filter-btn")) {
            btn.addEventListener("click", () => {
                const key = btn.dataset.filter;
                if (key) setActiveFilter(key);
            });
        }
    }

    /* Online/offline detection for initial render */
    if (typeof navigator !== "undefined" && navigator.onConnected !== undefined) {
        /* Modern browsers — check connection */
    } else if (typeof navigator !== "undefined" && "onLine" in navigator) {
        state.offline = !navigator.onLine;
    }

    /* Initial render */
    render();

    return { setSession, subscribe, subscribeProject, refresh, destroy, setActiveFilter };
}
