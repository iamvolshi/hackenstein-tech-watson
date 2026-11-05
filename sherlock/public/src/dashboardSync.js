import { collection, doc, getDoc, getDocs, serverTimestamp, onSnapshot, query, where, orderBy, limit, writeBatch, updateDoc } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";
import { appConfig } from "./config.js";
import { db } from "./firebaseClient.js";
import { formatBytes, groupEventsByDate, readingTime, renderDashboardHeader, buildReconstructionSummary, buildReconstructionStats, buildChronosHourGrid, buildRecoveredSessionPlaceholder, buildEvidenceInspectorPlaceholder, getChronosTimestampInfo, getArtifactTimestamp, matchChronosTime, buildChronosArtifactCard, buildChronosFeedEmpty, buildEvidenceInspector, buildChronosFeedToggle, buildChronosSourceGroup, buildChronosEmptyState, buildChronosGridEmpty, buildChronosNotice, buildChronosSourceInspector, buildChronosCandidateSessionGroup, buildChronosCandidateSessionInspector, buildChronosDistStrip, renderRecoveryBrief, renderStatusTicker, buildAgentTerminal, buildAgentThoughtEntry, buildOpsMetrics, buildChambersWorkspace } from "./ui.js";
import { subscribeToArtifacts } from "./artifactStore.js";
import { initConsoleLayout } from "./consoleLayout.js";
import { initChronosOperationOverlay } from "./chronosOperationOverlay.js";
import { escapeHtml, formatTime, shortId, toMillis } from "./dashboard/shared.js";
import { buildStudyEvents } from "./studyModel.js";
import { specialistIdentity } from "./specialistIdentity.js";
import { getCaseStatusPresentation, getLatestMeaningfulActivity, formatRelativeTime } from "./workspacePresentationModel.js";
import { AGENT_COLORS, AGENT_NAMES, TELEMETRY_MESSAGES, TELEMETRY_TO_AGENT } from "./dashboard/telemetry.js";
import { buildCard, buildSummaryCard } from "./dashboard/cards.js";
import { buildChronologyTree, renderTemporalTreeNode } from "./dashboard/trees.js";
import { mountInvestigationDrawer } from "./investigationDrawer.js";
import { createChronographState, resolveRange, computeBuckets, formatDateRange, formatBucketDate, parseUrlRange, setUrlRange, buildTooltipData, RANGE_PRESETS } from "./chronographRangeModel.js";
import { navigateToDefaultWorkspace } from "./navigation.js";
import { switchToWorkspace, switchToTab } from "./navigation.js";
import { watsonExportPanelState, watsonExportGeneratedLabel, watsonExportHistory } from "./watsonExportPanelModel.js";
import { saveWatsonPdf } from "./watsonPdfExport.js";
import { CHECKOUT_RETURN_KEY } from "./checkoutReturnModel.js";

const WORKSPACE_RESET_STEPS = [
    "Removing evidence",
    "Removing investigations",
    "Removing specialist telemetry",
    "Removing Chronos summaries",
    "Resetting Case"
];

const state = {
    user: null,
    projectId: null,
    tierInfo: null,
    jobs: [],
    sources: [],
    scanResults: [],
    timelineEvents: [],
    temporalSummaries: [],
    chronologyBuckets: [],
    unsubscribers: [],
    dashboardPaneEl: null,
    vaultPaneEl: null,
    timelinePaneEl: null,
    configPaneEl: null,
    chronosRecoveryPaneEl: null,
    addConsoleLog: null,
    dashboardHostEl: null,
    activeUploads: [],
    recoveryRunning: false,
    recoveryResult: null,
    selectedDayKey: null,
    selectedHourKey: null,
    selectedArtifactId: null,
    selectedSourceId: null,
    selectedVaultArtifactId: null,
    vaultArtifactListScrollTop: 0,
    selectedCandidateSessionId: null,
    chronosFeedMode: "time",
    candidateSessions: [],
    sourceSignals: [],
    recoveryBrief: null,
    agentLogs: [],
    _agentThoughtCount: 0,
    _synthesisInjected: false,
    _synthesisUnsub: null,
    _investigationDrawer: null,
    activeCaseId: localStorage.getItem("sherlock.activeCaseId") || null,
    activeCaseName: localStorage.getItem("sherlock.activeCaseName") || null,
    artifacts: [],
    artifactTotals: {
      artifacts: 0,
      conversations: 0,
      messages: 0,
      characters: 0
    },
evidenceFilter: localStorage.getItem("sherlock.evidenceFilter") || "primary",
vaultSearchText: "",
_vaultSearchDebounce: null,
activeSourceId: null,
sourceArtifactCounts: {},
vaultSort: (() => { try { const saved = JSON.parse(localStorage.getItem("sherlock.vaultSort") || "null"); return saved && saved.key ? { key: saved.key, dir: saved.dir === "asc" ? "asc" : "desc" } : { key: "date", dir: "desc" }; } catch (_) { return { key: "date", dir: "desc" }; } })(),
exportsSelection: new Set(),
exportsSort: (() => { try { const saved = JSON.parse(localStorage.getItem("sherlock.exportsSort") || "null"); return saved && saved.key ? { key: saved.key, dir: saved.dir === "asc" ? "asc" : "desc" } : { key: "date", dir: "desc" }; } catch (_) { return { key: "date", dir: "desc" }; } })(),
exportsSearchText: "",
_exportsSearchDebounce: null,
evidenceSelection: new Set(),
evidenceSelectionAnchor: null,
watsonEvidenceScope: [],
_workspaceResetUnsub: null,
};

let workspaceResetOverlay = null;

function getWorkspaceResetOverlay() {
    if (!workspaceResetOverlay) {
        workspaceResetOverlay = initChronosOperationOverlay();
    }
    return workspaceResetOverlay;
}

function formatSafeMetric(value) {
    if (typeof value === "number" && Number.isFinite(value)) return value.toLocaleString();
    if (value === null || value === undefined) return "\u2014";
    return String(value);
}

function getTimelineArtifactsForSummary() {
    if (!state.artifacts || state.artifacts.length === 0) return [];
    if (state.evidenceFilter === "all") return state.artifacts;
    return state.artifacts.filter((artifact) => (artifact.evidenceClass || "primary") === state.evidenceFilter);
}

function getLegacyOnlyScanResults() {
    const canonicalSourceIds = new Set((state.artifacts || []).map((artifact) => artifact.sourceId).filter(Boolean));
    return (state.scanResults || []).filter((docSnap) => {
        const data = docSnap.data();
        return !canonicalSourceIds.has(data.sourceId || docSnap.id);
    });
}

function getArtifactFirstEvidence() {
    return [...(state.artifacts || []), ...getLegacyOnlyScanResults()];
}

function getCanonicalProjectSummary() {
    const useArtifacts = state.artifacts && state.artifacts.length > 0;
    const timelineArtifacts = getTimelineArtifactsForSummary();
    const legacyOnlyScans = getLegacyOnlyScanResults();
    const artifactCount = timelineArtifacts.length;
    const brief = state.recoveryBrief || {};

    if (useArtifacts) {
        const artifactRecords = (state.artifactTotals?.artifacts || artifactCount) + legacyOnlyScans.length;
        return {
            hasData: artifactCount > 0 || artifactRecords > 0 || state.timelineEvents.length > 0,
            useArtifacts,
            timelineArtifacts,
            summary: {
                filesProcessed: state.artifactTotals?.conversations || artifactCount,
                timelineEvents: state.timelineEvents.length || artifactRecords,
                chronologyBuckets: state.chronologyBuckets.length,
                recoveredSessions: brief.totalSessions ?? null,
                unresolvedFragments: brief.unresolvedFragments ?? null,
                unresolvedFragmentsLabel: "Untimestamped Artifacts",
                confidence: brief.confidenceScore ?? null,
                confidenceLabel: brief.confidenceScore != null ? `${brief.confidenceScore}%` : "Pending materialization",
                artifactRecords,
                artifactMessages: state.artifactTotals?.messages || timelineArtifacts.reduce((sum, artifact) => sum + (artifact.messageCount || 0), 0),
                artifactCharacters: state.artifactTotals?.characters || timelineArtifacts.reduce((sum, artifact) => sum + (artifact.charCount || 0), 0)
            }
        };
    }

    const fileCount = state.scanResults.length;
    const eventCount = state.timelineEvents.length;

    return {
        hasData: state.sources.length > 0 || fileCount > 0 || eventCount > 0,
        useArtifacts,
        timelineArtifacts: [],
        summary: {
            filesProcessed: fileCount,
            timelineEvents: eventCount,
            chronologyBuckets: state.chronologyBuckets.length,
            recoveredSessions: brief.totalSessions ?? null,
            unresolvedFragments: brief.unresolvedFragments ?? null,
            unresolvedFragmentsLabel: "Untimestamped Artifacts",
            confidence: brief.confidenceScore ?? null,
            confidenceLabel: brief.confidenceScore != null ? `${brief.confidenceScore}%` : "Pending materialization",
            artifactRecords: 0,
            artifactMessages: 0,
            artifactCharacters: 0
        }
    };
}

function tearDown() {
    state.unsubscribers.forEach((unsubscribe) => {
        try {
            unsubscribe();
        } catch {
            // ignore teardown noise
        }
    });
    state.unsubscribers = [];
    state.jobs = [];
    state.sources = [];
    state.scanResults = [];
    state.timelineEvents = [];
    state.temporalSummaries = [];
    state.chronologyBuckets = [];
    state.candidateSessions = [];
    state.sourceSignals = [];
    state.recoveryBrief = null;
    state.agentLogs = [];
    state.activeUploads = [];
    state.artifacts = [];
    state.artifactTotals = {
      artifacts: 0,
      conversations: 0,
      messages: 0,
      characters: 0
    };

    [state.dashboardHostEl, state.dashboardPaneEl].forEach((parent) => {
        if (!parent) return;
        const agentFeed = parent.querySelector("#agent-feed");
        if (agentFeed) agentFeed.innerHTML = "";
    });
    state.recoveryRunning = false;
    state.recoveryResult = null;
    state.selectedDayKey = null;
    state.selectedHourKey = null;
    state.selectedArtifactId = null;
    state.selectedSourceId = null;
    state.selectedVaultArtifactId = null;
    state.selectedCandidateSessionId = null;
    state.chronosFeedMode = "time";
    state.vaultSearchText = "";
    state.activeSourceId = null;
    state.sourceArtifactCounts = {};
    state._agentThoughtCount = 0;
    state._synthesisInjected = false;
    if (state._synthesisUnsub) {
        state._synthesisUnsub();
        state._synthesisUnsub = null;
    }
    if (state._investigationDrawer) {
        state._investigationDrawer.destroy();
        state._investigationDrawer = null;
    }
}

function clearActiveCaseSelection() {
    state.activeCaseId = null;
    state.activeCaseName = null;
    try {
        localStorage.removeItem("sherlock.activeCaseId");
        localStorage.removeItem("sherlock.activeCaseName");
    } catch (_) {}
}

function resetWorkspaceStateAfterDeletion() {
    tearDown();
    clearActiveCaseSelection();
    state.recoveryBrief = null;
    state.recoveryRunning = false;
    state.recoveryResult = null;
    state.selectedDayKey = null;
    state.selectedHourKey = null;
    state.selectedArtifactId = null;
    state.selectedSourceId = null;
    state.selectedVaultArtifactId = null;
    state.selectedCandidateSessionId = null;
    state.chronosFeedMode = "time";
    state.vaultSearchText = "";
    state.activeSourceId = null;
    state.sourceArtifactCounts = {};
    state.agentLogs = [];
    state._agentThoughtCount = 0;
    state.activeUploads = [];
    state.artifacts = [];
    state.artifactTotals = {
        artifacts: 0,
        conversations: 0,
        messages: 0,
        characters: 0
    };
    state.projectId = appConfig.projectId;
    state.activeCaseId = null;
    state.activeCaseName = null;
    try {
        sessionStorage.removeItem("sherlock.dismissedIngestions");
    } catch (_) {}
    mountDashboardHeader();
    window.dispatchEvent(new CustomEvent("sherlock:workspace-reset", {
        detail: { reason: "workspace-reset" }
    }));
    navigateToDefaultWorkspace();
    renderAll();
}

const TIER_LABEL_MAP = { admin: "ADMIN", premium: "PREMIUM", free: "FREE" };

function mountDashboardHeader() {
    const titleEl = document.getElementById("workspace-title");
    if (titleEl) {
        const t = state.tierInfo?.tier || "free";
        const cap = state.tierInfo?.maxPreviewItems ?? 999999;
        const label = TIER_LABEL_MAP[t] || t.toUpperCase();
        titleEl.textContent = state.activeCaseName || "Project Sherlock Live";

        const badge = document.getElementById("tier-badge");
        if (badge) {
            badge.textContent = `${label} | ${cap.toLocaleString()} preview items`;
            badge.classList.remove("hidden");
        }
    }
}

function defaultCaseName() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `Case ${y}-${m}-${day}`;
}

function updateCaseHeader(name) {
    const el = document.getElementById("workspace-title");
    if (el) el.textContent = name;
}

function persistActiveCase(caseId, caseName) {
    state.activeCaseId = caseId;
    state.activeCaseName = caseName;
    try {
        localStorage.setItem("sherlock.activeCaseId", caseId);
        localStorage.setItem("sherlock.activeCaseName", caseName);
    } catch (_) {}
    updateCaseHeader(caseName);
}

async function restoreActiveCase() {
    if (!state.user) return;
    try {
        if (!state.activeCaseId) {
            const cases = await getDocs(collection(db, "users", state.user.uid, "cases"));
            const candidates = cases.docs
                .map((caseSnapshot) => ({ id: caseSnapshot.id, ...caseSnapshot.data() }))
                .filter((candidate) => candidate.owner === state.user.uid && candidate.status !== "deleted")
                .sort((left, right) => {
                    const rightUpdated = toMillis(right.updatedAt || right.createdAt) || 0;
                    const leftUpdated = toMillis(left.updatedAt || left.createdAt) || 0;
                    return rightUpdated - leftUpdated || left.id.localeCompare(right.id);
                });
            const fallback = candidates[0];
            if (!fallback) return;
            state.projectId = fallback.projectId || appConfig.projectId;
            persistActiveCase(fallback.id, fallback.name || "Untitled Investigation");
        }
        const snap = await getDoc(doc(db, "users", state.user.uid, "cases", state.activeCaseId));
        if (snap.exists()) {
            const data = snap.data();
            const name = data.name || "Untitled Investigation";
            state.projectId = data.projectId || appConfig.projectId;
            persistActiveCase(state.activeCaseId, name);
        } else {
            state.activeCaseId = null;
            state.activeCaseName = null;
            try {
                localStorage.removeItem("sherlock.activeCaseId");
                localStorage.removeItem("sherlock.activeCaseName");
            } catch (_) {}
        }
    } catch (_) {}
}

async function createCase(name) {
    if (!state.user) return null;
    const trimmed = (name || "").trim();
    const caseName = trimmed || defaultCaseName();
    const caseRef = doc(collection(db, "users", state.user.uid, "cases"));
    const projectId = caseRef.id;
    const projectRef = doc(db, "users", state.user.uid, "projects", projectId);
    try {
        const batch = writeBatch(db);
        batch.set(caseRef, {
            name: caseName,
            createdAt: serverTimestamp(),
            updatedAt: serverTimestamp(),
            owner: state.user.uid,
            status: "active",
            projectId,
            schemaVersion: 1
        });
        batch.set(projectRef, {
            ownerId: state.user.uid,
            caseId: caseRef.id,
            projectId,
            createdAt: serverTimestamp(),
            updatedAt: serverTimestamp(),
            status: "active",
            schemaVersion: 1
        });
        await batch.commit();
        state.projectId = projectId;
        persistActiveCase(caseRef.id, caseName);
        subscribeToData();
        state.addConsoleLog?.("CASE", "CREATED", `Case "${caseName}" opened.`, "cyan");
        return { id: caseRef.id, name: caseName, projectId };
    } catch (err) {
        state.addConsoleLog?.("CASE", "FAULT", `Failed to create case: ${err.message}`, "rose");
        return null;
    }
}

function ensureDashboardHost() {
    if (!state.dashboardPaneEl) return null;

    if (state.dashboardHostEl && state.dashboardHostEl.isConnected) return state.dashboardHostEl;

    const host = document.createElement("section");
    host.id = "dashboard-live-status";
    host.className = "mission-workspace-content";

    host.insertAdjacentHTML("afterbegin", `
        <div id="investigation-banner-root" class="hidden"></div>
        <div id="case-workspace" class="case-workspace">
            <div class="mc-summary" id="mc-summary">
                <div class="mc-summary-header">
                    <span class="mc-summary-title" id="mc-case-name">No case selected</span>
                    <span class="mc-summary-status" id="mc-case-status"></span>
                </div>
                <div class="mc-summary-metrics" id="mc-summary-metrics"></div>
            </div>
            <div class="mc-chronograph" id="mc-chronograph">
                <div class="mc-chronograph-header">
                    <span class="mc-chronograph-title">Chronograph</span>
                    <button class="mc-chronograph-expand" id="mc-chronograph-expand" title="Open Tempus Explorer"><i class="fa-solid fa-expand"></i></button>
                </div>
                <div class="mc-chronograph-timeline" id="mc-chronograph-timeline"></div>
            </div>
            <div class="mc-body">
                <div class="mc-main">
                    <div class="mc-investigation" id="mc-investigation">
                        <div class="mc-panel-header">
                            <span class="mc-panel-title">Active Investigation</span>
                        </div>
                        <div class="mc-panel-body" id="mc-investigation-body"></div>
                    </div>
                    <div class="mc-feed" id="mc-feed">
                        <div class="mc-panel-header">
                            <span class="mc-panel-title">Investigation Feed</span>
                        </div>
                        <div class="mc-panel-body" id="mc-feed-body"></div>
                    </div>
                </div>
                <div class="mc-side">
                    <div class="mc-evidence" id="mc-evidence">
                        <div class="mc-panel-header">
                            <span class="mc-panel-title">Evidence Queue</span>
                            <button class="mc-panel-action" id="mc-evidence-viewall">View All</button>
                        </div>
                        <div class="mc-panel-body" id="mc-evidence-body"></div>
                    </div>
                </div>
            </div>
        </div>
        <div id="system-status-ticker" class="system-status-ticker"></div>
    `);

    const workspace = state.dashboardPaneEl.querySelector(".mission-workspace");
    if (workspace) {
        workspace.appendChild(host);
    } else {
        state.dashboardPaneEl.appendChild(host);
    }

    state.dashboardHostEl = host;
    return host;
}

function renderCaseWorkspace() {
    const host = state.dashboardHostEl || state.dashboardPaneEl;
    if (!host) return;

    const ws = host.querySelector("#case-workspace");
    if (!ws) return;

    const hasCase = Boolean(state.activeCaseName) && state.activeCaseName !== "Project Sherlock Live";
    ws.classList.toggle("is-active", hasCase);

    if (!hasCase) {
        renderEmptyWorkspace(host);
        return;
    }

    renderCaseSummary(host);
    renderChronographWidget(host);
    renderActiveInvestigation(host);
    renderEvidenceQueue(host);
    renderInvestigationFeed(host);
}

function renderEmptyWorkspace(host) {
    const summaryEl = host.querySelector("#mc-summary-metrics");
    if (summaryEl) summaryEl.replaceChildren();
    const caseName = host.querySelector("#mc-case-name");
    if (caseName) caseName.textContent = "No case selected";
    const caseStatus = host.querySelector("#mc-case-status");
    if (caseStatus) caseStatus.textContent = "";
    const storyEl = host.querySelector("#case-story");
    if (storyEl) storyEl.innerHTML = "";
    const chronEl = host.querySelector("#mc-chronograph-timeline");
    if (chronEl) chronEl.innerHTML = '<div class="mc-empty-muted">No timeline data</div>';
    const invBody = host.querySelector("#mc-investigation-body");
    if (invBody) invBody.innerHTML = '<div class="mc-empty-muted">Select a case to begin.</div>';
    const feedBody = host.querySelector("#mc-feed-body");
    if (feedBody) feedBody.innerHTML = '<div class="mc-empty-muted">No activity yet.</div>';
    const evBody = host.querySelector("#mc-evidence-body");
    if (evBody) evBody.innerHTML = '<div class="mc-empty-muted">No evidence added.</div>';
}

function renderCaseSummary(host) {
    const caseName = host.querySelector("#mc-case-name");
    if (caseName) caseName.textContent = state.activeCaseName || "Untitled Case";

    const caseStatus = host.querySelector("#mc-case-status");
    if (caseStatus) caseStatus.textContent = "";

    const metricsEl = host.querySelector("#mc-summary-metrics");
    if (metricsEl) metricsEl.replaceChildren();
}

function renderChronographWidget(host) {
    const timelineEl = host.querySelector("#mc-chronograph-timeline");
    const expandBtn = host.querySelector("#mc-chronograph-expand");
    if (!timelineEl) return;

    if (expandBtn) {
        expandBtn.onclick = () => {
            document.querySelector('[data-target="view-tempus"]')?.click();
        };
    }

    const allEvents = [];
    const artifacts = state.artifacts || [];
    artifacts.forEach((a) => {
        const ts = Date.parse(a.createdAt);
        if (ts) allEvents.push({ ts, type: "evidence", label: a.displayName || a.title || "Evidence", icon: "fa-file-lines", messages: a.messageCount || 0, themes: a.themes || [] });
    });
    (state.timelineEvents || []).forEach((docSnap) => {
        const data = docSnap.data();
        const ts = toMillis(data.occurredAt || data.timestampMarker);
        if (ts) allEvents.push({ ts, type: data.eventType || "event", label: data.title || "Event", icon: "fa-timeline", messages: 0, themes: data.themes || [] });
    });
    (state.jobs || []).forEach((docSnap) => {
        const data = docSnap.data();
        const ts = toMillis(data.updatedAt || data.createdAt);
        if (ts) {
            const status = String(data.status || "queued").toLowerCase();
            allEvents.push({ ts, type: "job", label: `${status}: ${data.fileInfo?.name || "Upload"}`, icon: status === "complete" ? "fa-check" : status === "failed" ? "fa-xmark" : "fa-spinner", messages: 0, themes: [] });
        }
    });

    allEvents.sort((a, b) => a.ts - b.ts);

    if (allEvents.length === 0) {
        timelineEl.innerHTML = '<div class="mc-empty-muted">No timeline data yet. Add evidence to see events.</div>';
        return;
    }

    if (!state._chronographRange) {
        state._chronographRange = createChronographState();
    }
    const chronoState = state._chronographRange;
    const earliestTs = allEvents[0].ts;
    const latestTs = allEvents[allEvents.length - 1].ts;

    const urlRange = parseUrlRange();
    if (urlRange && chronoState.preset === "all") {
        chronoState.preset = "custom";
        chronoState.customFrom = urlRange.from;
        chronoState.customTo = urlRange.to;
    }

    const range = resolveRange(chronoState, earliestTs, latestTs);
    chronoState.effectiveFrom = range.from;
    chronoState.effectiveTo = range.to;

    const durationMs = (range.to || Date.now()) - (range.from || earliestTs);
    const buckets = computeBuckets(allEvents, range.from, range.to);

    let html = '<div class="mc-chronograph-controls">';
    for (const preset of RANGE_PRESETS) {
        const active = chronoState.preset === preset.id ? " active" : "";
        html += `<button class="mc-chronograph-preset${active}" data-chrono-preset="${preset.id}">${escapeHtml(preset.shortLabel)}</button>`;
    }
    html += '</div>';

    if (chronoState.preset === "custom") {
        const fromDate = range.from ? new Date(range.from).toISOString().split("T")[0] : "";
        const toDate = range.to ? new Date(range.to).toISOString().split("T")[0] : "";
        html += `<div class="mc-chronograph-custom-range">`;
        html += `<label class="mc-chronograph-date-label">From: <input type="date" class="mc-chronograph-date-input" data-chrono-date="from" value="${fromDate}"></label>`;
        html += `<label class="mc-chronograph-date-label">To: <input type="date" class="mc-chronograph-date-input" data-chrono-date="to" value="${toDate}"></label>`;
        html += `<button class="mc-chronograph-apply-btn" data-chrono-apply>Apply</button>`;
        html += `</div>`;
    }

    html += `<div class="mc-chronograph-range-label">${escapeHtml(formatDateRange(range.from, range.to))}</div>`;

    html += '<div class="mc-chronograph-track-wrapper">';
    html += '<div class="mc-chronograph-track">';
    const trackStart = earliestTs;
    const trackEnd = Date.now();
    const trackDuration = Math.max(trackEnd - trackStart, 1);

    for (let i = 0; i < buckets.length; i++) {
        const bucket = buckets[i];
        const hasEvents = bucket.length > 0;
        const classes = ["mc-chronograph-dot"];
        if (hasEvents) {
            classes.push("has-events");
            const types = new Set(bucket.map(e => e.type));
            if (types.has("evidence")) classes.push("type-evidence");
            else if (types.has("job")) classes.push("type-job");
            else classes.push("type-event");
        }
        const tooltipData = buildTooltipData(buckets, i);
        const tooltipHtml = tooltipData ? buildTooltipHtml(tooltipData) : "";
        html += `<span class="${classes.join(" ")}" data-chrono-bucket="${i}"${tooltipHtml ? ` data-tooltip="${escapeHtml(JSON.stringify(tooltipData))}"` : ""}></span>`;
    }
    html += '</div>';

    html += `<div class="mc-chronograph-labels"><span>${escapeHtml(formatBucketDate(range.from, durationMs))}</span><span>${escapeHtml(formatBucketDate(range.to, durationMs))}</span></div>`;
    html += '</div>';

    html += '<div class="mc-chronograph-tooltip" id="mc-chronograph-tooltip" style="display:none"></div>';

    timelineEl.innerHTML = html;

    attachChronographInteractions(timelineEl, chronoState, allEvents, earliestTs, latestTs);
}

function buildTooltipHtml(data) {
    if (!data) return "";
    const dateStr = data.date ? new Date(data.date).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
    let themesHtml = "";
    if (data.themes.length > 0) {
        themesHtml = `<div class="mc-tooltip-themes">${data.themes.map((t) => `<span class="mc-tooltip-theme">${escapeHtml(t)}</span>`).join("")}${data.extraThemes > 0 ? `<span class="mc-tooltip-more">and ${data.extraThemes} more</span>` : ""}</div>`;
    }
    return `${dateStr}: ${data.evidenceCount} evidence, ${data.messageCount} messages${themesHtml ? " | " + data.themes.join(", ") : ""}`;
}

function attachChronographInteractions(timelineEl, chronoState, allEvents, earliestTs, latestTs) {
    const track = timelineEl.querySelector(".mc-chronograph-track");
    const tooltipEl = timelineEl.querySelector("#mc-chronograph-tooltip");
    if (!track) return;

    timelineEl.querySelectorAll("[data-chrono-preset]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const presetId = btn.dataset.chronoPreset;
            chronoState.preset = presetId;
            if (presetId === "custom") {
                const range = resolveRange(chronoState, earliestTs, latestTs);
                chronoState.customFrom = range.from;
                chronoState.customTo = range.to;
            } else {
                chronoState.customFrom = null;
                chronoState.customTo = null;
            }
            setUrlRange(chronoState.customFrom, chronoState.customTo);
            renderChronographWidget(state.dashboardHostEl);
        });
    });

    const applyBtn = timelineEl.querySelector("[data-chrono-apply]");
    if (applyBtn) {
        applyBtn.addEventListener("click", () => {
            const fromInput = timelineEl.querySelector("[data-chrono-date='from']");
            const toInput = timelineEl.querySelector("[data-chrono-date='to']");
            if (fromInput && toInput) {
                const fromTs = Date.parse(fromInput.value);
                const toTs = Date.parse(toInput.value);
                if (!Number.isNaN(fromTs) && !Number.isNaN(toTs) && toTs > fromTs) {
                    chronoState.customFrom = Math.max(fromTs, earliestTs);
                    chronoState.customTo = Math.min(toTs, Date.now());
                    setUrlRange(chronoState.customFrom, chronoState.customTo);
                    renderChronographWidget(state.dashboardHostEl);
                }
            }
        });
    }

    let hoveredBucket = -1;
    track.addEventListener("pointermove", (e) => {
        const dot = e.target.closest("[data-chrono-bucket]");
        if (!dot) {
            if (hoveredBucket !== -1) {
                hoveredBucket = -1;
                if (tooltipEl) tooltipEl.style.display = "none";
            }
            return;
        }
        const idx = parseInt(dot.dataset.chronoBucket, 10);
        if (idx === hoveredBucket) return;
        hoveredBucket = idx;
        const data = buildTooltipData(computeBuckets(allEvents, chronoState.effectiveFrom, chronoState.effectiveTo), idx);
        if (!data || !tooltipEl) {
            if (tooltipEl) tooltipEl.style.display = "none";
            return;
        }
        const dateStr = data.date ? new Date(data.date).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
        let themesHtml = "";
        if (data.themes.length > 0) {
            themesHtml = `<div class="mc-tooltip-themes">${data.themes.map((t) => `<span class="mc-tooltip-theme">${escapeHtml(t)}</span>`).join("")}${data.extraThemes > 0 ? `<span class="mc-tooltip-more">and ${data.extraThemes} more</span>` : ""}</div>`;
        }
        tooltipEl.innerHTML = `
            <div class="mc-tooltip-date">${escapeHtml(dateStr)}</div>
            <div class="mc-tooltip-stats">${data.evidenceCount} evidence item${data.evidenceCount !== 1 ? "s" : ""} \u2022 ${data.messageCount.toLocaleString()} messages</div>
            ${themesHtml}
        `;
        const rect = dot.getBoundingClientRect();
        const containerRect = timelineEl.getBoundingClientRect();
        tooltipEl.style.display = "block";
        tooltipEl.style.left = `${rect.left - containerRect.left + rect.width / 2}px`;
        tooltipEl.style.top = `${rect.top - containerRect.top - 8}px`;
    });
    track.addEventListener("pointerleave", () => {
        hoveredBucket = -1;
        if (tooltipEl) tooltipEl.style.display = "none";
    });
}

function renderActiveInvestigation(host) {
    const body = host.querySelector("#mc-investigation-body");
    if (!body) return;

    const sherlockData = window.__sherlockCurrentData?.data;
    const inv = sherlockData?.investigation || null;

    if (!inv) {
        body.innerHTML = '<div class="mc-empty-state"><i class="fa-solid fa-magnifying-glass mc-empty-icon"></i><div class="mc-empty-title">No active investigation</div><div class="mc-empty-desc">Start a new investigation when you\'re ready.</div></div>';
        return;
    }

    const statusPres = getCaseStatusPresentation(inv);
    const specPres = getActiveSpecialistPresentation(inv);
    const confidence = inv.domainConfidence != null ? Math.round(inv.domainConfidence * 100) : null;

    let html = '<div class="mc-investigation-content">';

    html += `<div class="mc-inv-status"><span class="mc-inv-status-badge status-badge status-${statusPres.variant || "idle"}"><i class="fa-solid ${statusPres.icon || "fa-circle"}"></i> ${escapeHtml(statusPres.label)}</span></div>`;

    if (specPres) {
        html += `<div class="mc-inv-section"><div class="mc-inv-section-label">Specialist Active</div><div class="mc-inv-specialist"><span class="mc-inv-spec-dot" style="background:${specPres.identity.color || "var(--color-info)"}"></span><span class="mc-inv-spec-name">${escapeHtml(specPres.identity.displayName)}</span><span class="mc-inv-spec-role">${escapeHtml(specPres.identity.roleTitle)}</span></div><div class="mc-inv-task">${escapeHtml(specPres.task)}</div></div>`;
    }

    if (inv.currentQuestion) {
        html += `<div class="mc-inv-section"><div class="mc-inv-section-label">Current Question</div><div class="mc-inv-question">${escapeHtml(inv.currentQuestion)}</div></div>`;
    }

    if (confidence != null) {
        const barColor = confidence >= 70 ? "var(--color-verified)" : confidence >= 40 ? "var(--color-warning)" : "var(--color-contradiction)";
        html += `<div class="mc-inv-section"><div class="mc-inv-section-label">Progress</div><div class="mc-inv-progress"><div class="mc-inv-progress-bar"><div class="mc-inv-progress-fill" style="width:${confidence}%;background:${barColor}"></div></div><span class="mc-inv-progress-pct">${confidence}%</span></div></div>`;
    }

    if (inv.remainingWork != null) {
        html += `<div class="mc-inv-meta"><i class="fa-solid fa-list-check"></i> ${inv.remainingWork} tasks remaining</div>`;
    }

    html += '</div>';
    body.innerHTML = html;
}

function renderEvidenceQueue(host) {
    const body = host.querySelector("#mc-evidence-body");
    const viewAllBtn = host.querySelector("#mc-evidence-viewall");
    if (!body) return;

    if (viewAllBtn) {
        viewAllBtn.onclick = () => window.__sherlockActivateWorkspace?.("view-vaults");
    }

    const artifacts = state.artifacts || [];
    if (artifacts.length === 0) {
        body.innerHTML = '<div class="mc-empty-state"><i class="fa-solid fa-folder-open mc-empty-icon"></i><div class="mc-empty-title">No evidence added</div><div class="mc-empty-desc">Import conversations or files to begin an investigation.</div></div>';
        return;
    }

    const recent = [...artifacts]
        .sort((a, b) => (Date.parse(b.createdAt) || 0) - (Date.parse(a.createdAt) || 0))
        .slice(0, 6);

    let html = '<div class="mc-evidence-list">';
    recent.forEach((a) => {
        const time = formatRelativeTime(a.createdAt);
        const type = a.type || "document";
        const icon = type.includes("image") ? "fa-image" : type.includes("pdf") ? "fa-file-pdf" : "fa-file-lines";
        html += `<div class="mc-evidence-item"><i class="fa-solid ${icon} mc-evidence-icon"></i><div class="mc-evidence-info"><span class="mc-evidence-name">${escapeHtml(a.displayName || a.title || "Untitled")}</span><span class="mc-evidence-meta">${escapeHtml(type)} · ${escapeHtml(time)}</span></div></div>`;
    });
    html += '</div>';
    body.innerHTML = html;
}

function renderInvestigationFeed(host) {
    const body = host.querySelector("#mc-feed-body");
    if (!body) return;

    const sherlockData = window.__sherlockCurrentData?.data;
    const inv = sherlockData?.investigation || null;
    const events = sherlockData ? buildStudyEvents(sherlockData) : [];

    if (events.length === 0) {
        body.innerHTML = '<div class="mc-empty-state"><i class="fa-solid fa-stream mc-empty-icon"></i><div class="mc-empty-title">No activity yet</div><div class="mc-empty-desc">Events will appear here as the investigation progresses.</div></div>';
        return;
    }

    const sorted = [...events].sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0)).slice(0, 20);
    let html = '<div class="mc-feed-list">';
    sorted.forEach((evt) => {
        const time = formatRelativeTime(evt.timestamp);
        const statusClass = evt.status ? `mc-feed-status-${evt.status}` : "";
        html += `<div class="mc-feed-item"><span class="mc-feed-time">${escapeHtml(time)}</span><div class="mc-feed-content"><span class="mc-feed-title">${escapeHtml(evt.title)}</span>${evt.specialist ? `<span class="mc-feed-specialist">${escapeHtml(evt.specialist)}</span>` : ""}</div><span class="mc-feed-badge ${statusClass}">${escapeHtml(evt.status || "")}</span></div>`;
    });
    html += '</div>';
    body.innerHTML = html;
}

function scansBySourceId() {
    return new Map(state.scanResults.map((docSnap) => {
        const data = docSnap.data();
        return [data.sourceId || docSnap.id, docSnap];
    }));
}

function jobsBySourceId() {
    return new Map(state.jobs.map((docSnap) => {
        const data = docSnap.data();
        return [data.sourceId || docSnap.id, docSnap];
    }));
}

function normalizeJob(docSnap) {
    const data = docSnap.data();
    const status = String(data.status || "queued").toLowerCase();
    const tone = status === "failed" ? "rose" : status === "processing" ? "amber" : status === "complete" ? "emerald" : "cyan";
    const fileInfo = data.fileInfo || {};
    const fileName = fileInfo.name || data.fileName || `Job ${shortId(docSnap.id)}`;
    const progressPercentage = Number(data.progressPercentage || 0);
    const errorMessage = data.error?.message || data.error?.code || null;
    const startedAt = data.startedAt || data.updatedAt || data.createdAt;
    const completedAt = data.completedAt || data.updatedAt || data.createdAt;

    return {
        sortAt: toMillis(data.updatedAt || data.createdAt),
        timeLabel: formatTime(data.updatedAt || data.createdAt),
        title: fileName,
        progressPercentage,
        errorMessage,
        detail: status === "failed"
            ? `Upload failed for ${fileName}. ${errorMessage || "No error message recorded."}`
            : status === "processing"
                ? `Source ${data.sourceId || "unknown"} is processing at ${Math.round(progressPercentage)}%.`
                : status === "complete"
                    ? `Source ${data.sourceId || "unknown"} completed successfully.`
                    : `Source ${data.sourceId || "unknown"} is queued for processing.`,
        kindLabel: "JOB",
        label: "JOB",
        tone,
        status,
        icon: status === "failed" ? "fa-triangle-exclamation" : status === "processing" ? "fa-spinner" : "fa-clipboard-list",
        progressPercentage,
        meta: [
            `Job ${shortId(docSnap.id)}`,
            data.sourceId ? `Source ${shortId(data.sourceId)}` : "No source link",
            `File ${fileInfo.mimeType || "unknown"} / ${formatBytes(fileInfo.size || 0)}`,
            `Created ${formatTime(data.createdAt)}`,
            status === "processing" ? `Started ${formatTime(startedAt)}` : null,
            status === "complete" ? `Completed ${formatTime(completedAt)}` : null,
            status === "failed" && errorMessage ? `Error ${errorMessage}` : null
        ].filter(Boolean)
    };
}

function normalizeSource(docSnap, scanDoc) {
    const data = docSnap.data();
    const scanData = scanDoc && typeof scanDoc.data === "function" ? scanDoc.data() : (scanDoc || null);
    const tone = scanData ? "emerald" : "cyan";

    return {
        id: docSnap.id,
        linked: Boolean(scanData),
        sortAt: toMillis(data.uploadedAt),
        timeLabel: formatTime(data.uploadedAt),
        title: data.fileName || `Source ${shortId(docSnap.id)}`,
        detail: scanData?.rawMetadata ? `Scan payload landed for ${data.fileName || docSnap.id}.` : `Uploaded to ${data.storagePath}.`,
        kindLabel: scanData ? "SCAN" : "SOURCE",
        label: scanData ? "SCAN" : "SRC",
        tone,
        status: scanData ? "complete" : "uploaded",
        icon: scanData ? "fa-magnifying-glass-chart" : "fa-folder-open",
        meta: [
            data.mimeType || "unknown mime",
            data.storagePath || "no storage path",
            scanData ? `Processed ${formatTime(scanData.processedAt)}` : "Awaiting worker"
        ]
    };
}

function normalizeScanResult(docSnap) {
    const data = docSnap.data();
    const raw = data.rawMetadata || {};
    return {
        sortAt: toMillis(data.processedAt),
        timeLabel: formatTime(data.processedAt),
        title: raw.title || `Scan result ${shortId(docSnap.id)}`,
        detail: raw.summary || "Worker-simulated extraction payload",
        kindLabel: "SCAN RESULT",
        label: "SCAN",
        tone: "emerald",
        status: "complete",
        icon: "fa-magnifying-glass-chart",
        meta: [
            data.sourceId ? `Source ${shortId(data.sourceId)}` : "No source link",
            data.jobId ? `Job ${shortId(data.jobId)}` : "No job link",
            `Processed ${formatTime(data.processedAt)}`
        ]
    };
}

function normalizeTimelineEvent(docSnap) {
    const data = docSnap.data();
    const artifactIds = Array.isArray(data.artifactIds) ? data.artifactIds : [];
    const evidenceIds = Array.isArray(data.evidenceIds) ? data.evidenceIds : [];
    const confidenceState = data.confidenceState || null;
    return {
        sortAt: toMillis(data.occurredAt || data.timestampMarker),
        timeLabel: formatTime(data.occurredAt || data.timestampMarker),
        title: data.title || "Timeline event",
        detail: data.detail || "Timeline event captured.",
        kindLabel: data.eventType ? data.eventType.replace(/_/g, " ").toUpperCase() : "EVENT",
        label: confidenceState ? confidenceState.toUpperCase() : "EVENT",
        tone: confidenceState === "confirmed" ? "emerald" : confidenceState === "inferred" ? "purple" : "slate",
        status: confidenceState || "logged",
        icon: "fa-timeline",
        meta: [
            data.project ? `Project ${data.project}` : null,
            data.eventType ? `Type ${data.eventType.replace(/_/g, " ")}` : null,
            confidenceState ? `Evidence state ${confidenceState}` : null,
            evidenceIds.length ? `${evidenceIds.length} supporting evidence item(s)` : null,
            (data.sourceIds?.[0] || data.sourceId) ? `Source ${shortId(data.sourceIds?.[0] || data.sourceId)}` : "No source link",
            `Event ${shortId(docSnap.id)}`
        ].filter(Boolean),
        actionArtifactId: artifactIds[0] || evidenceIds[0] || null,
        actionLabel: "Open supporting evidence"
    };
}

function normalizeArtifactTimeline(artifact) {
    const sortAt = Date.parse(artifact.createdAt) || Date.now();
    return {
        sortAt,
        timeLabel: formatTime(artifact.createdAt),
        title: artifact.title || `Artifact ${shortId(artifact.id)}`,
        detail: artifact.preview || "Artifact conversation record",
        kindLabel: "ARTIFACT",
        label: "ART",
        tone: "emerald",
        status: "complete",
        icon: "fa-file-lines",
        meta: [
            artifact.type || "unknown",
            artifact.sourceFileName ? shortId(artifact.sourceFileName).slice(0, 12) : "No source",
            artifact.messageCount ? `${artifact.messageCount} messages` : null
        ].filter(Boolean)
    };
}

function normalizeTemporalSummary(docSnap) {
    const data = docSnap.data();
    const eventCount = data.eventCount || 0;
    const wordCount = data.wordCount || 0;
    return {
        id: docSnap.id,
        tier: data.tier,
        dateKey: data.dateKey,
        eventCount,
        wordCount,
        readingTimeLabel: readingTime(wordCount),
        summaries: Array.isArray(data.summaries) ? data.summaries : []
    };
}

const MONTH_RANK = {"January":0,"February":1,"March":2,"April":3,"May":4,"June":5,"July":6,"August":7,"September":8,"October":9,"November":10,"December":11};
const DAY_RANK = {"Monday":0,"Tuesday":1,"Wednesday":2,"Thursday":3,"Friday":4,"Saturday":5,"Sunday":6};

function normalizeChronologyBucket(docSnap) {
  const data = docSnap.data();
  const id = docSnap.id;
  const parts = id.split("_");
  const artifactIds = Array.isArray(data.artifactIds) ? data.artifactIds : [];
  return {
    id,
    year: parts[0],
    month: parts[1] || "",
    week: parts[2] || "",
    day: parts[3] || "",
    hour: parts[4] || "",
    artifactIds,
    artifactCount: artifactIds.length,
    sourceCount: data.sourceCount || 0,
    totalWords: data.totalWords || 0,
    totalLines: data.totalLines || 0,
    readingTimeLabel: readingTime(data.totalWords || 0)
  };
}

function normalizeEvidenceTimeline(record) {
    return typeof record?.data === "function"
        ? normalizeScanResult(record)
        : normalizeArtifactTimeline(record);
}

function renderDashboard() {
    const host = ensureDashboardHost();
    if (!host) return;

    let ticker = host.querySelector("#system-status-ticker");
    if (ticker) {
        ticker.innerHTML = renderStatusTicker(state.activeUploads || []);
    } else {
        host.insertAdjacentHTML("afterbegin",
            `<div id="system-status-ticker" class="system-status-ticker">${renderStatusTicker(state.activeUploads || [])}</div>`
        );
    }

    // Trigger dashboard enhancer (case cards, etc.)
    window.__sherlockEnhanceDashboard?.();
}

function computeSourceStatus(source, activeSourceId) {
    if (activeSourceId && source.id === activeSourceId) return "ACTIVE";
    if (source.linked) return "SUPERSEDED";
    return "UPLOADED";
}

function renderVault() {
    if (!state.vaultPaneEl) return;

    const useArtifacts = state.artifacts && state.artifacts.length > 0;
    const artifactCount = state.artifacts?.length ?? 0;

    // Capture artifact list scroll position before DOM rebuild
    const oldList = state.vaultPaneEl.querySelector("[data-vault-artifact-list]");
    if (oldList) {
        state.vaultArtifactListScrollTop = oldList.scrollTop;
    }

    // Build a single sorted copy with guaranteed stable vaultKey for selection identity
    const allArtifactsSorted = useArtifacts
        ? state.artifacts
            .map((artifact, index) => {
                const vaultKey = artifact.id || artifact.artifactId || artifact.conversationId || `${artifact.sourceId || "source"}:${artifact.conversationIndex ?? index}`;
                return { ...artifact, id: vaultKey, vaultKey };
            })
            .sort((a, b) => (Date.parse(b.createdAt) || 0) - (Date.parse(a.createdAt) || 0))
        : [];

    // Warn if any vaultKeys are duplicated
    if (allArtifactsSorted.length) {
        const keys = allArtifactsSorted.map((a) => a.vaultKey);
        const unique = new Set(keys);
        if (unique.size !== keys.length) {
            const dups = keys.filter((k, i) => keys.indexOf(k) !== i);
            console.warn("[Chambers] duplicate vaultKeys", { total: keys.length, unique: unique.size, duplicates: [...new Set(dups)] });
        }
    }

    // Apply evidence class filter
    let sortedArtifacts = state.evidenceFilter === "all"
        ? allArtifactsSorted
        : allArtifactsSorted.filter((a) => (a.evidenceClass || "primary") === state.evidenceFilter);

    // Apply text search filter (matches displayName, originalFileName, title, fileName)
    const searchText = (state.vaultSearchText || "").trim().toLowerCase();
    if (searchText) {
        sortedArtifacts = sortedArtifacts.filter((a) => {
            const displayName = (a.displayName || "").toLowerCase();
            const originalFileName = (a.originalFileName || "").toLowerCase();
            const title = (a.title || "").toLowerCase();
            const fileName = (a.fileName || "").toLowerCase();
            const name = (a.name || "").toLowerCase();
            const conversationId = (a.conversationId || "").toLowerCase();
            return displayName.includes(searchText) ||
                   originalFileName.includes(searchText) ||
                   title.includes(searchText) ||
                   fileName.includes(searchText) ||
                   name.includes(searchText) ||
                   conversationId.includes(searchText);
        });
    }

    const selectedVaultArtifact = useArtifacts && state.selectedVaultArtifactId
        ? sortedArtifacts.find((a) => a.vaultKey === state.selectedVaultArtifactId) || null
        : null;

    const scans = scansBySourceId();

    // Enrich source data with artifact counts
    const sourceArtifactCounts = {};
    for (const a of state.artifacts) {
        const sid = a.sourceId || "__unknown__";
        sourceArtifactCounts[sid] = (sourceArtifactCounts[sid] || 0) + 1;
    }
    state.sourceArtifactCounts = sourceArtifactCounts;

    const rawSources = state.sources
        .map((docSnap) => normalizeSource(docSnap, scans.get(docSnap.id) || null))
        .sort((left, right) => right.sortAt - left.sortAt);

    // If active source was deleted, reset to null
    if (state.activeSourceId && !rawSources.find(s => s.id === state.activeSourceId)) {
        state.activeSourceId = null;
    }

    const sources = rawSources.map(s => ({
        ...s,
        artifactCount: sourceArtifactCounts[s.id] || 0,
        sourceStatus: computeSourceStatus(s, state.activeSourceId),
    }));

    // Apply active source filter to artifacts (null = All Sources mode)
    const filteredArtifacts = state.activeSourceId
        ? sortedArtifacts.filter(a => a.sourceId === state.activeSourceId)
        : sortedArtifacts;

    const componentState = { ...state, sources };

    state.vaultPaneEl.innerHTML = buildChambersWorkspace(filteredArtifacts, sources, componentState, state.scanResults);

    // Wire vault artifact row clicks
    state.vaultPaneEl.addEventListener("click", handleVaultArtifactClick);

    // Suppress native text selection when Shift+clicking artifact rows for range selection
    if (state.vaultPaneEl._vaultMousedownHandler) {
        state.vaultPaneEl.removeEventListener("mousedown", state.vaultPaneEl._vaultMousedownHandler);
    }
    state.vaultPaneEl._vaultMousedownHandler = function (e) {
        if (e.shiftKey && e.target.closest("[data-vault-artifact-id]")) {
            e.preventDefault();
        }
    };
    state.vaultPaneEl.addEventListener("mousedown", state.vaultPaneEl._vaultMousedownHandler);

    // Wire vault search input
    const searchInput = state.vaultPaneEl.querySelector("[data-chambers-search]");
    if (searchInput) {
        if (searchInput._vaultSearchHandler) {
            searchInput.removeEventListener("input", searchInput._vaultSearchHandler);
        }
        searchInput._vaultSearchHandler = function (e) {
            if (state._vaultSearchDebounce) clearTimeout(state._vaultSearchDebounce);
            const value = e.target.value;
            const caretStart = e.target.selectionStart;
            const caretEnd = e.target.selectionEnd;
            state._vaultSearchDebounce = setTimeout(() => {
                state.vaultSearchText = value;
                state.selectedVaultArtifactId = null;
                renderVault();
                requestAnimationFrame(() => {
                    const input = document.querySelector("[data-chambers-search]");
                    if (input) {
                        input.focus({ preventScroll: true });
                        const pos = Math.min(caretStart ?? input.value.length, input.value.length);
                        const end = Math.min(caretEnd ?? input.value.length, input.value.length);
                        input.setSelectionRange(pos, end);
                    }
                });
            }, 200);
        };
        searchInput.addEventListener("input", searchInput._vaultSearchHandler);
    }

    // Wire source filter select
    const sourceSelect = state.vaultPaneEl.querySelector("[data-evidence-source]");
    if (sourceSelect) {
        if (sourceSelect._vaultSourceHandler) {
            sourceSelect.removeEventListener("change", sourceSelect._vaultSourceHandler);
        }
        sourceSelect._vaultSourceHandler = function (e) {
            const val = e.target.value;
            state.activeSourceId = val || null;
            state.selectedVaultArtifactId = null;
            renderVault();
        };
        sourceSelect.addEventListener("change", sourceSelect._vaultSourceHandler);
    }

    // Restore artifact list scroll position
    if (state.vaultArtifactListScrollTop > 0) {
        const newList = state.vaultPaneEl.querySelector("[data-vault-artifact-list]");
        if (newList) {
            newList.scrollTop = state.vaultArtifactListScrollTop;
        }
    }
}

function renderTimeline() {
    if (!state.timelinePaneEl) return;

    const projectSummary = getCanonicalProjectSummary();
    const { useArtifacts, timelineArtifacts, summary } = projectSummary;
    const artifactConvCount = summary.filesProcessed;

    const legacyOnlyScans = getLegacyOnlyScanResults();
    const timelineRecords = [
        ...state.timelineEvents.map(normalizeTimelineEvent),
        ...timelineArtifacts.map(normalizeArtifactTimeline),
        ...legacyOnlyScans.map(normalizeScanResult),
        ...state.jobs.map(normalizeJob)
    ].sort((left, right) => right.sortAt - left.sortAt);

    const feedSource = useArtifacts ? [...timelineArtifacts, ...legacyOnlyScans] : state.scanResults;

    const gridEntries = feedSource.length
        ? feedSource.map(normalizeEvidenceTimeline).sort((left, right) => right.sortAt - left.sortAt).slice(0, 3)
        : [];

    function renderEventRow(record) {
        const certainty = record.status || "logged";
        const certaintyLabel = (certainty.charAt(0).toUpperCase() + certainty.slice(1)).replace(/_/g, " ");
        const meta = record.meta || [];
        const projectItem = meta.find((m) => m.startsWith("Project"));
        const sourceItem = meta.find((m) => m.startsWith("Source") || m.startsWith("No source"));
        return `
            <div class="chronograph-event">
                <div class="chronograph-event-time">${escapeHtml(record.timeLabel || "-")}</div>
                <div class="chronograph-event-rail">
                    <span class="chronograph-event-dot chronograph-event-dot--${escapeHtml(certainty)}"></span>
                </div>
                <div class="chronograph-event-content">
                    <div class="chronograph-event-header">
                        <span class="chronograph-event-title">${escapeHtml(record.title)}</span>
                        <span class="chronograph-event-certainty chronograph-event-certainty--${escapeHtml(certainty)}">${escapeHtml(certaintyLabel)}</span>
                    </div>
                    <p class="chronograph-event-detail">${escapeHtml(record.detail)}</p>
                    <div class="chronograph-event-meta">
                        ${projectItem ? `<span class="chronograph-meta-tag">${escapeHtml(projectItem)}</span>` : ""}
                        ${sourceItem ? `<span class="chronograph-meta-tag chronograph-meta-tag--source">${escapeHtml(sourceItem)}</span>` : ""}
                        ${record.actionArtifactId ? `
                            <button type="button" class="chronograph-evidence-link" data-open-evidence-id="${escapeHtml(record.actionArtifactId)}">
                                <i class="fa-solid fa-file-lines"></i> ${escapeHtml(record.actionLabel || "Open evidence")}
                            </button>
                        ` : ""}
                    </div>
                </div>
            </div>`;
    }

    let html = `<div class="chronograph-view">`;

    // Toolbar
    html += `
        <div class="chronograph-toolbar">
            <div class="chronograph-toolbar-left">
                <h2 class="chronograph-title">Chronograph</h2>
                <span class="chronograph-count">${timelineRecords.length.toLocaleString()} event${timelineRecords.length !== 1 ? "s" : ""}</span>
            </div>
            <button id="refresh-timeline-btn" class="chronograph-sync-btn" type="button"><i class="fa-solid fa-rotate"></i> Sync Index</button>
        </div>`;

    // Recovery brief
    if (useArtifacts) {
        html += `
            <div class="chronograph-brief">
                <i class="fa-solid fa-check-double chronograph-brief-icon"></i>
                <div><span class="chronograph-brief-title">Workspace Recovered</span><span class="chronograph-brief-sub">${artifactConvCount} recovered conversation artifacts indexed.</span></div>
            </div>`;
    }

    // Recon summary
    html += `<div class="chronograph-metrics">${buildReconstructionSummary(summary)}</div>`;

    if (!useArtifacts) {
        html += `<div class="chronograph-brief">${renderRecoveryBrief({
            jobs: state.jobs, sources: state.sources, scanResults: state.scanResults,
            timelineEvents: state.timelineEvents, chronologyBuckets: state.chronologyBuckets,
            recoveryBrief: state.recoveryBrief
        })}</div>`;
    }

    // Latest extracted records section
    if (gridEntries.length) {
        html += `
            <div class="chronograph-records">
                <div class="chronograph-records-header">
                    <span class="chronograph-records-label">${useArtifacts ? "Latest Artifact Records" : "Latest Scan Results"}</span>
                    <span class="chronograph-records-count">${feedSource.length.toLocaleString()} total</span>
                </div>
                <div class="chronograph-records-grid">
                    ${gridEntries.map(renderEventRow).join("")}
                </div>
            </div>`;
    }

    // Timeline feed
    if (timelineRecords.length) {
        html += `<div class="chronograph-timeline">`;
        const groups = groupEventsByDate(timelineRecords);
        for (const group of groups) {
            html += `
                <div class="chronograph-group">
                    <div class="chronograph-group-header">
                        <span class="chronograph-group-line"></span>
                        <span class="chronograph-group-label">${escapeHtml(group.label)}</span>
                        <span class="chronograph-group-count">${group.events.length}</span>
                    </div>
                    ${group.events.map(renderEventRow).join("")}
                </div>`;
        }
        html += `</div>`;
    } else {
        html += `
            <div class="chronograph-empty">
                <i class="fa-solid fa-timeline"></i>
                <div>
                    <h4>No timeline events</h4>
                    <p>Upload a file to generate timeline events and scan results for this case.</p>
                </div>
            </div>`;
    }

    html += `</div>`;
    state.timelinePaneEl.innerHTML = html;

    const refreshButton = state.timelinePaneEl.querySelector("#refresh-timeline-btn");
    if (refreshButton) {
        refreshButton.addEventListener("click", () => {
            if (!state.user) return;
            state.addConsoleLog?.("TIMELINE", "REFRESH", "Resyncing project timeline.", "slate");
            subscribeToData();
        });
    }
}

async function runRecovery() {
    if (state.recoveryRunning) return;
    state.recoveryRunning = true;
    state.recoveryResult = null;
    renderAll();
    try {
        const { getFunctions, httpsCallable } = await import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js");
        const functionsInstance = getFunctions();
        const triggerRecoveryCallable = httpsCallable(functionsInstance, "triggerRecovery");

        const result = await triggerRecoveryCallable({ projectId: appConfig.projectId });
        const data = result.data;

        state.recoveryResult = { ok: true, data };
        state.addConsoleLog?.("RECOVERY", "COMPLETE", `Recovered ${data.recoveredCount || 0} job(s).`, "emerald");
    } catch (err) {
        state.recoveryResult = { ok: false, error: err.message };
        state.addConsoleLog?.("RECOVERY", "FAULT", err.message, "rose");
    } finally {
        state.recoveryRunning = false;
        renderAll();
    }
}

function renderConfig() {
    if (!state.configPaneEl) return;

    const latestJob = state.jobs
        .map(normalizeJob)
        .sort((left, right) => right.sortAt - left.sortAt)[0];
    const tier = state.tierInfo?.tier || "free";
    const previewCap = state.tierInfo?.maxPreviewItems || 10;

    state.configPaneEl.innerHTML = `
        <div class="space-y-4">
            <div>
                <h3 class="text-sm font-mono font-bold tracking-wide text-cyan-400 uppercase">Background Services Status</h3>
                <p class="text-xs text-slate-400 mt-0.5">${state.user ? `Live session, project, and backend status pulled from Firestore for ${escapeHtml(state.user.displayName || state.user.email || "this session")}` : "Live session, project, and backend status pulled from Firestore"}</p>
            </div>
            ${buildSummaryCard({
                kicker: "Case config",
                title: "Runtime and access map",
                copy: state.user
                    ? `Connected as ${state.user.displayName || state.user.email || "the current user"}. Case ${state.projectId || appConfig.projectId} is being populated from Firestore.`
                    : "Connect Google to load the live workspace and project configuration.",
                pillText: `${tier.toUpperCase()} / ${previewCap.toLocaleString()} preview`,
                metrics: [
                    { label: "Profile", value: state.user ? "Linked" : "Locked" },
                    { label: "Jobs", value: state.jobs.length.toLocaleString() },
                    { label: "Sources", value: state.sources.length.toLocaleString() },
                    { label: "Insights", value: state.timelineEvents.length.toLocaleString() }
                ]
            })}
            <div class="space-y-3">
                ${[
                    {
                        timeLabel: "Live",
                        title: state.user ? `Connected as ${state.user.displayName || state.user.email || "user"}` : "Google session disconnected",
                        detail: state.user
                            ? `UID ${state.user.uid}. Email ${state.user.email || "unknown"}.`
                            : "Sign in with Google to unlock the live workspace state.",
                        kindLabel: "AUTH",
                        label: tier.toUpperCase(),
                        tone: tier === "admin" ? "cyan" : tier === "premium" ? "emerald" : "slate",
                        status: state.user ? "complete" : "failed",
                        icon: state.user ? "fa-user-shield" : "fa-right-to-bracket",
                        meta: [
                            `Tier ${tier.toUpperCase()}`,
                            `Preview cap ${previewCap.toLocaleString()}`,
                            state.user ? "Profile heartbeat synced" : "No active session"
                        ]
                    },
                    {
                        timeLabel: "Live",
                        title: "Case scope",
                        detail: `Firestore case ${state.projectId || appConfig.projectId}. Sources, jobs, scanResults, and timelineEvents all live under users/{uid}/projects/{projectId}.`,
                        kindLabel: "PROJECT",
                        label: "SCHEMA",
                        tone: "cyan",
                        status: "processing",
                        icon: "fa-diagram-project",
                        meta: [
                            `Project ${state.projectId || appConfig.projectId}`,
                            `Jobs ${state.jobs.length.toLocaleString()}`,
                            `Sources ${state.sources.length.toLocaleString()}`
                        ]
                    },
                    {
                        timeLabel: "Live",
                        title: "Firebase runtime",
                        detail: "Hosting, Firestore, Storage, and the worker function are all wired to the real case tree.",
                        kindLabel: "FIREBASE",
                        label: "CONFIG",
                        tone: "emerald",
                        status: "complete",
                        icon: "fa-bolt",
                        meta: [
                            `Project ${appConfig.projectId}`,
                            "Real-time listeners active",
                            "Worker ready"
                        ]
                    },
                    {
                        timeLabel: "Live",
                        title: "Pipeline health",
                        detail: latestJob
                            ? latestJob.status === "failed"
                                ? `Latest job ${latestJob.title} failed with ${latestJob.errorMessage || "an unknown error"}.`
                                : latestJob.status === "processing"
                                    ? `Latest job ${latestJob.title} is processing at ${Math.round(latestJob.progressPercentage || 0)}%.`
                                    : `Latest job ${latestJob.title} is ${latestJob.status}.`
                            : "Upload a file to create a queued job and start the worker loop.",
                        kindLabel: "PIPELINE",
                        label: latestJob ? latestJob.status.toUpperCase() : "READY",
                        tone: latestJob ? (latestJob.status === "failed" ? "rose" : latestJob.status === "queued" ? "amber" : latestJob.status === "processing" ? "cyan" : "emerald") : "slate",
                        status: latestJob ? latestJob.status : "waiting",
                        icon: "fa-sitemap",
                        meta: [
                            `Queued ${state.jobs.filter((job) => String(job.data().status || "").toLowerCase() === "queued").length.toLocaleString()}`,
                            `Processing ${state.jobs.filter((job) => String(job.data().status || "").toLowerCase() === "processing").length.toLocaleString()}`,
                            `Complete ${state.jobs.filter((job) => String(job.data().status || "").toLowerCase() === "complete").length.toLocaleString()}`,
                            `Failed ${state.jobs.filter((job) => String(job.data().status || "").toLowerCase() === "failed").length.toLocaleString()}`,
                            latestJob ? `Progress ${Math.round(latestJob.progressPercentage || 0)}%` : null
                        ]
                    }
                ].map((record) => buildCard(record)).join("")}
            </div>
            <div class="bg-slate-900/30 border border-slate-800 p-4 rounded-xl flex items-center justify-between font-mono text-xs">
                <div class="flex items-center gap-3">
                    <span class="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
                    <span class="text-slate-300 font-bold">workerLoop</span>
                </div>
                <span class="bg-emerald-950 text-emerald-400 px-2 py-0.5 rounded text-[10px] border border-emerald-900/50">${state.jobs.some((job) => String(job.data().status || "").toLowerCase() === "queued") ? "PENDING" : "READY"}</span>
            </div>
            <div class="bg-slate-900/30 border border-slate-800 p-4 rounded-xl font-mono text-xs">
                <div class="flex items-center justify-between">
                    <div class="flex items-center gap-3">
                        <i class="fa-solid fa-rotate-left text-amber-400"></i>
                        <span class="text-slate-300 font-bold">JobRecoveryService</span>
                    </div>
                    ${state.recoveryRunning
                        ? `<span class="text-amber-400 text-[10px] animate-pulse">RUNNING...</span>`
                        : `<button id="trigger-recovery-btn" class="bg-slate-800 hover:bg-slate-700 text-slate-300 px-3 py-1 rounded border border-slate-700 transition-all text-[10px]">Recover Stuck Jobs</button>`
                    }
                </div>
                ${state.recoveryResult
                    ? state.recoveryResult.ok
                        ? `<div class="mt-2 text-emerald-400 text-[10px]">Recovered ${state.recoveryResult.data.recoveredCount} job(s). Status: ${state.recoveryResult.data.status}.</div>`
                        : `<div class="mt-2 text-rose-400 text-[10px]">Recovery failed: ${escapeHtml(state.recoveryResult.error)}</div>`
                    : `<div class="mt-2 text-slate-600 text-[10px]">Scheduled auto-recovery runs every 10 minutes via Cloud Scheduler.</div>`
                }
            </div>
        </div>
    `;

    const recoverBtn = state.configPaneEl.querySelector("#trigger-recovery-btn");
    if (recoverBtn) {
        recoverBtn.addEventListener("click", runRecovery);
    }
}

function findDayInTree(tree, dayKey) {
    for (const year of tree) {
        for (const month of year.branches || []) {
            for (const week of month.branches || []) {
                for (const day of week.branches || []) {
                    if (day.dateKey === dayKey) return day;
                }
            }
        }
    }
    return null;
}

function handleChronosDayClick(e) {
    const rail = state.chronosRecoveryPaneEl?.querySelector("#chronos-rail-content");
    if (!rail || !rail.contains(e.target)) return;
    const summary = e.target.closest("summary");
    if (!summary) return;
    const details = summary.closest("details");
    if (!details) return;
    const tier = details.dataset.tier;
    const key = details.dataset.key;
    if (tier === "day" && key) {
        state.selectedDayKey = key;
        state.selectedHourKey = null;
        state.selectedSourceId = null;
        state.selectedCandidateSessionId = null;
        renderChronosRecovery();
    }
}

function handleChronosHourClick(e) {
    const grid = state.chronosRecoveryPaneEl?.querySelector("#chronos-hour-grid");
    if (!grid || !grid.contains(e.target)) return;
    const bucket = e.target.closest(".chronos-hour-bucket");
    if (!bucket) return;
    const hour = bucket.dataset.hour;
    if (hour !== undefined) {
        state.selectedHourKey = state.selectedHourKey === hour ? null : hour;
        renderChronosRecovery();
    }
}

function handleChronosArtifactClick(e) {
    const card = e.target.closest(".chronos-session-card");
    if (!card) return;
    const id = card.dataset.artifactId;
    if (id !== undefined) {
        state.selectedArtifactId = state.selectedArtifactId === id ? null : id;
        state.selectedSourceId = null;
        state.selectedCandidateSessionId = null;
        renderChronosRecovery();
    }
}

function renderChronosRecovery() {
    if (!state.chronosRecoveryPaneEl) return;


    const summaryStrip = state.chronosRecoveryPaneEl.querySelector("#recon-summary-strip");
    const dayViewHeader = state.chronosRecoveryPaneEl.querySelector(".chronos-day-view .chronos-panel-header span");
    const hourGrid = state.chronosRecoveryPaneEl.querySelector("#chronos-hour-grid");
    const sessionList = state.chronosRecoveryPaneEl.querySelector("#chronos-session-list");
    const evidenceContent = state.chronosRecoveryPaneEl.querySelector("#chronos-evidence-content");
    const railContent = state.chronosRecoveryPaneEl.querySelector("#chronos-rail-content");

    // Canonical artifacts are authoritative; scan results fill only legacy-only sources.
    const useArtifacts = state.artifacts && state.artifacts.length > 0;
    const primarySource = getArtifactFirstEvidence();

    if (summaryStrip) {
        summaryStrip.innerHTML = buildReconstructionSummary(getCanonicalProjectSummary().summary);
    }

    if (dayViewHeader) {
        if (state.selectedDayKey) {
            const label = state.selectedDayKey.includes("-")
                ? new Date(state.selectedDayKey + "T00:00:00").toLocaleDateString([], { weekday: "short", year: "numeric", month: "short", day: "numeric" })
                : state.selectedDayKey;
            dayViewHeader.textContent = state.selectedHourKey
                ? `${label} · Hour ${state.selectedHourKey}`
                : `Selected Day: ${label}`;
        } else {
            dayViewHeader.textContent = "Selected Day";
        }
    }

    const tree = state.chronologyBuckets.length
        ? buildChronologyTree(state.chronologyBuckets.map(normalizeChronologyBucket))
        : [];

    let hourCounts = {};
    if (state.selectedDayKey) {
        const dayNode = findDayInTree(tree, state.selectedDayKey);
        if (dayNode && dayNode.branches) {
            for (const hour of dayNode.branches) {
                hourCounts[hour.dateKey] = hour.eventCount;
            }
        }
    }

    if (hourGrid) {
        if (!state.selectedDayKey) {
            hourGrid.innerHTML = buildChronosGridEmpty(false);
        } else {
            hourGrid.innerHTML = buildChronosHourGrid(hourCounts, state.selectedHourKey);
        }
    }

    const hourNote = state.chronosRecoveryPaneEl.querySelector("#chronos-hour-note");
    if (hourNote) {
        if (state.selectedDayKey && Object.keys(hourCounts).length === 0) {
            hourNote.innerHTML = buildChronosNotice("No hour-level activity found for this day.");
        } else {
            hourNote.innerHTML = "";
        }
    }

    const feedSubtitle = state.chronosRecoveryPaneEl.querySelector("#chronos-feed-subtitle");
    const dateLabel = state.selectedDayKey && state.selectedDayKey.includes("-")
        ? new Date(state.selectedDayKey + "T00:00:00").toLocaleDateString([], { weekday: "short", year: "numeric", month: "short", day: "numeric" })
        : state.selectedDayKey || "";

    let filteredArtifacts = [];
    let feedEmptyReason = "select_day";

    if (state.selectedDayKey) {
        filteredArtifacts = primarySource.filter((docSnap) => {
            const info = getChronosTimestampInfo(docSnap);
            return info !== null && matchChronosTime(info.timestampMs, state.selectedDayKey, state.selectedHourKey);
        });
        feedEmptyReason = "no_matches";

        if (feedSubtitle) {
            if (state.selectedHourKey) {
                feedSubtitle.textContent = `Showing artifacts from ${dateLabel} · ${state.selectedHourKey}:00–${state.selectedHourKey}:59`;
            } else {
                feedSubtitle.textContent = `Showing artifacts from ${dateLabel}`;
            }
        }
    } else {
        if (feedSubtitle) feedSubtitle.textContent = "";
    }

    const feedToggle = state.chronosRecoveryPaneEl.querySelector("#chronos-feed-toggle");
    if (feedToggle) {
        feedToggle.innerHTML = buildChronosFeedToggle(state.chronosFeedMode);
    }

    if (state.selectedArtifactId && !filteredArtifacts.some((d) => d.id === state.selectedArtifactId)) {
        state.selectedArtifactId = null;
    }

    const groups = {};
    const sourceMetaMap = {};

    if (state.selectedSourceId && state.chronosFeedMode === "source" && !filteredArtifacts.some((d) => {
        const data = typeof d.data === "function" ? d.data() : d;
        return (data.sourceId || "Unassigned Source") === state.selectedSourceId;
    })) {
        state.selectedSourceId = null;
    }
    if (state.chronosFeedMode === "source") {
        for (const docSnap of filteredArtifacts) {
            const data = typeof docSnap.data === "function" ? docSnap.data() : docSnap;
            const sourceId = data.sourceId || "Unassigned Source";
            if (!groups[sourceId]) groups[sourceId] = [];
            groups[sourceId].push(docSnap);
        }
        for (const src of state.sources) {
            const srcData = typeof src.data === "function" ? src.data() : src;
            sourceMetaMap[src.id] = srcData;
        }
    }

    const candidateClusters = [];
    if (state.chronosFeedMode === "sessions") {
        const sorted = filteredArtifacts.map((d) => ({ doc: d, ts: getArtifactTimestamp(d) })).filter((x) => x.ts !== null).sort((a, b) => a.ts - b.ts);
        let current = [];
        for (const item of sorted) {
            if (current.length === 0) {
                current.push(item);
            } else {
                const prev = current[current.length - 1];
                if (item.ts - prev.ts <= CANDIDATE_SESSION_GAP_MS) {
                    current.push(item);
                } else {
                    candidateClusters.push(current);
                    current = [item];
                }
            }
        }
        if (current.length > 0) candidateClusters.push(current);
        candidateClusters.forEach((c) => {
            c.id = `candidate-${state.selectedDayKey || "no-day"}-${c[0].ts}`;
        });
    }

    if (state.selectedCandidateSessionId && state.chronosFeedMode === "sessions" && !candidateClusters.some((c) => c.id === state.selectedCandidateSessionId)) {
        state.selectedCandidateSessionId = null;
    }

    if (sessionList) {
        if (filteredArtifacts.length === 0) {
            sessionList.innerHTML = buildChronosFeedEmpty(feedEmptyReason);
        } else if (state.chronosFeedMode === "sessions") {
            sessionList.innerHTML = candidateClusters.map((cluster) => {
                const startTime = cluster[0].ts;
                const endTime = cluster[cluster.length - 1].ts;
                const artifacts = cluster.map((x) => x.doc);
                const sourceIds = new Set();
                const authorityMix = { l1: 0, l2: 0, l3: 0, missing: 0 };
                const typeMix = { image: 0, pdf: 0, text: 0, json: 0, other: 0 };
                for (const d of artifacts) {
                    const info = getChronosTimestampInfo(d);
                    if (info && info.level === 1) authorityMix.l1++;
                    else if (info && info.level === 2) authorityMix.l2++;
                    else if (info && info.level === 3) authorityMix.l3++;
                    else authorityMix.missing++;
                    const dData = typeof d.data === "function" ? d.data() : d;
                    sourceIds.add(dData.sourceId || "Unassigned Source");
                    const mt = dData.rawMetadata?.mimeType || dData.mimeType || dData.fileType || dData.type || "";
                    if (/image/i.test(mt)) typeMix.image++;
                    else if (/pdf/i.test(mt)) typeMix.pdf++;
                    else if (/text|markdown/i.test(mt)) typeMix.text++;
                    else if (/json/i.test(mt)) typeMix.json++;
                    else typeMix.other++;
                }
                const total = authorityMix.l1 + authorityMix.l2 + authorityMix.l3 + authorityMix.missing;
                let qualityLabel = null;
                if (total > 0) {
                    const l1Pct = authorityMix.l1 / total;
                    const l3Pct = authorityMix.l3 / total;
                    const l1l2Pct = (authorityMix.l1 + authorityMix.l2) / total;
                    if (l1Pct >= 0.6) qualityLabel = "Strong chronology";
                    else if (l3Pct >= 0.5) qualityLabel = "Ingestion-based";
                    else if (l1l2Pct >= 0.5) qualityLabel = "Mixed chronology";
                    else qualityLabel = "Weak chronology";
                }
                const cardsHtml = cluster.map(({ doc }) => {
                    const ts = getArtifactTimestamp(doc);
                    return buildChronosArtifactCard(doc, ts, state.selectedArtifactId);
                }).join("");
                return buildChronosCandidateSessionGroup({ startTime, endTime, artifacts, cardsHtml, selectedArtifactId: state.selectedArtifactId, sourceCount: sourceIds.size, authorityMix, typeMix, qualityLabel, candidateId: cluster.id, selectedCandidateSessionId: state.selectedCandidateSessionId });
            }).join("");
        } else if (state.chronosFeedMode === "source") {
            sessionList.innerHTML = Object.entries(groups).map(([sourceId, artifacts]) => {
                const authorityMix = { l1: 0, l2: 0, l3: 0, missing: 0 };
                const typeMix = { image: 0, pdf: 0, text: 0, json: 0, other: 0 };
                const hourCounts = {};
                for (const d of artifacts) {
                    const info = getChronosTimestampInfo(d);
                    if (info && info.level === 1) authorityMix.l1++;
                    else if (info && info.level === 2) authorityMix.l2++;
                    else if (info && info.level === 3) authorityMix.l3++;
                    else authorityMix.missing++;
                    if (info && info.timestampMs) {
                        const date = new Date(info.timestampMs);
                        const y = date.getFullYear();
                        const m = String(date.getMonth() + 1).padStart(2, "0");
                        const day = String(date.getDate()).padStart(2, "0");
                        if (`${y}-${m}-${day}` === state.selectedDayKey) {
                            const h = String(date.getHours()).padStart(2, "0");
                            hourCounts[h] = (hourCounts[h] || 0) + 1;
                        }
                    }
                    const dData = typeof d.data === "function" ? d.data() : d;
                    const mt = dData.rawMetadata?.mimeType || dData.mimeType || dData.fileType || dData.type || "";
                    if (/image/i.test(mt)) typeMix.image++;
                    else if (/pdf/i.test(mt)) typeMix.pdf++;
                    else if (/text|markdown/i.test(mt)) typeMix.text++;
                    else if (/json/i.test(mt)) typeMix.json++;
                    else typeMix.other++;
                }
                const distStrip = buildChronosDistStrip(hourCounts, state.selectedHourKey);
                const total = authorityMix.l1 + authorityMix.l2 + authorityMix.l3 + authorityMix.missing;
                let qualityLabel = null, qualityClass = null;
                if (total > 0) {
                    const l1Pct = authorityMix.l1 / total;
                    const l3Pct = authorityMix.l3 / total;
                    const l1l2Pct = (authorityMix.l1 + authorityMix.l2) / total;
                    if (l1Pct >= 0.6) { qualityLabel = "Strong chronology"; qualityClass = "strong"; }
                    else if (l3Pct >= 0.5) { qualityLabel = "Ingestion-based"; qualityClass = "ingestion"; }
                    else if (l1l2Pct >= 0.5) { qualityLabel = "Mixed chronology"; qualityClass = "mixed"; }
                    else { qualityLabel = "Weak chronology"; qualityClass = "weak"; }
                } else {
                    qualityLabel = "Weak chronology"; qualityClass = "weak";
                }
                const hourKeys = Object.keys(hourCounts).filter((h) => hourCounts[h] > 0).map(Number).sort((a, b) => a - b);
                let timeSpan = null;
                if (hourKeys.length === 0) {
                    timeSpan = "No timestamped span";
                } else if (hourKeys.length === 1) {
                    const h = String(hourKeys[0]).padStart(2, "0");
                    timeSpan = `Active span: ${h}:00 only`;
                } else {
                    const first = String(hourKeys[0]).padStart(2, "0");
                    const last = String(hourKeys[hourKeys.length - 1]).padStart(2, "0");
                    timeSpan = `Active span: ${first}:00–${last}:59`;
                }
                const cardsHtml = artifacts.map((d) => {
                    const ts = getArtifactTimestamp(d);
                    return buildChronosArtifactCard(d, ts, state.selectedArtifactId);
                }).join("");
                return buildChronosSourceGroup({ sourceId, cardsHtml, count: artifacts.length, sourceMeta: sourceMetaMap[sourceId] || null, authorityMix, typeMix, distStrip, qualityLabel, qualityClass, timeSpan, selectedSourceId: state.selectedSourceId });
            }).join("");
        } else {
            sessionList.innerHTML = filteredArtifacts.map((docSnap) => {
                const ts = getArtifactTimestamp(docSnap);
                return buildChronosArtifactCard(docSnap, ts, state.selectedArtifactId);
            }).join("");
        }
    }

    if (evidenceContent) {
        if (state.selectedArtifactId) {
            const selectedDoc = primarySource.find((d) => d.id === state.selectedArtifactId);
            if (selectedDoc) {
                evidenceContent.innerHTML = buildEvidenceInspector(selectedDoc);
            } else {
                evidenceContent.innerHTML = buildEvidenceInspectorPlaceholder();
            }
        } else if (state.selectedSourceId && state.chronosFeedMode === "source") {
            const srcId = state.selectedSourceId;
            const srcArtifacts = groups && groups[srcId] ? groups[srcId] : [];
            const srcMeta = sourceMetaMap && sourceMetaMap[srcId] ? sourceMetaMap[srcId] : null;
            const srcAuthorityMix = { l1: 0, l2: 0, l3: 0, missing: 0 };
            const srcTypeMix = { image: 0, pdf: 0, text: 0, json: 0, other: 0 };
            for (const d of srcArtifacts) {
                const info = getChronosTimestampInfo(d);
                if (info && info.level === 1) srcAuthorityMix.l1++;
                else if (info && info.level === 2) srcAuthorityMix.l2++;
                else if (info && info.level === 3) srcAuthorityMix.l3++;
                else srcAuthorityMix.missing++;
                const dData = typeof d.data === "function" ? d.data() : d;
                const mt = dData.rawMetadata?.mimeType || dData.mimeType || dData.fileType || dData.type || "";
                if (/image/i.test(mt)) srcTypeMix.image++;
                else if (/pdf/i.test(mt)) srcTypeMix.pdf++;
                else if (/text|markdown/i.test(mt)) srcTypeMix.text++;
                else if (/json/i.test(mt)) srcTypeMix.json++;
                else srcTypeMix.other++;
            }
            const total = srcAuthorityMix.l1 + srcAuthorityMix.l2 + srcAuthorityMix.l3 + srcAuthorityMix.missing;
            let qLabel = null;
            if (total > 0) {
                const l1Pct = srcAuthorityMix.l1 / total;
                const l3Pct = srcAuthorityMix.l3 / total;
                const l1l2Pct = (srcAuthorityMix.l1 + srcAuthorityMix.l2) / total;
                if (l1Pct >= 0.6) qLabel = "Strong chronology";
                else if (l3Pct >= 0.5) qLabel = "Ingestion-based";
                else if (l1l2Pct >= 0.5) qLabel = "Mixed chronology";
                else qLabel = "Weak chronology";
            } else {
                qLabel = "Weak chronology";
            }
            const hourKeys = Object.keys(srcArtifacts.reduce((acc, d) => {
                const info = getChronosTimestampInfo(d);
                if (info && info.timestampMs) {
                    const date = new Date(info.timestampMs);
                    const h = String(date.getHours()).padStart(2, "0");
                    acc[h] = (acc[h] || 0) + 1;
                }
                return acc;
            }, {})).filter((h) => true).map(Number).sort((a, b) => a - b);
            let tSpan = null;
            if (hourKeys.length === 0) tSpan = "No timestamped span";
            else if (hourKeys.length === 1) tSpan = `Active span: ${String(hourKeys[0]).padStart(2, "0")}:00 only`;
            else tSpan = `Active span: ${String(hourKeys[0]).padStart(2, "0")}:00–${String(hourKeys[hourKeys.length - 1]).padStart(2, "0")}:59`;
            evidenceContent.innerHTML = buildChronosSourceInspector({ sourceId: srcId, sourceMeta: srcMeta, authorityMix: srcAuthorityMix, typeMix: srcTypeMix, qualityLabel: qLabel, timeSpan: tSpan, artifactCount: srcArtifacts.length, artifacts: srcArtifacts, selectedHourKey: state.selectedHourKey });
        } else if (state.selectedCandidateSessionId && state.chronosFeedMode === "sessions") {
            const cluster = candidateClusters.find((c) => c.id === state.selectedCandidateSessionId);
            if (cluster) {
                const artifacts = cluster.map((x) => x.doc);
                const sourceIds = new Set();
                const caMix = { l1: 0, l2: 0, l3: 0, missing: 0 };
                const ctMix = { image: 0, pdf: 0, text: 0, json: 0, other: 0 };
                for (const d of artifacts) {
                    const info = getChronosTimestampInfo(d);
                    if (info && info.level === 1) caMix.l1++;
                    else if (info && info.level === 2) caMix.l2++;
                    else if (info && info.level === 3) caMix.l3++;
                    else caMix.missing++;
                    const dData = typeof d.data === "function" ? d.data() : d;
                    sourceIds.add(dData.sourceId || "Unassigned Source");
                    const mt = dData.rawMetadata?.mimeType || dData.mimeType || dData.fileType || dData.type || "";
                    if (/image/i.test(mt)) ctMix.image++;
                    else if (/pdf/i.test(mt)) ctMix.pdf++;
                    else if (/text|markdown/i.test(mt)) ctMix.text++;
                    else if (/json/i.test(mt)) ctMix.json++;
                    else ctMix.other++;
                }
                const total = caMix.l1 + caMix.l2 + caMix.l3 + caMix.missing;
                let qLabel = null;
                if (total > 0) {
                    const l1Pct = caMix.l1 / total;
                    const l3Pct = caMix.l3 / total;
                    const l1l2Pct = (caMix.l1 + caMix.l2) / total;
                    if (l1Pct >= 0.6) qLabel = "Strong chronology";
                    else if (l3Pct >= 0.5) qLabel = "Ingestion-based";
                    else if (l1l2Pct >= 0.5) qLabel = "Mixed chronology";
                    else qLabel = "Weak chronology";
                }
                const startTime = cluster[0].ts;
                const endTime = cluster[cluster.length - 1].ts;
                evidenceContent.innerHTML = buildChronosCandidateSessionInspector({ startTime, endTime, artifacts, authorityMix: caMix, typeMix: ctMix, sourceCount: sourceIds.size, qualityLabel: qLabel, selectedHourKey: state.selectedHourKey });
            } else {
                evidenceContent.innerHTML = buildEvidenceInspectorPlaceholder();
            }
        } else {
            evidenceContent.innerHTML = buildEvidenceInspectorPlaceholder();
        }
    }

    if (railContent) {
        if (tree.length > 0) {
            railContent.innerHTML = tree.map((n) => renderTemporalTreeNode(n, state.selectedDayKey)).join("");
        } else {
            railContent.innerHTML = buildChronosEmptyState("No Chronos timeline yet", "Run an ingestion job to build the year, month, week, day, and hour structure.", "Awaiting ingestion data", "fa-timeline");
        }
    }

    if (!state._chronosBound) {
        state._chronosBound = true;
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosDayClick);
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosHourClick);
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosArtifactClick);
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosSourceClick);
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosCandidateClick);
        state.chronosRecoveryPaneEl.addEventListener("click", handleChronosFeedModeToggle);
    }
}

function handleChronosSourceClick(e) {
    const header = e.target.closest(".chronos-source-header");
    if (!header) return;
    const group = header.closest(".chronos-source-group");
    if (!group) return;
    const srcId = group.dataset.sourceId;
    if (srcId !== undefined) {
        state.selectedSourceId = state.selectedSourceId === srcId ? null : srcId;
        state.selectedArtifactId = null;
        state.selectedCandidateSessionId = null;
        renderChronosRecovery();
    }
}

function handleChronosCandidateClick(e) {
    const header = e.target.closest(".chronos-candidate-header");
    if (!header) return;
    const group = header.closest(".chronos-candidate-group");
    if (!group) return;
    const id = group.dataset.candidateId;
    if (id !== undefined) {
        state.selectedCandidateSessionId = state.selectedCandidateSessionId === id ? null : id;
        state.selectedArtifactId = null;
        state.selectedSourceId = null;
        renderChronosRecovery();
    }
}

const CANDIDATE_SESSION_GAP_MS = 45 * 60 * 1000;

function handleChronosFeedModeToggle(e) {
    const btn = e.target.closest(".chronos-toggle-btn");
    if (!btn) return;
    const mode = btn.dataset.feedMode;
    if (mode === "time" || mode === "source" || mode === "sessions") {
        state.chronosFeedMode = mode;
        if (mode === "time") state.selectedSourceId = null;
        if (mode !== "sessions") state.selectedCandidateSessionId = null;
        renderChronosRecovery();
    }
}

function handleVaultArtifactClick(e) {
    const sortHeader = e.target.closest("[data-vault-sort]");
    if (sortHeader) {
        const key = sortHeader.dataset.vaultSort;
        if (!key) return;
        const current = state.vaultSort || { key: "date", dir: "desc" };
        const nextDir = current.key === key ? (current.dir === "asc" ? "desc" : "asc") : (key === "date" ? "desc" : "asc");
        state.vaultSort = { key, dir: nextDir };
        try { localStorage.setItem("sherlock.vaultSort", JSON.stringify(state.vaultSort)); } catch (_) {}
        renderVault();
        return;
    }

    const filterBtn = e.target.closest("[data-evidence-class]");
    if (filterBtn) {
        const ec = filterBtn.dataset.evidenceClass;
        if (ec && ["primary", "secondary", "system", "all"].includes(ec)) {
            state.evidenceFilter = ec;
            localStorage.setItem("sherlock.evidenceFilter", ec);
            state.selectedVaultArtifactId = null;
            renderVault();
            return;
        }
    }

    const allSourcesBtn = e.target.closest("[data-source-mode]");
    if (allSourcesBtn) {
        state.activeSourceId = null;
        state.selectedVaultArtifactId = null;
        renderVault();
        return;
    }

    const actionBtn = e.target.closest("[data-evidence-action]");
    if (actionBtn) {
        const action = actionBtn.dataset.evidenceAction;
        if (action === "clear-selection") {
            state.evidenceSelection = new Set();
            state.evidenceSelectionAnchor = null;
            renderVault();
            return;
        }
        if (action === "export-selected") {
            handleEvidenceExportSelected();
            return;
        }
        if (action === "add-to-watson") {
            handleAddToWatson();
            return;
        }
    }

    const el = e.target.closest("[data-vault-artifact-id]");
    if (!el) return;
    const id = el.dataset.vaultArtifactId;
    if (!id) return;
    state.selectedVaultArtifactId = id;

    const keys = Array.from(state.vaultPaneEl.querySelectorAll("[data-vault-artifact-id]"))
        .map((row) => row.dataset.vaultArtifactId)
        .filter(Boolean);
    const clickIdx = keys.indexOf(id);

    if (e.shiftKey && state.evidenceSelectionAnchor && state.evidenceSelectionAnchor !== id) {
        const anchorIdx = keys.indexOf(state.evidenceSelectionAnchor);
        if (anchorIdx !== -1 && clickIdx !== -1) {
            const [start, end] = anchorIdx < clickIdx ? [anchorIdx, clickIdx] : [clickIdx, anchorIdx];
            for (let i = start; i <= end; i++) state.evidenceSelection.add(keys[i]);
        } else {
            state.evidenceSelection = new Set([id]);
        }
        state.evidenceSelectionAnchor = id;
    } else if (e.metaKey || e.ctrlKey) {
        if (state.evidenceSelection.has(id)) state.evidenceSelection.delete(id);
        else state.evidenceSelection.add(id);
        state.evidenceSelectionAnchor = id;
    } else {
        state.evidenceSelection = new Set([id]);
        state.evidenceSelectionAnchor = id;
    }
    renderVault();
}

function handleAddToWatson() {
    const selected = state.evidenceSelection;
    if (!selected || selected.size === 0) return;
    if (window.__sherlockWatsonEntitlement !== true) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: {
                type: "warning",
                title: "WATSON requires unlock",
                message: "Unlock WATSON to add selected evidence. Opening unlock...",
                duration: 7000
            }
        }));
        window.dispatchEvent(new CustomEvent("sherlock:watson-checkout"));
        return;
    }
    state.watsonEvidenceScope = Array.from(selected);
    window.dispatchEvent(new CustomEvent("sherlock:notify", {
        detail: {
            type: "success",
            title: "Added to WATSON",
            message: "Selected evidence ready for WATSON.",
            duration: 6000
        }
    }));
}

async function handleEvidenceExportSelected() {
    const selected = state.evidenceSelection;
    await runPaidSelectedExport(selected, "evidence");
}

async function handleExportsExportSelected(selection) {
    await runPaidSelectedExport(selection, "exports");
}

async function runPaidSelectedExport(selected, source) {
    const count = selected ? selected.size : 0;
    if (!count) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: { type: "warning", title: "Nothing to export", message: "Select at least one evidence artifact to export.", duration: 5000 }
        }));
        return;
    }
    if (count > 500) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: { type: "warning", title: "Too many documents", message: "A single $5 export supports up to 500 selected documents. Narrow your selection.", duration: 7000 }
        }));
        return;
    }
    const uid = state.user?.uid;
    const caseId = state.activeCaseId;
    const projectId = state.projectId || appConfig.projectId;
    if (!uid || !caseId) return;

    try {
        const selectedIds = await resolveEvidenceSelectionToRecoveryIds(uid, projectId, Array.from(selected));
        if (!selectedIds.length) {
            window.dispatchEvent(new CustomEvent("sherlock:notify", {
                detail: { type: "warning", title: "Nothing recoverable", message: "None of the selected evidence has recoverable originals available for export.", duration: 7000 }
            }));
            return;
        }
        if (selectedIds.length > 500) {
            window.dispatchEvent(new CustomEvent("sherlock:notify", {
                detail: { type: "warning", title: "Too many documents", message: "The selected evidence maps to more than 500 recoverable documents. Narrow your selection.", duration: 7000 }
            }));
            return;
        }

        const functions = getFunctions();
        const entitlementCallable = httpsCallable(functions, "getRecoveryExportEntitlementStatus");
        const status = (await entitlementCallable({ caseId, projectId })).data;
        if (status?.status === "reserved") {
            window.dispatchEvent(new CustomEvent("sherlock:notify", {
                detail: { type: "info", title: "Export in progress", message: "Your paid Recovery Export is already being prepared.", duration: 6000 }
            }));
            return;
        }
        if (status?.status === "available") {
            await runEvidenceExport(caseId, projectId, selectedIds);
            return;
        }
        const checkoutCallable = httpsCallable(functions, "createRecoveryExportCheckout");
        const response = await checkoutCallable({ caseId, projectId, ticketCount: 1 });
        const url = new URL(response.data.url);
        if (url.protocol !== "https:" || url.hostname !== "checkout.stripe.com") {
            throw new Error("Secure Checkout returned an invalid destination.");
        }
        sessionStorage.setItem(CHECKOUT_RETURN_KEY, JSON.stringify({
            view: "archive",
            checkout: "started",
            caseId,
            projectId,
            ticketCount: 1,
            availableCapacityBeforePurchase: Number(status?.availableCapacity || 0),
            startedAt: Date.now()
        }));
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: { type: "info", title: "Unlock document export", message: "Opening $5 secure checkout to export your selected documents.", duration: 6000 }
        }));
        window.location.assign(url.href);
    } catch (failure) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: { type: "error", title: "Export unavailable", message: failure.message || "The selected export could not be started.", duration: 10000 }
        }));
    }
}

async function resolveEvidenceSelectionToRecoveryIds(uid, projectId, keys) {
    const recoveryIds = new Set();
    for (let i = 0; i < keys.length; i += 30) {
        const chunk = keys.slice(i, i + 30);
        const snap = await getDocs(query(
            collection(db, "users", uid, "projects", projectId, "recoveryArtifacts"),
            where("sourceArtifactId", "in", chunk)
        ));
        snap.docs.forEach((doc) => recoveryIds.add(doc.id));
    }
    return Array.from(recoveryIds);
}

async function runEvidenceExport(caseId, projectId, selectedIds) {
    const functions = getFunctions();
    const exportCallable = httpsCallable(functions, "runArtifactArchiveExport");
    const downloadCallable = httpsCallable(functions, "getArtifactArchiveDownload");
    const TERMINAL = new Set(["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"]);
    window.dispatchEvent(new CustomEvent("sherlock:notify", {
        detail: { type: "info", title: "Preparing export", message: "Building your selected document export…", duration: 6000 }
    }));
    try {
        let next = (await exportCallable({ caseId, projectId, mode: "selected", selectedIds })).data;
        while (next && !TERMINAL.has(next.status)) {
            next = (await exportCallable({ caseId, projectId, resume: true })).data;
        }
        if (next && ["complete", "complete_with_warnings"].includes(next.status)) {
            const download = (await downloadCallable({ caseId, projectId })).data;
            const link = document.createElement("a");
            link.href = download.url;
            link.download = download.fileName || "SHERLOCK-Archive.zip";
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.dispatchEvent(new CustomEvent("sherlock:notify", {
                detail: { type: "success", title: "Export complete", message: "Your selected documents are ready to download.", duration: 8000 }
            }));
        } else {
            window.dispatchEvent(new CustomEvent("sherlock:notify", {
                detail: { type: "error", title: "Export did not complete", message: "The selected export could not be finalized. Open Archive to review the export.", duration: 10000 }
            }));
        }
    } catch (failure) {
        window.dispatchEvent(new CustomEvent("sherlock:notify", {
            detail: { type: "error", title: "Export failed", message: failure.message || "The selected export could not be created.", duration: 10000 }
        }));
    }
}

function exportKey(artifact) {
    return artifact.id || artifact.artifactId || artifact.vaultKey || artifact.conversationId
        || (artifact.sourceId
            ? `${artifact.sourceId}:${artifact.originalFileName || artifact.fileName || artifact.displayName || artifact.title || artifact.conversationIndex || ""}`
            : (artifact.originalFileName || artifact.fileName || artifact.displayName || artifact.title || ""));
}

function ensureWatsonExportPanelSubscription() {
    const uid = state.user?.uid;
    const caseId = state.activeCaseId;
    if (!uid || !caseId) {
        state.watsonExportPanelUnsub?.();
        state.watsonExportPanelUnsub = null;
        state._watsonPanelCaseId = null;
        state.watsonExportPanelData = { exports: [], exportDoc: null, generationDoc: null, caseId: null };
        return;
    }
    if (state._watsonPanelCaseId === caseId && state.watsonExportPanelUnsub) return;
    state.watsonExportPanelUnsub?.();
    state._watsonPanelCaseId = caseId;

    let resolveUnsub = () => {};

    const resolveLatest = () => {
        resolveUnsub();
        const entitlement = state.watsonExportPanelData?.entitlement || null;
        const latestReportId = entitlement?.latestReportId || null;
        const latestGenerationId = entitlement?.latestGenerationId || null;
        const genDocRef = latestGenerationId
            ? doc(db, "users", uid, "watsonReportGenerations", latestGenerationId)
            : doc(db, "users", uid, "watsonReportGenerations", caseId);
        const exportDocRef = latestReportId
            ? doc(db, "users", uid, "watsonExports", latestReportId)
            : doc(db, "users", uid, "watsonExports", caseId);
        const genUnsub = onSnapshot(genDocRef, (snap) => {
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), generationDoc: snap.exists() ? snap.data() : null, caseId };
            renderExportsSelection();
        }, () => {
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), generationDoc: null, caseId };
            renderExportsSelection();
        });
        const expUnsub = onSnapshot(exportDocRef, (snap) => {
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), exportDoc: snap.exists() ? snap.data() : null, caseId };
            renderExportsSelection();
        }, () => {
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), exportDoc: null, caseId };
            renderExportsSelection();
        });
        resolveUnsub = () => { genUnsub(); expUnsub(); };
    };

    // Pointer is the only mutable index: entitlement snapshot drives which run's
    // generation/export docs are live. Report docs themselves are immutable.
    const entitlementUnsub = onSnapshot(doc(db, "users", uid, "watsonReports", caseId), (snap) => {
        const entitlement = snap.exists() ? snap.data() : null;
        const pointer = entitlement?.latestReportId || entitlement?.latestGenerationId || null;
        const current = state.watsonExportPanelData?.entitlement?.latestReportId
            || state.watsonExportPanelData?.entitlement?.latestGenerationId || null;
        state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), entitlement: entitlement || null, caseId };
        if (pointer !== current) resolveLatest();
        renderExportsSelection();
    }, () => {
        state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), entitlement: null, caseId };
        resolveLatest();
        renderExportsSelection();
    });

    // History: every preserved WATSON export for this case (legacy singleton doc
    // included), newest first. Each entry stays independently downloadable.
    const historyUnsub = onSnapshot(
        query(collection(db, "users", uid, "watsonExports"), orderBy("createdAt", "desc"), limit(20)),
        (snapshot) => {
            const exports = (snapshot.docs || [])
                .map((s) => ({ id: s.id, data: s.data() }))
                .filter((entry) => entry.data?.caseId === caseId);
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), exports, caseId };
            renderExportsSelection();
        }, () => {
            state.watsonExportPanelData = { ...(state.watsonExportPanelData || {}), exports: [], caseId };
            renderExportsSelection();
        }
    );

    resolveLatest();
    state.watsonExportPanelUnsub = () => { entitlementUnsub(); historyUnsub(); resolveUnsub(); };
}

function downloadWatsonReportFromPanel(exportRecord = null) {
    const uid = state.user?.uid;
    const caseId = state.activeCaseId;
    if (!uid || !caseId) return;
    const entry = exportRecord || null;
    const reportPath = entry?.reportPath || null;
    const runId = entry?.reportId || entry?.id || null;
    const resolveReport = reportPath
        ? getDoc(doc(db, ...String(reportPath).split("/")))
        : getDoc(doc(db, "users", uid, "watsonReports", caseId, "reports", "current"));
    resolveReport.then((snap) => {
        if (!snap.exists) {
            window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "warning", title: "WATSON Report", message: "The WATSON report document is not available yet.", duration: 5000 } }));
            return;
        }
        const report = { id: runId || snap.id, ...snap.data() };
        return saveWatsonPdf(report, caseId).then(() => {
            window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "WATSON Report", message: "WATSON report downloaded as PDF.", duration: 5000 } }));
        });
    }).catch(() => {
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "WATSON Report", message: "Could not download the WATSON report. Try again.", duration: 5000 } }));
    });
}

function renderWatsonExportPanel(rootEl) {
    const panel = rootEl.querySelector("#watson-export-panel");
    if (!panel) return;
    const data = state.watsonExportPanelData || {};
    const panelState = watsonExportPanelState({
        exportDoc: data.exportDoc,
        generationDoc: data.generationDoc,
        caseId: state.activeCaseId
    });
    const history = watsonExportHistory(data.exports || []);
    const latestId = panelState.kind === "ready" && panelState.reportId
        ? panelState.reportId
        : (history[0]?.id || null);

    const head = (icon, title) => `
        <div class="watson-export-panel-head">
            <i class="${icon}" aria-hidden="true"></i>
            <strong>${title}</strong>
        </div>`;

    if (panelState.kind === "ready") {
        const generated = watsonExportGeneratedLabel(panelState.generatedAtMs);
        panel.innerHTML = `
            ${head("fa-solid fa-brain", "WATSON REPORT")}
            <p class="watson-export-panel-lede">Premium investigative report generated by WATSON.</p>
            <dl class="watson-export-panel-meta">
                <dt>Status</dt><dd>READY</dd>
                <dt>Report</dt><dd>${escapeHtml(panelState.reportLabel)}</dd>
                ${generated ? `<dt>Generated</dt><dd>${escapeHtml(generated)}</dd>` : ""}
                ${panelState.caseId ? `<dt>Case ID</dt><dd>${escapeHtml(panelState.caseId)}</dd>` : ""}
            </dl>
            <div class="watson-export-panel-actions">
                <button type="button" class="exports-btn exports-btn--primary" data-watson-panel-action="download">Download Report</button>
                <button type="button" class="exports-btn" data-watson-panel-action="open-reports">Open in Reports</button>
            </div>
            ${history.length > 1 ? `
            <div class="watson-export-panel-section">WATSON REPORTS</div>
            <ul class="watson-export-panel-history">
                ${history.map((entry) => `
                    <li class="watson-export-panel-history-item${entry.id === latestId ? " watson-export-panel-history-item--latest" : ""}">
                        <span class="watson-export-panel-history-meta">
                            <strong>${escapeHtml(entry.label)}</strong>
                            <span>${escapeHtml(watsonExportGeneratedLabel(entry.generatedAtMs) || "Generation date pending")}${entry.id === latestId ? " · Latest" : ""}</span>
                        </span>
                        <button type="button" class="exports-btn" data-watson-download="${escapeHtml(entry.id)}">Download PDF</button>
                    </li>`).join("")}
            </ul>` : ""}`;
    } else if (panelState.kind === "active") {
        panel.innerHTML = `
            ${head("fa-solid fa-brain", "WATSON REPORT")}
            <p class="watson-export-panel-lede">WATSON is building your report.</p>
            <dl class="watson-export-panel-meta">
                <dt>Status</dt><dd>${escapeHtml(panelState.stageLabel)}</dd>
                <dt>Last update</dt><dd>${escapeHtml(panelState.lastUpdateLabel)}</dd>
            </dl>`;
    } else if (panelState.kind === "failed") {
        const reason = panelState.failureMessage || panelState.failureCode || "WATSON could not complete the report.";
        panel.innerHTML = `
            ${head("fa-solid fa-brain", "WATSON REPORT")}
            <p class="watson-export-panel-lede">WATSON could not complete the report for this case.</p>
            <dl class="watson-export-panel-meta">
                <dt>Status</dt><dd>FAILED</dd>
                <dt>Reason</dt><dd>${escapeHtml(reason)}</dd>
            </dl>`;
    } else {
        panel.innerHTML = `
            ${head("fa-solid fa-brain", "WATSON REPORT")}
            <p class="watson-export-panel-empty">No WATSON report has been generated for this case yet.<br>Request it from Reports.</p>`;
    }

    panel.querySelector('[data-watson-panel-action="download"]')?.addEventListener("click", () => {
        const latest = history.find((entry) => entry.id === latestId) || history[0] || null;
        downloadWatsonReportFromPanel(latest);
    });
    panel.querySelector('[data-watson-panel-action="open-reports"]')?.addEventListener("click", () => {
        switchToWorkspace("reports");
        switchToTab("reports", "report-reports");
    });
    panel.querySelectorAll("[data-watson-download]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const entry = history.find((h) => h.id === btn.getAttribute("data-watson-download"));
            if (entry) downloadWatsonReportFromPanel(entry);
        });
    });
}

function renderExportsSelection() {
    const rootEl = document.getElementById("exports-selection-root");
    if (!rootEl) return;
    ensureWatsonExportPanelSubscription();
    const artifacts = (state.artifacts || []).slice();
    const selection = state.exportsSelection;
    const fmtBytes = (n) => {
        if (n == null) return "—";
        const units = ["Bytes", "KB", "MB", "GB"];
        let value = Number(n);
        let unit = 0;
        while (value >= 1024 && unit < 3) { value /= 1024; unit++; }
        return `${value >= 10 ? value.toFixed(1) : value.toFixed(2)} ${units[unit]}`;
    };
    const exportType = (a) => {
        const t = String(a.type || "").toLowerCase();
        if (t === "conversation" || t === "chat") return "CONV";
        return a.extension ? a.extension.toUpperCase() : (t || "FILE");
    };
    const sort = state.exportsSort && state.exportsSort.key ? state.exportsSort : { key: "date", dir: "desc" };
    const labelOf = (a) => String(a.displayName || a.title || a.name || a.originalFileName || a.fileName || a.conversationId || exportKey(a) || "").toLowerCase();
    const typeOf = (a) => exportType(a).toLowerCase();
    const searchQuery = (state.exportsSearchText || "").trim().toLowerCase();
    const matchesSearch = (a) => {
        if (!searchQuery) return true;
        const hay = [
            a.displayName, a.title, a.name, a.originalFileName, a.fileName, a.conversationId,
            a.sourceId, a.sourceFileName, a.sourceName, a.evidenceClass, a.status,
            a.checksum, a.sha256, a.artifactType,
            exportKey(a), exportType(a), fmtBytes(a.sizeBytes),
            formatTimestamp(a.timestamp || a.createdAt || a.created)
        ].filter(Boolean).join(" ").toLowerCase();
        return hay.includes(searchQuery);
    };
    const filtered = artifacts.filter(matchesSearch);
    const dirMult = sort.dir === "asc" ? 1 : -1;
    const sorted = filtered.slice().sort((left, right) => {
        let cmp = 0;
        if (sort.key === "name") cmp = labelOf(left).localeCompare(labelOf(right));
        else if (sort.key === "type") cmp = typeOf(left).localeCompare(typeOf(right));
        else if (sort.key === "size") cmp = Number(left.sizeBytes ?? -1) - Number(right.sizeBytes ?? -1);
        else cmp = artifactTime(left) - artifactTime(right);
        return cmp * dirMult;
    });
    const indicator = (key) => sort.key === key ? (sort.dir === "asc" ? " ▲" : " ▼") : "";
    const rows = sorted.map((a) => {
        const key = exportKey(a);
        const checked = selection.has(key);
        const label = a.displayName || a.title || a.name || a.originalFileName || a.fileName || a.conversationId || key || "Record";
        return `<label class="exports-row${checked ? " exports-row--selected" : ""}">
            <input type="checkbox" data-exports-check="${escapeHtml(key)}" ${checked ? "checked" : ""} aria-label="Select ${escapeHtml(label)}">
            <span class="exports-row-name" title="${escapeHtml(label)}">${escapeHtml(label)}</span>
            <span class="exports-row-type">${escapeHtml(exportType(a))}</span>
            <span class="exports-row-size">${escapeHtml(a.sizeBytes != null ? fmtBytes(a.sizeBytes) : "")}</span>
            <span class="exports-row-date">${escapeHtml(formatTimestamp(a.timestamp || a.createdAt || a.created))}</span>
        </label>`;
    }).join("");
    const count = selection.size;
    const resultLabel = searchQuery
        ? `${filtered.length} of ${artifacts.length} shown`
        : `${artifacts.length} total`;
    const emptyState = !artifacts.length
        ? `<div class="exports-selection-empty">No exportable files are available yet. Indexed evidence will appear here.</div>`
        : (!filtered.length
            ? `<div class="exports-selection-empty">
                <p>No exportable files match this search.</p>
                <button type="button" class="exports-btn" data-exports-action="clear-search">Clear search</button>
            </div>`
            : `<div class="exports-selection-list" data-exports-list>${rows}</div>`);
    rootEl.innerHTML = `
        <div class="exports-layout">
        <section class="exports-selection">
            <header class="exports-selection-header">
                <div class="exports-selection-heading">
                    <h3>Exportable Files</h3>
                    <p class="exports-selection-sub">Recovered artifacts exportable with Recovery Tickets</p>
                </div>
                <div class="exports-search-wrap">
                    <input type="search" class="exports-search" data-exports-search value="${escapeHtml(state.exportsSearchText || "")}" placeholder="Search exportable files" aria-label="Search exportable files" />
                </div>
            </header>
            <div class="exports-selection-toolbar">
                <span class="exports-result-count" data-exports-result-count>${resultLabel}</span>
                <button type="button" class="exports-btn" data-exports-action="select-all">Select All</button>
                <button type="button" class="exports-btn" data-exports-action="clear" ${count ? "" : "disabled"}>Clear Selection</button>
                <div class="exports-toolbar-right">
                    <span class="exports-selected-count" data-exports-count>${count} selected</span>
                    <button type="button" class="exports-btn exports-btn--primary" data-exports-action="export-selected" ${count ? "" : "disabled"}>Export Selected</button>
                </div>
            </div>
            <div class="exports-columns" role="row" aria-label="File table columns">
                <span class="exports-col-check" aria-hidden="true"></span>
                <button type="button" class="exports-sort-btn${sort.key === "name" ? " exports-sort-btn--active" : ""}" data-exports-sort="name">NAME${indicator("name")}</button>
                <button type="button" class="exports-sort-btn${sort.key === "type" ? " exports-sort-btn--active" : ""}" data-exports-sort="type">TYPE${indicator("type")}</button>
                <button type="button" class="exports-sort-btn${sort.key === "size" ? " exports-sort-btn--active" : ""}" data-exports-sort="size">SIZE${indicator("size")}</button>
                <button type="button" class="exports-sort-btn${sort.key === "date" ? " exports-sort-btn--active" : ""}" data-exports-sort="date">DATE${indicator("date")}</button>
            </div>
            ${emptyState}
        </section>
        <aside class="watson-export-panel" id="watson-export-panel" aria-label="WATSON Report"></aside>
        </div>`;
    renderWatsonExportPanel(rootEl);
    const listEl = rootEl.querySelector("[data-exports-list]");
    if (listEl) listEl.scrollTop = state.exportsListScrollTop || 0;

    function syncSelectionUI() {
        const count = selection.size;
        rootEl.querySelectorAll("[data-exports-count]").forEach((el) => { el.textContent = `${count} selected`; });
        rootEl.querySelectorAll("[data-exports-action]").forEach((btn) => {
            const action = btn.dataset.exportsAction;
            if (action === "export-selected" || action === "clear") btn.disabled = count === 0;
        });
        rootEl.querySelectorAll("input[data-exports-check]").forEach((input) => {
            const row = input.closest(".exports-row");
            if (row) row.classList.toggle("exports-row--selected", input.checked);
        });
    }

    rootEl.querySelectorAll("input[data-exports-check]").forEach((input) => {
        input.addEventListener("change", () => {
            const key = input.dataset.exportsCheck;
            if (input.checked) selection.add(key);
            else selection.delete(key);
            syncSelectionUI();
        });
    });
    rootEl.querySelectorAll("[data-exports-action]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const action = btn.dataset.exportsAction;
            if (action === "select-all") {
                filtered.forEach((a) => selection.add(exportKey(a)));
                rootEl.querySelectorAll("input[data-exports-check]").forEach((input) => { input.checked = true; });
                syncSelectionUI();
            } else if (action === "clear") {
                selection.clear();
                rootEl.querySelectorAll("input[data-exports-check]").forEach((input) => { input.checked = false; });
                syncSelectionUI();
            } else if (action === "clear-search") {
                state.exportsSearchText = "";
                renderExportsSelection();
            } else if (action === "export-selected") {
                handleExportsExportSelected(selection);
            }
        });
    });
    rootEl.querySelectorAll("[data-exports-sort]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const key = btn.dataset.exportsSort;
            const nextDir = sort.key === key ? (sort.dir === "asc" ? "desc" : "asc") : (key === "name" || key === "type" ? "asc" : "desc");
            state.exportsSort = { key, dir: nextDir };
            try { localStorage.setItem("sherlock.exportsSort", JSON.stringify(state.exportsSort)); } catch (_) {}
            renderExportsSelection();
        });
    });
    const searchInput = rootEl.querySelector("[data-exports-search]");
    if (searchInput) {
        if (searchInput._exportsSearchHandler) {
            searchInput.removeEventListener("input", searchInput._exportsSearchHandler);
        }
        searchInput._exportsSearchHandler = function (e) {
            if (state._exportsSearchDebounce) clearTimeout(state._exportsSearchDebounce);
            const value = e.target.value;
            const caretStart = e.target.selectionStart;
            const caretEnd = e.target.selectionEnd;
            state._exportsSearchDebounce = setTimeout(() => {
                state.exportsSearchText = value;
                renderExportsSelection();
                requestAnimationFrame(() => {
                    const input = document.querySelector("[data-exports-search]");
                    if (input) {
                        input.focus({ preventScroll: true });
                        const pos = Math.min(caretStart ?? input.value.length, input.value.length);
                        const end = Math.min(caretEnd ?? input.value.length, input.value.length);
                        input.setSelectionRange(pos, end);
                    }
                });
            }, 200);
        };
        searchInput.addEventListener("input", searchInput._exportsSearchHandler);
    }
}

function exportArtifactManifest(artifacts, selection) {
    const selected = (artifacts || []).filter((a) => selection.has(exportKey(a)));
    if (!selected.length) return;
    const lines = [];
    lines.push("# SHERLOCK Evidence Export");
    lines.push("");
    lines.push(`- Case: ${escapeHtml(state.activeCaseName || "Active case")}`);
    lines.push(`- Export date: ${new Date().toLocaleString("en-US")}`);
    lines.push(`- Files selected: ${selected.length}`);
    lines.push("");
    lines.push("## Selected files");
    lines.push("");
    selected.forEach((a, index) => {
        const t = String(a.type || "").toLowerCase();
        const typeLabel = (t === "conversation" || t === "chat") ? "conversation" : (a.extension ? a.extension.toUpperCase() : (t || "file"));
        const size = a.sizeBytes != null ? `${Math.round((a.sizeBytes / 1024) * 100) / 100} KB` : "";
        const when = a.timestamp || a.createdAt || a.created || "";
        const whenLabel = when ? formatTimestamp(when) : "";
        lines.push(`${index + 1}. ${a.displayName || a.title || a.name || a.originalFileName || a.fileName || a.conversationId || "Record"}`);
        lines.push(`   - Type: ${typeLabel}${a.evidenceClass ? ` · Class: ${a.evidenceClass}` : ""}`);
        if (size) lines.push(`   - Size: ${size}`);
        if (whenLabel && whenLabel !== "—") lines.push(`   - Date: ${whenLabel}`);
        if (a.sourceId) lines.push(`   - Source ID: ${a.sourceId}`);
        if (a.checksum || a.sha256) lines.push(`   - Checksum: ${a.checksum || a.sha256}`);
        lines.push("");
    });
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const aEl = document.createElement("a");
    aEl.href = url;
    const caseName = String(state.activeCaseName || "case").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "case";
    aEl.download = `sherlock-export-${caseName}.md`;
    document.body.appendChild(aEl);
    aEl.click();
    aEl.remove();
    URL.revokeObjectURL(url);
}

function artifactTime(artifact) {
    const raw = artifact?.timestamp || artifact?.createdAt || artifact?.created || artifact?.updatedAt;
    if (!raw) return 0;
    try {
        const value = raw?.toDate ? raw.toDate().getTime() : Date.parse(raw);
        return Number.isFinite(value) ? value : 0;
    } catch (_) {
        return 0;
    }
}

function formatTimestamp(timestamp) {
    if (!timestamp) return "—";
    try {
        const date = timestamp?.toDate ? timestamp.toDate() : new Date(timestamp);
        if (Number.isNaN(date.getTime())) return "—";
        return date.toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch (_) {
        return "—";
    }
}

function handleSourceCardClick(e) {
    const actionBtn = e.target.closest("[data-source-action]");
    if (actionBtn) {
        const sourceId = actionBtn.dataset.sourceId;
        const action = actionBtn.dataset.sourceAction;
        if (!sourceId || !action) return;

        if (action === "inspect" || action === "activate") {
            state.activeSourceId = sourceId;
            state.selectedVaultArtifactId = null;
            renderVault();
            return;
        }

        if (action === "delete") {
            handleDeleteSource(sourceId);
        }
        return;
    }

    // Click on card body → treat as Browse
    const card = e.target.closest(".chambers-source-card");
    if (card) {
        const sourceId = card.dataset.sourceId;
        if (sourceId) {
            state.activeSourceId = sourceId;
            state.selectedVaultArtifactId = null;
            renderVault();
        }
    }
}

async function handleDeleteSource(sourceId) {
    const source = state.sources
        .map((docSnap) => {
            const data = docSnap.data();
            return { id: docSnap.id, fileName: data.fileName || docSnap.id };
        })
        .find(s => s.id === sourceId);

    const fileName = source?.fileName || sourceId;

    state.addConsoleLog?.("SOURCE", "DELETING", `Preparing to delete "${fileName}"...`, "gold");

    try {
        const { getFunctions, httpsCallable } = await import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js");
        const functionsInstance = getFunctions();
        const deleteSourceCallable = httpsCallable(functionsInstance, "deleteSource");

        // Dry run first
        const dryResult = await deleteSourceCallable({
            sourceId,
            caseId: state.activeCaseId,
            projectId: state.projectId,
            dryRun: true
        });
        const inventory = dryResult.data;

        if (!inventory.total || inventory.total === 0) {
            state.addConsoleLog?.("SOURCE", "EMPTY", `"${fileName}": No data to delete.`, "amber");
            return;
        }

        state.addConsoleLog?.("SOURCE", "INVENTORY",
            `"${fileName}": ${inventory.artifactCount} artifacts, ${inventory.timelineCount} timeline events, ${inventory.jobsCount} jobs.`,
            "cyan");

        if (!confirm(`Delete "${fileName}"?\n\n${inventory.artifactCount} artifacts\n${inventory.timelineCount} timeline events\n${inventory.jobsCount} jobs\n\nThis cannot be undone.`)) {
            state.addConsoleLog?.("SOURCE", "CANCELLED", `Deletion of "${fileName}" cancelled.`, "slate");
            return;
        }

        const result = await deleteSourceCallable({
            sourceId,
            caseId: state.activeCaseId,
            projectId: state.projectId,
            dryRun: false
        });
        const data = result.data;

        if (data.success) {
            state.addConsoleLog?.("SOURCE", "DELETED", `"${fileName}": ${data.deleted} documents removed.`, "emerald");
            if (state.activeSourceId === sourceId) {
                state.activeSourceId = null;
            }
        }
    } catch (err) {
        state.addConsoleLog?.("SOURCE", "ERROR", `Delete failed for "${fileName}": ${err.message}`, "rose");
    }
}

function telemetryAgentToFeed(agent) {
    return TELEMETRY_TO_AGENT[agent] || null;
}

function telemetryEventMessage(entry) {
    const base = TELEMETRY_MESSAGES[entry.code] || entry.code;
    if (entry.detail && typeof entry.detail === "string") {
        return `${base} — ${entry.detail.slice(0, 120)}`;
    }
    if (entry.detail && typeof entry.detail === "object") {
        const str = JSON.stringify(entry.detail).slice(0, 120);
        return `${base} — ${str}`;
    }
    return base;
}

function telemetrySortTime(data) {
    return toMillis(data.ts || data.createdAt || data.updatedAt) || Date.now();
}

function subscribeToAgentTelemetry() {
    const { user, projectId } = state;
    if (!user || !projectId) return;

    const unsub = onSnapshot(
        query(
            collection(db, "users", user.uid, "projects", projectId, "agentTelemetry"),
            orderBy("createdAt", "desc"),
            limit(100)
        ),
        (snapshot) => {
            let added = false;
            for (const change of snapshot.docChanges()) {
                if (change.type !== "added") continue;
                const data = change.doc.data();
                const feedAgent = telemetryAgentToFeed(data.agent);
                if (!feedAgent) continue;
                const id = `tel_${change.doc.id}`;
                if (state.agentLogs.some((t) => t.id === id)) continue;
                const message = telemetryEventMessage(data);
                const sortAt = telemetrySortTime(data);
                state.agentLogs.push({
                    id,
                    agent: feedAgent,
                    message,
                    detail: data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : null,
                    code: data.code,
                    timestamp: sortAt,
                    sortAt,
                    sortKey: change.doc.id
                });
                added = true;
            }
            if (added) {
                if (state.agentLogs.length > 200) {
                    state.agentLogs = state.agentLogs.slice(-150);
                }
                renderAgentTerminal();
            }
        },
        (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", `Telemetry sync error: ${error.message}`, "rose")
    );

    state.unsubscribers.push(unsub);
}

function ensureThoughtId() {
    state._agentThoughtCount++;
    return `thought_${state._agentThoughtCount}`;
}

function deriveAgentThoughts() {
    const brief = state.recoveryBrief || {};
    const sessions = state.candidateSessions || [];
    const scanCount = getLegacyOnlyScanResults().length;
    const eventCount = state.timelineEvents.length;
    const existingKeys = new Set(state.agentLogs.map((t) => `${t.agent}:${t.message.slice(0, 60)}`));
    const newThoughts = [];
    const now = Date.now();

    function addThought(agent, message, detail = null) {
        const key = `${agent}:${message.slice(0, 60)}`;
        if (existingKeys.has(key)) return;
        existingKeys.add(key);
        newThoughts.push({
            id: ensureThoughtId(),
            agent,
            message,
            detail,
            timestamp: now,
            sortAt: now,
            sortKey: `${state._agentThoughtCount}`
        });
    }

    const sessionCount = sessions.length;

    if (sessionCount > 0) {
        addThought("watson", `${sessionCount} candidate sessions stored in Firestore.`, `Found ${sessionCount} session document(s) in candidateSessions collection.`);
    }

    if (brief.totalSessions !== undefined) {
        const s = brief.totalSessions;
        const e = brief.totalTimelineEvents || eventCount;
        const a = brief.totalArtifacts || 0;
        addThought("watson", `Reconstruction complete: ${s} sessions, ${e} events, ${a} artifacts.`, `Recovery Brief populated with ${brief.confidenceScore || 0}% confidence.`);
        addThought("evidence_association_specialist", `Detected ${brief.activeWorkPeriods ? brief.activeWorkPeriods.length : 0} active work periods from reconstruction.`, `Quality label: "${brief.qualityLabel || "not set"}" — Authority totals: L1=${(brief.authorityTotals && brief.authorityTotals.l1) || 0}, L2=${(brief.authorityTotals && brief.authorityTotals.l2) || 0}, L3=${(brief.authorityTotals && brief.authorityTotals.l3) || 0}.`);
        addThought("smith", `Confidence score: ${brief.confidenceScore || 0}%. ${(brief.confidenceScore || 0) < 50 ? "Low confidence — timestamp authority may be ingestion-based." : "Adequate confidence from timestamp authority distribution."}`, `High-signal sessions: ${brief.highSignalSessions || 0}, Unresolved fragments: ${brief.unresolvedFragments || 0}.`);
    }

    if (brief.activeWorkPeriods && brief.activeWorkPeriods.length > 0) {
        const periods = brief.activeWorkPeriods.join(", ");
        addThought("evidence_association_specialist", `Active work periods identified: ${brief.activeWorkPeriods.length} day(s).`, `Periods: ${periods}.`);
    }

    if (scanCount > 0) {
        addThought("smith", `Validating ${scanCount} scan result(s) for timestamp authority.`, `Timeline events: ${eventCount}.`);
    }

    if (newThoughts.length > 0) {
        state.agentLogs.push(...newThoughts);
        if (state.agentLogs.length > 200) {
            state.agentLogs = state.agentLogs.slice(-150);
        }
        state.addConsoleLog?.("MISSION", "THOUGHT", `${newThoughts.length} new agent thought(s) logged.`, "cyan");
    }
}

function renderAgentTerminal() {
    const host = state.dashboardHostEl || state.dashboardPaneEl;
    if (!host) return;

    const specialistsArea = host.querySelector("#mc-investigation-body");
    if (!specialistsArea) return;

    let terminal = specialistsArea.querySelector("#agent-terminal");
    if (!terminal) {
        const wrapper = document.createElement("div");
        wrapper.innerHTML = buildAgentTerminal();
        const el = wrapper.firstElementChild;
        if (el) {
            specialistsArea.appendChild(el);
            terminal = specialistsArea.querySelector("#agent-terminal");
            initTerminalControls(terminal);
        }
    }

    const feed = terminal?.querySelector("#agent-feed");
    const emptyEl = terminal?.querySelector("#at-empty");
    const eventCountEl = terminal?.querySelector("#at-event-count");
    const caseNameEl = terminal?.querySelector("#at-case-name");
    const streamStateEl = terminal?.querySelector("#at-stream-state");
    const streamDot = terminal?.querySelector(".at-stream-dot");
    const streamLabel = terminal?.querySelector(".at-stream-label");

    const activeFilter = terminal?.dataset.activeFilter || "all";
    const totalCount = state.agentLogs.length;

    // Update header
    if (eventCountEl) eventCountEl.textContent = `${totalCount} event${totalCount !== 1 ? "s" : ""}`;
    if (caseNameEl) caseNameEl.textContent = state.activeCaseName && state.activeCaseName !== "Project Sherlock Live" ? state.activeCaseName : "—";
    if (streamStateEl && streamDot && streamLabel) {
        const hasActive = state.agentLogs.some(t => t.code === "TASK_STARTED" || t.code === "DETERMINISTIC_ASSESSMENT_STARTED" || t.code === "DETERMINISTIC_ANALYSIS_STARTED" || t.code === "DETERMINISTIC_RECONSTRUCTION_STARTED" || t.code === "REQUESTING_CAPABILITY" || t.code === "LOADING_EVIDENCE");
        if (hasActive) {
            streamDot.className = "at-stream-dot at-stream-dot--live";
            streamLabel.textContent = "Streaming";
        } else if (totalCount > 0) {
            streamDot.className = "at-stream-dot at-stream-dot--idle";
            streamLabel.textContent = "Idle";
        } else {
            streamDot.className = "at-stream-dot at-stream-dot--off";
            streamLabel.textContent = "Idle";
        }
    }

    // Build chronological event list
    const thoughts = state.agentLogs
        .filter((t) => activeFilter === "all" || t.agent === activeFilter)
        .sort((left, right) => {
            const timeDelta = (left.sortAt || left.timestamp || 0) - (right.sortAt || right.timestamp || 0);
            if (timeDelta !== 0) return timeDelta;
            return String(left.sortKey || left.id || "").localeCompare(String(right.sortKey || right.id || ""));
        });

    if (!feed) return;

    if (thoughts.length === 0) {
        if (emptyEl) emptyEl.hidden = false;
        feed.innerHTML = "";
    } else {
        if (emptyEl) emptyEl.hidden = true;
        feed.innerHTML = thoughts.map((thought) => buildAgentThoughtEntry(thought)).join("");

        // Follow-scroll
        const followCb = terminal?.querySelector("#at-follow-cb");
        if (!followCb || followCb.checked) {
            feed.scrollTop = feed.scrollHeight;
        }
    }
}

function initTerminalControls(terminal) {
    if (!terminal) return;

    // Filter buttons
    terminal.querySelectorAll(".at-filter").forEach((btn) => {
        btn.addEventListener("click", () => {
            terminal.querySelectorAll(".at-filter").forEach((b) => b.classList.remove("at-filter--active"));
            btn.classList.add("at-filter--active");
            terminal.dataset.activeFilter = btn.dataset.filter;
            renderAgentTerminal();
        });
    });

    // Details drawer — close button
    const closeBtn = terminal.querySelector("#at-drawer-close");
    const drawer = terminal.querySelector("#at-drawer");
    if (closeBtn && drawer) {
        closeBtn.addEventListener("click", () => { drawer.hidden = true; });
    }

    // Delegate expand clicks on the feed
    const feed = terminal.querySelector("#agent-feed");
    if (feed && drawer) {
        feed.addEventListener("click", (e) => {
            const expandBtn = e.target.closest(".at-entry-expand");
            if (!expandBtn) return;
            const entryId = expandBtn.dataset.entryId;
            const entryEl = feed.querySelector(`[data-entry-id="${entryId}"]`);
            if (!entryEl) return;
            const agent = entryEl.dataset.agent;
            const thought = state.agentLogs.find((t) => t.agent === agent && t.message === entryEl.querySelector(".at-entry-msg")?.textContent);
            if (!thought) return;
            const identity = specialistIdentity(thought.agent);
            const body = drawer.querySelector("#at-drawer-body");
            if (!body) return;
            const timeStr = thought.timestamp
                ? new Date(thought.timestamp).toLocaleString()
                : "—";
            body.innerHTML = `
                <div class="at-detail-field"><span class="at-detail-label">Specialist</span><span class="at-detail-value">${escapeHtml(identity.displayName)} (${escapeHtml(identity.roleTitle)})</span></div>
                <div class="at-detail-field"><span class="at-detail-label">Time</span><span class="at-detail-value">${escapeHtml(timeStr)}</span></div>
                ${thought.code ? `<div class="at-detail-field"><span class="at-detail-label">Code</span><span class="at-detail-value at-detail-value--mono">${escapeHtml(thought.code)}</span></div>` : ""}
                <div class="at-detail-field"><span class="at-detail-label">Message</span><span class="at-detail-value">${escapeHtml(thought.message)}</span></div>
                ${thought.detail ? `<div class="at-detail-field"><span class="at-detail-label">Payload</span><div class="at-detail-value at-detail-value--mono at-detail-value--pre">${escapeHtml(thought.detail)}</div></div>` : ""}
                ${thought.id ? `<div class="at-detail-field"><span class="at-detail-label">Event ID</span><span class="at-detail-value at-detail-value--mono">${escapeHtml(thought.id)}</span></div>` : ""}
                ${thought.agent ? `<div class="at-detail-field"><span class="at-detail-label">Agent ID</span><span class="at-detail-value at-detail-value--mono">${escapeHtml(thought.agent)}</span></div>` : ""}
            `;
            drawer.hidden = false;
            drawer.scrollIntoView({ behavior: "smooth", block: "nearest" });
        });
    }
}

function renderHeaderMetrics() {
    const sourceCount = state.sources.length;
    const eventCount = state.timelineEvents.length;
    const statusEl = document.getElementById("mission-status");

    const hasData = sourceCount > 0 || eventCount > 0;
    if (hasData) {
        // Mission status describes workspace processing only. Historical
        // telemetry prose is not authoritative contradiction state;
        // structured investigation contradictions remain in their drawer.
        const processing = state.activeUploads.some((u) => u.status === "processing" || u.status === "queued");
        if (processing) {
            if (statusEl) { statusEl.className = "status-badge status-processing"; statusEl.textContent = "PROCESSING"; }
        } else {
            if (statusEl) { statusEl.className = "status-badge status-stable"; statusEl.textContent = "STABLE"; }
        }
    } else {
        if (statusEl) { statusEl.className = "status-badge status-idle"; statusEl.textContent = "IDLE"; }
    }
}

function renderCaseStory() {
    const storyEl = document.getElementById("case-story");
    if (!storyEl) return;

    const hasCase = Boolean(state.activeCaseName) && state.activeCaseName !== "Project Sherlock Live";
    if (!hasCase) {
        storyEl.innerHTML = `
            <div class="case-story-empty">
                <div class="case-story-empty-icon"><i class="fa-solid fa-folder-open"></i></div>
                <div class="case-story-empty-title">No case selected</div>
                <div class="case-story-empty-desc">Open a case to begin.</div>
            </div>`;
        return;
    }

    const sherlockData = window.__sherlockCurrentData?.data;
    const inv = sherlockData?.investigation || null;
    const statusPres = getCaseStatusPresentation(inv);

    const artifactTotal = state.artifactTotals?.artifacts ?? state.artifacts?.length ?? 0;
    const messageTotal = state.artifactTotals?.messages ?? 0;
    const sourceTotal = state.sources.length;
    const hasEvidence = artifactTotal > 0 || sourceTotal > 0;

    const confidence = inv?.domainConfidence != null ? Math.round(inv.domainConfidence * 100) : null;
    const phase = inv?.status || null;
    const isTerminal = inv && ["complete", "complete_with_warnings", "failed", "cancelled"].includes(inv.status);
    const isRunning = inv && ["running", "synthesizing", "generating_questions", "investigating", "refining"].includes(inv.status);

    let ctaLabel = "";
    let ctaAction = "";
    if (!hasEvidence) {
        ctaLabel = "Add Evidence";
        ctaAction = "addEvidence";
    } else if (!inv) {
        ctaLabel = "Start Investigation";
        ctaAction = "startInvestigation";
    } else if (isRunning) {
        ctaLabel = "View Investigation";
        ctaAction = "viewInvestigation";
    } else if (isTerminal) {
        ctaLabel = "View Report";
        ctaAction = "viewReport";
    } else {
        ctaLabel = "View Investigation";
        ctaAction = "viewInvestigation";
    }

    let html = '';

    html += `<div class="case-story-identity">`;
    html += `<h2 class="case-story-name">${escapeHtml(state.activeCaseName || "Untitled Case")}</h2>`;
    html += `<span class="case-story-badge status-badge status-${statusPres.variant || "idle"}"><i class="fa-solid ${statusPres.icon || "fa-circle"}"></i> ${escapeHtml(statusPres.label || "Idle")}</span>`;
    html += `<button class="case-story-manage-btn" id="case-manage-btn" title="Manage Case"><i class="fa-solid fa-gear"></i></button>`;
    html += `</div>`;

    html += `<div class="case-story-section">`;
    html += `<div class="case-story-section-label">Recovered Material</div>`;
    html += `<div class="case-story-metrics">`;
    html += `<div class="case-story-metric"><span class="case-story-metric-value">${escapeHtml(formatSafeMetric(artifactTotal))}</span><span class="case-story-metric-label">Artifacts</span></div>`;
    html += `<div class="case-story-metric"><span class="case-story-metric-value">${escapeHtml(formatSafeMetric(messageTotal))}</span><span class="case-story-metric-label">Messages</span></div>`;
    html += `<div class="case-story-metric"><span class="case-story-metric-value">${escapeHtml(formatSafeMetric(sourceTotal))}</span><span class="case-story-metric-label">Sources</span></div>`;
    html += `</div></div>`;

    if (inv) {
        html += `<div class="case-story-section">`;
        html += `<div class="case-story-section-label">Investigation Status</div>`;
        html += `<div class="case-story-status-row">`;
        html += `<span class="case-story-phase">${escapeHtml(phase ? phase.charAt(0).toUpperCase() + phase.slice(1).replace(/_/g, " ") : "\u2014")}</span>`;
        if (confidence != null) {
            html += `<span class="case-story-confidence">${confidence}% confidence</span>`;
        } else {
            html += `<span class="case-story-confidence">\u2014</span>`;
        }
        html += `</div></div>`;
    }

    html += `<div class="case-story-narrative">`;
    if (!hasEvidence) {
        html += `No material has been added to this investigation.`;
    } else if (!inv) {
        html += `SHERLOCK recovered ${artifactTotal} artifact${artifactTotal !== 1 ? "s" : ""} from ${sourceTotal} source${sourceTotal !== 1 ? "s" : ""}. Start an investigation when you\u2019re ready.`;
    } else if (isRunning) {
        html += `SHERLOCK recovered ${artifactTotal} artifact${artifactTotal !== 1 ? "s" : ""} from ${sourceTotal} source${sourceTotal !== 1 ? "s" : ""}. Analysis is currently in progress.`;
    } else if (isTerminal && inv.status !== "failed" && inv.status !== "cancelled") {
        html += `SHERLOCK recovered ${artifactTotal} artifact${artifactTotal !== 1 ? "s" : ""} from ${sourceTotal} source${sourceTotal !== 1 ? "s" : ""}. The investigation is complete and the report is ready for review.`;
    } else if (inv.status === "failed") {
        html += `SHERLOCK recovered ${artifactTotal} artifact${artifactTotal !== 1 ? "s" : ""} from ${sourceTotal} source${sourceTotal !== 1 ? "s" : ""}. The investigation encountered an issue.`;
    } else {
        html += `SHERLOCK recovered ${artifactTotal} artifact${artifactTotal !== 1 ? "s" : ""} from ${sourceTotal} source${sourceTotal !== 1 ? "s" : ""}. The investigation has been cancelled.`;
    }
    html += `</div>`;

    html += `<button class="case-story-cta" data-cta="${escapeHtml(ctaAction)}">${escapeHtml(ctaLabel)}</button>`;

    if (inv) {
        html += `<button class="case-story-playback" id="case-playback-btn"><i class="fa-solid fa-play"></i> Play Investigation</button>`;
    }

    storyEl.innerHTML = html;

    const ctaBtn = storyEl.querySelector(".case-story-cta");
    if (ctaBtn) {
        ctaBtn.addEventListener("click", () => {
            const action = ctaBtn.dataset.cta;
            if (action === "addEvidence") {
                document.getElementById("drop-zone")?.scrollIntoView({ behavior: "smooth", block: "center" });
            } else if (action === "startInvestigation" || action === "viewInvestigation") {
                window.__sherlockActivateWorkspace?.("view-observatory");
            } else if (action === "viewReport") {
                window.__sherlockActivateWorkspace?.("view-reports");
            }
        });
    }

    const manageBtn = storyEl.querySelector(".case-story-manage-btn");
    if (manageBtn) {
        manageBtn.addEventListener("click", () => showCaseManagementPanel());
    }

    const playbackBtn = storyEl.querySelector("#case-playback-btn");
    if (playbackBtn) {
        playbackBtn.addEventListener("click", () => {
            window.__sherlockActivateWorkspace?.("view-playback");
        });
    }
}

window.confirmDeleteAllData = async function () {
    if (!state.user) {
        state.addConsoleLog?.("DATA", "FAULT", "Sign in to delete case data.", "rose");
        return;
    }

    showDataDeletionDialog();
};

function showDataDeletionDialog() {
    const existing = document.getElementById("data-deletion-overlay");
    if (existing) existing.remove();

    const overlay = document.createElement("div");
    overlay.id = "data-deletion-overlay";
    overlay.className = "deletion-overlay";
    overlay.innerHTML = `
        <div class="deletion-dialog">
            <div class="deletion-dialog-header">
                <i class="fa-solid fa-triangle-exclamation"></i> DELETE ALL CASE DATA
            </div>
            <div class="deletion-dialog-body">
                <p>This will permanently delete this case's uploaded material, recovered artifacts, investigation records, and related outputs.</p>
                <p>Your Firebase Auth account will remain active. This action <strong>cannot be undone</strong>.</p>
            </div>
            <div class="deletion-dialog-actions">
                <button class="deletion-btn deletion-btn--cancel" id="deletion-cancel">Cancel</button>
                <button class="deletion-btn deletion-btn--confirm" id="deletion-confirm">DELETE EVERYTHING</button>
            </div>
        </div>
    `;

    document.body.appendChild(overlay);

    document.getElementById("deletion-cancel").addEventListener("click", () => overlay.remove());
    document.getElementById("deletion-confirm").addEventListener("click", () => {
        overlay.remove();
        executeDataDeletion();
    });
    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.remove();
    });
}

function validateCaseName(input, currentName) {
    if (input == null) return { valid: false, reason: "empty" };
    const trimmed = String(input).trim();
    if (!trimmed) return { valid: false, reason: "empty" };
    if (trimmed.length > 128) return { valid: false, reason: "too_long" };
    if (trimmed === currentName) return { valid: false, reason: "unchanged" };
    return { valid: true, value: trimmed };
}

async function handleCaseRename(inputValue) {
    if (!state.user || !state.activeCaseId) return;
    const v = validateCaseName(inputValue, state.activeCaseName);
    if (!v.valid) return;
    const caseRef = doc(db, "users", state.user.uid, "cases", state.activeCaseId);
    await updateDoc(caseRef, { name: v.value, updatedAt: serverTimestamp() });
    state.activeCaseName = v.value;
    try { localStorage.setItem("sherlock.activeCaseName", v.value); } catch {}
    renderCaseStory();
    updateCaseHeader(v.value);
}

function showCaseManagementPanel() {
    const existing = document.getElementById("case-manage-overlay");
    if (existing) existing.remove();

    const overlay = document.createElement("div");
    overlay.id = "case-manage-overlay";
    overlay.className = "deletion-overlay";
    overlay.innerHTML = `
        <div class="deletion-dialog">
            <div class="deletion-dialog-header">
                <i class="fa-solid fa-gear"></i> MANAGE CASE
            </div>
            <div class="case-manage-section">
                <div class="case-manage-label">Rename Case</div>
                <div class="case-manage-rename-row">
                    <input class="case-manage-rename-input" id="case-rename-input" type="text" maxlength="128" value="${escapeHtml(state.activeCaseName || "")}" placeholder="Case name" />
                    <button class="case-manage-btn" id="case-rename-save">Save</button>
                </div>
            </div>
            <div class="case-manage-section">
                <button class="case-manage-action" id="case-manage-export">
                    <i class="fa-solid fa-download"></i> Export Case
                </button>
            </div>
            <div class="case-manage-section">
                <button class="case-manage-action case-manage-action--danger" id="case-manage-delete">
                    <i class="fa-solid fa-trash-can"></i> Delete Case Data
                </button>
            </div>
            <div class="deletion-dialog-actions">
                <button class="deletion-btn deletion-btn--cancel" id="case-manage-close">Close</button>
            </div>
        </div>
    `;

    document.body.appendChild(overlay);

    document.getElementById("case-manage-close").addEventListener("click", () => overlay.remove());
    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.remove();
    });

    document.getElementById("case-rename-save").addEventListener("click", async () => {
        const input = document.getElementById("case-rename-input");
        if (!input) return;
        await handleCaseRename(input.value);
        overlay.remove();
    });

    document.getElementById("case-rename-input")?.addEventListener("keydown", async (e) => {
        if (e.key === "Enter") {
            const input = document.getElementById("case-rename-input");
            if (!input) return;
            await handleCaseRename(input.value);
            overlay.remove();
        }
    });

    document.getElementById("case-manage-export")?.addEventListener("click", () => {
        overlay.remove();
        window.__sherlockActivateWorkspace?.("view-artifact-inventory");
    });

    document.getElementById("case-manage-delete")?.addEventListener("click", () => {
        overlay.remove();
        confirmDeleteAllData();
    });
}

let _dataDeletionInProgress = false;

function cleanupWorkspaceResetMonitor() {
    if (state._workspaceResetUnsub) {
        try {
            state._workspaceResetUnsub();
        } catch {
            // ignore teardown noise
        }
        state._workspaceResetUnsub = null;
    }
}

async function verifyWorkspaceCollectionsEmpty(reset) {
    if (!state.user) return;
    const uid = state.user.uid;
    const relationshipMode = reset?.relationshipMode;
    const containerCollection = relationshipMode === "case-v2" ? "cases" : "projects";
    const containerId = relationshipMode === "case-v2" ? reset?.caseId : reset?.projectId;
    if (!containerId) return;
    const collections = ["sources", "artifacts", "scanResults", "timelineEvents"];
    const snapshots = await Promise.all(collections.map((name) => (
        getDocs(query(collection(db, "users", uid, containerCollection, containerId, name), limit(1)))
    )));
    const surviving = snapshots
        .map((snapshot, index) => ({ name: collections[index], count: snapshot.size }))
        .filter((entry) => entry.count > 0);
    if (surviving.length) {
        throw new Error(`Reset completed but workspace data remains in ${surviving.map((entry) => entry.name).join(", ")}.`);
    }
}

function verifyFrontendWorkspaceSummaryEmpty() {
    const projectSummary = getCanonicalProjectSummary().summary;
    const values = [
        projectSummary.filesProcessed,
        projectSummary.artifactRecords,
        projectSummary.artifactMessages,
        projectSummary.artifactCharacters,
        projectSummary.timelineEvents,
        projectSummary.chronologyBuckets,
        projectSummary.recoveredSessions,
        projectSummary.unresolvedFragments
    ];
    const stale = values.some((value) => Number(value || 0) !== 0);
    if (stale) {
        throw new Error("Reset completed but frontend project metrics are not empty yet.");
    }
}

function monitorWorkspaceReset(operationId, operationOverlay) {
    cleanupWorkspaceResetMonitor();

    return new Promise((resolve, reject) => {
        let settled = false;
        const finish = (fn, value) => {
            if (settled) return;
            settled = true;
            cleanupWorkspaceResetMonitor();
            fn(value);
        };

        state._workspaceResetUnsub = onSnapshot(doc(db, "users", state.user.uid), async (snapshot) => {
            const reset = snapshot.data()?.workspaceReset;
            if (!reset || reset.operationId !== operationId) return;
            operationOverlay.updateFromStatus?.(reset);

            if (reset.status === "requested" || reset.status === "running") {
                return;
            }

            if (reset.status === "failed") {
                const message = reset.error || "Workspace reset failed.";
                operationOverlay.fail(`Reset failed: ${message}`);
                state.addConsoleLog?.("DATA", "FAULT", `Reset failed: ${message}`, "rose");
                addResetRetryButton();
                const handledError = new Error(message);
                handledError.workspaceResetHandled = true;
                finish(reject, handledError);
                return;
            }

            if (reset.status === "complete") {
                try {
                    // The backend job record is authoritative. Client-side
                    // verification is best-effort: if the browser is offline or
                    // verification cannot complete, the reset result still stands.
                    try {
                        await verifyWorkspaceCollectionsEmpty(reset);
                    } catch (verifyError) {
                        state.addConsoleLog?.("DATA", "WARN", `Post-reset verification skipped (${verifyError.message}). Backend reset result stands.`, "amber");
                    }
                    resetWorkspaceStateAfterDeletion();
                    try {
                        verifyFrontendWorkspaceSummaryEmpty();
                    } catch (verifyError) {
                        state.addConsoleLog?.("DATA", "WARN", `Frontend metric verification pending (${verifyError.message}).`, "amber");
                    }
                    if (state.user) {
                        subscribeToData();
                    }
                    state.addConsoleLog?.("DATA", "COMPLETE", `Deleted ${Number(reset.deletedDocs || 0).toLocaleString()} document(s) and ${Number(reset.deletedStorageFiles || 0).toLocaleString()} file(s).`, "emerald");
                    await operationOverlay.complete(`Workspace successfully cleared. ${Number(reset.deletedDocs || 0).toLocaleString()} document(s) and ${Number(reset.deletedStorageFiles || 0).toLocaleString()} file(s) removed.`);
                    finish(resolve, reset);
                } catch (error) {
                    operationOverlay.fail(error.message || "Workspace reset verification failed.");
                    state.addConsoleLog?.("DATA", "FAULT", error.message || "Workspace reset verification failed.", "rose");
                    addResetRetryButton();
                    error.workspaceResetHandled = true;
                    finish(reject, error);
                }
            }
        }, (error) => {
            // The backend job remains authoritative. A lost status feed must not
            // turn a server-side reset into a client-side failure.
            state.addConsoleLog?.("DATA", "WARN", `Reset status connection interrupted: ${error.message}`, "amber");
            operationOverlay.updateFromStatus?.({
                status: "running",
                stage: "removing_evidence",
                stageLabel: "Connection lost — reset continues on the server. Refresh to see status."
            });
        });
    });
}

async function executeDataDeletion() {
    if (_dataDeletionInProgress) return;
    _dataDeletionInProgress = true;

    const operationOverlay = getWorkspaceResetOverlay();
    operationOverlay.start({
        title: "CHRONOS RECOVERY CHAMBER",
        operation: "Workspace Reset",
        steps: WORKSPACE_RESET_STEPS,
        watchDirection: "reverse"
    });

    state.addConsoleLog?.("DATA", "DELETING", "Removing all case data...", "gold");

    try {
        // Identity is derived from current workspace state; the backend callable
        // resolves and validates the case/project relationship authoritatively.
        const identity = {
            uid: state.user.uid,
            caseId: state.activeCaseId,
            projectId: state.projectId
        };
        if (!identity.caseId) {
            operationOverlay.fail("No active case is available for reset. Open a case first.");
            state.addConsoleLog?.("DATA", "FAULT", "Reset aborted: no active case.", "rose");
            return;
        }
        const { getFunctions, httpsCallable } = await import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js");
        const functionsInstance = getFunctions();
        const deleteDataCallable = httpsCallable(functionsInstance, "deleteUserData");
        const result = await deleteDataCallable({
            caseId: identity.caseId,
            projectId: identity.projectId,
            deleteAll: true
        });
        const data = result.data;
        if (data.success && data.accepted && data.operationId) {
            state.addConsoleLog?.("DATA", "RUNNING", "Workspace reset accepted by backend.", "gold");
            await monitorWorkspaceReset(data.operationId, operationOverlay);
        } else {
            operationOverlay.fail("Deletion returned unexpected result.");
            state.addConsoleLog?.("DATA", "FAULT", "Deletion returned unexpected result.", "rose");
        }
    } catch (err) {
        if (err?.workspaceResetHandled) return;
        const detail = err?.details?.code || err?.code || "UNKNOWN";
        operationOverlay.fail(`Deletion failed: ${err.message}`);
        state.addConsoleLog?.("DATA", "FAULT", `Deletion failed: ${err.message} [${detail}]`, "rose");
    } finally {
        _dataDeletionInProgress = false;
    }
}

function addResetRetryButton() {
    const overlayRoot = document.getElementById("chronos-operation-overlay");
    if (!overlayRoot) return;
    const controls = overlayRoot.querySelector(".chronos-operation-controls");
    if (!controls || controls.querySelector("[data-action='retry-reset']")) return;
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "chronos-operation-cancel";
    retry.dataset.action = "retry-reset";
    retry.setAttribute("aria-label", "Retry workspace reset");
    retry.innerHTML = '<i class="fa-solid fa-rotate-right"></i> Retry Reset';
    retry.addEventListener("click", () => {
        retry.remove();
        executeDataDeletion();
    });
    controls.prepend(retry);
}

function getUserLabel() {
    return (
        state.user?.displayName?.split(" ")[0] ||
        state.user?.email?.split("@")[0] ||
        "USER"
    ).toUpperCase();
}

function appendMsg(msgArea, text, isUser, citations) {
    const div = document.createElement("div");
    div.className = `ask-sherlock-msg ask-sherlock-msg--${isUser ? "user" : "assistant"}`;
    const label = isUser ? getUserLabel() : "SHERLOCK";
    const labelClass = isUser ? "ask-sherlock-msg-label-user" : "ask-sherlock-msg-label-sherlock";
    let html = `[<span class="${labelClass}">${label}</span>]: ${escapeHtml(text)}`;
    if (citations && citations.length > 0) {
        html += '<div class="ask-sherlock-citations"><span class="ask-sherlock-citations-label">Sources:</span>';
        for (const c of citations) {
            const cLabel = escapeHtml(c.title || c.artifactId || c.sourceId || "unknown");
            html += `<span class="ask-sherlock-citation" title="Artifact: ${escapeHtml(c.artifactId || "")}">${cLabel}</span>`;
        }
        html += '</div>';
    }
    div.innerHTML = html;
    msgArea.appendChild(div);
    msgArea.scrollTop = msgArea.scrollHeight;
}

function appendSynthesisResult(msgArea, synthesis) {
    if (!synthesis || !synthesis.summary) return;

    const lines = [];
    lines.push("Investigation complete.\n");
    lines.push(synthesis.summary);

    if (synthesis.confidence) {
        lines.push(`\nConfidence: ${synthesis.confidence.toUpperCase()}`);
    }

    if (synthesis.evidenceQuality) {
        lines.push(`Evidence quality: ${synthesis.evidenceQuality}`);
    }

    if (synthesis.keyFindings && synthesis.keyFindings.length > 0) {
        lines.push("\nKey findings:");
        for (const f of synthesis.keyFindings) {
            lines.push(`- ${f}`);
        }
    }

    if (synthesis.contradictions && synthesis.contradictions.length > 0) {
        lines.push("\nContradictions:");
        for (const c of synthesis.contradictions) {
            lines.push(`- ${c}`);
        }
    }

    if (synthesis.recommendations && synthesis.recommendations.length > 0) {
        lines.push("\nRecommended next steps:");
        for (const r of synthesis.recommendations) {
            lines.push(`- ${r}`);
        }
    }

    if (synthesis.conclusion) {
        lines.push(`\n${synthesis.conclusion}`);
    }

    appendMsg(msgArea, lines.join("\n"), false);
}

function subscribeToSynthesis(investigationId) {
    if (state._synthesisUnsub) {
        state._synthesisUnsub();
        state._synthesisUnsub = null;
    }
    if (!investigationId || !state.user) return;

    const ref = doc(db, "investigations", investigationId, "synthesis", "latest");

    state._synthesisUnsub = onSnapshot(ref, (snap) => {
        if (!snap.exists()) return;
        const data = snap.data();
        if (!data || !data.status) return;

        if (data.status === "complete") {
            if (state._synthesisInjected) return;
            state._synthesisInjected = true;

            const panel = document.getElementById("ask-sherlock-panel");
            if (!panel) return;
            const msgArea = panel.querySelector(".ask-sherlock-messages");
            if (!msgArea) return;

            appendSynthesisResult(msgArea, data);
            state.addConsoleLog?.("SYNTHESIS", "COMPLETE", "Investigation synthesis delivered.", "emerald");
        }

        if (data.status === "failed" || data.status === "error") {
            if (state._synthesisInjected) return;
            state._synthesisInjected = true;

            const panel = document.getElementById("ask-sherlock-panel");
            if (!panel) return;
            const msgArea = panel.querySelector(".ask-sherlock-messages");
            if (!msgArea) return;

            appendMsg(msgArea, "[SHERLOCK]: The investigation completed, but I could not assemble the final report. The recovered findings remain available.", false);
            state.addConsoleLog?.("SYNTHESIS", "FAILED", "Investigation synthesis failed.", "rose");
        }
    }, (error) => {
        state.addConsoleLog?.("SYNTHESIS", "FAULT", `Synthesis listener error: ${error.message}`, "rose");
    });
}

async function sendSherlockMessage(text) {
    const panel = document.getElementById("ask-sherlock-panel");
    if (!panel) return;

    const msgArea = panel.querySelector(".ask-sherlock-messages");
    const textarea = panel.querySelector(".ask-sherlock-textarea");
    const sendBtn = panel.querySelector(".ask-sherlock-send");
    if (!msgArea || !textarea || !sendBtn) return;

    const msg = text.trim();
    if (!msg) return;

    textarea.value = "";
    textarea.style.height = "auto";

    appendMsg(msgArea, msg, true);

    textarea.disabled = true;
    sendBtn.disabled = true;

    const thinking = document.createElement("div");
    thinking.className = "ask-sherlock-thinking";
    thinking.innerHTML = `<i class="fa-solid fa-spinner"></i> SHERLOCK is thinking...`;
    msgArea.appendChild(thinking);
    msgArea.scrollTop = msgArea.scrollHeight;

    try {
        const { getFunctions, httpsCallable } = await import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js");
        const functionsInstance = getFunctions();
        const sherlockChatCallable = httpsCallable(functionsInstance, "sherlockChat");
        const result = await sherlockChatCallable({
            message: msg,
            investigationId: state.investigationId || undefined,
            caseId: state.activeCaseId,
            projectId: state.projectId
        });
        const data = result.data || {};

        // Cache investigationId for subsequent requests
        if (data.investigationId) {
            state.investigationId = data.investigationId;
            subscribeToSynthesis(data.investigationId);
            state._investigationDrawer?.open(data.investigationId);
        }

        // Inject synthesis result on first discovery
        if (data.synthesis && !state._synthesisInjected) {
            state._synthesisInjected = true;
            appendSynthesisResult(msgArea, data.synthesis);
        }

        const reply = data.response || "I encountered an error processing your request.";
        thinking.remove();
        appendMsg(msgArea, reply, false, data.citations);
    } catch (err) {
        thinking.remove();
        const errMsg = err?.message || "unknown error";
        const errCode = err?.code || "unknown";
        console.error("[SHERLOCK_CHAT_ERROR]", { code: errCode, message: errMsg });
        state.addConsoleLog?.("CHAT", "ERROR", `sherlockChat callable failed: ${errCode} — ${errMsg}`, "rose");
        appendMsg(msgArea, `SHERLOCK encountered an error contacting the backend: ${errMsg}`, false);
    } finally {
        textarea.disabled = false;
        sendBtn.disabled = false;
        textarea.focus();
    }
}

function mountInvestigationWorkspace(panel) {
    if (!panel || state._investigationDrawer) return;
    state._investigationDrawer = mountInvestigationDrawer({
        chatPanel: panel,
        user: state.user,
        projectId: state.projectId,
        caseId: state.activeCaseId,
        onOpenEvidence(artifactId) {
            window.__sherlockActivateWorkspace?.("view-vaults");
            requestAnimationFrame(() => {
                const card = document.querySelector(`[data-artifact-id="${CSS.escape(artifactId)}"]`);
                card?.click();
            });
        },
        onInvestigationChange(investigationId) {
            state.investigationId = investigationId;
            subscribeToSynthesis(investigationId);
        }
    });
}

function renderAskSherlock() {
    const host = state.dashboardHostEl || state.dashboardPaneEl;
    if (!host) return;

    const briefingArea = host.querySelector("#mc-feed-body");
    if (!briefingArea) return;

    const existingPanel = host.querySelector("#ask-sherlock-panel");
    if (existingPanel) {
        mountInvestigationWorkspace(existingPanel);
        // Move panel after briefing content (or keep in place)
        return;
    }
    state.timelinePaneEl?.querySelectorAll("[data-open-evidence-id]").forEach((button) => {
        button.addEventListener("click", () => {
            const artifactId = button.dataset.openEvidenceId;
            if (!artifactId) return;
            window.__sherlockActivateWorkspace?.("view-vaults");
            requestAnimationFrame(() => {
                document.querySelector(`[data-artifact-id="${CSS.escape(artifactId)}"]`)?.click();
            });
        });
    });

    const panel = document.createElement("section");
    panel.id = "ask-sherlock-panel";
    panel.className = "ask-sherlock-panel";

    panel.innerHTML = `
        <div class="ask-sherlock-header">
            <span class="ask-sherlock-label">SHERLOCK</span>
            <span class="ask-sherlock-role">Investigation Console</span>
            <span class="ask-sherlock-status ask-sherlock-status--standby">Standing by</span>
            <button class="ask-sherlock-float-btn" title="Undock into floating window">Undock</button>
        </div>
        <div class="ask-sherlock-messages"><div class="ask-sherlock-msg ask-sherlock-msg--assistant">[<span class="ask-sherlock-msg-label-sherlock">SHERLOCK</span>]: Case file is open.\n\nOnce your workspace has been reconstructed, ask me about projects, files, conversations, people, or events. I'll investigate the evidence and show you what I find.</div></div>
        <div class="ask-sherlock-composer">
            <textarea class="ask-sherlock-textarea" rows="1" placeholder="Ask about the investigation..."></textarea>
            <button class="ask-sherlock-send"><i class="fa-solid fa-paper-plane"></i></button>
        </div>
    `;

    // Insert after the briefing content, inside the main column
    const activitySection = host.querySelector("#workspace-activity");
    if (activitySection?.parentNode) {
        activitySection.parentNode.insertBefore(panel, activitySection);
    } else {
        briefingArea.parentNode?.appendChild(panel);
    }

    initConsoleLayout(panel);
    mountInvestigationWorkspace(panel);

    const textarea = panel.querySelector(".ask-sherlock-textarea");
    const sendBtn = panel.querySelector(".ask-sherlock-send");

    function autoResize() {
        textarea.style.height = "auto";
        textarea.style.height = Math.min(textarea.scrollHeight, 120) + "px";
    }

    textarea.addEventListener("input", autoResize);

    textarea.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendSherlockMessage(textarea.value);
        }
    });

    sendBtn.addEventListener("click", () => {
        sendSherlockMessage(textarea.value);
    });
}

function renderAll() {
    renderHeaderMetrics();
    renderCaseStory();
    renderDashboard();
    renderCaseWorkspace();
    renderVault();
    renderExportsSelection();
    renderTimeline();
    renderAgentTerminal();
    renderAskSherlock();
    window.dispatchEvent(new CustomEvent("sherlock:chronos-state", {
        detail: {
            projectId: state.projectId,
            jobs: state.jobs.map((job) => ({ id: job.id, ...job.data() })),
            sources: state.sources.map((source) => ({ id: source.id, ...source.data() })),
            sourceSignals: state.sourceSignals.map((signal) => ({ id: signal.id, ...signal.data() })),
            artifacts: state.artifacts,
            timelineEvents: state.timelineEvents.map((event) => ({ id: event.id, ...event.data() }))
        }
    }));
}

function subscribeToData() {
    tearDown();

    if (!state.user) {
        renderAll();
        return;
    }

    state.unsubscribers.push(
        onSnapshot(query(
            collection(db, "jobs"),
            where("uid", "==", state.user.uid),
            where("projectId", "==", state.projectId)
        ), (snapshot) => {
            state.jobs = snapshot.docs;
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(
            query(
                collection(db, "users", state.user.uid, "projects", state.projectId, "sources"),
                orderBy("updatedAt", "desc")
            ),
            (snapshot) => {
                state.sources = snapshot.docs;
                state.activeUploads = snapshot.docs.map((doc) => {
                    const data = doc.data();
                    return {
                        id: doc.id,
                        fileName: data.fileName || doc.id,
                        status: data.status || "uploaded",
                        path: data.storagePath || ""
                    };
                });
                renderAll();
            },
            (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose")
        )
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "scanResults")), (snapshot) => {
            state.scanResults = snapshot.docs;
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "timelineEvents")), (snapshot) => {
            state.timelineEvents = snapshot.docs;
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "temporalSummaries")), (snapshot) => {
            state.temporalSummaries = snapshot.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "chronology_buckets")), (snapshot) => {
            state.chronologyBuckets = snapshot.docs;
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "candidateSessions")), (snapshot) => {
            state.candidateSessions = snapshot.docs;
            deriveAgentThoughts();
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "sourceSignals")), (snapshot) => {
            state.sourceSignals = snapshot.docs;
            renderAll();
        }, (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose"))
    );

    state.unsubscribers.push(
        onSnapshot(
            collection(db, "users", state.user.uid, "projects", state.projectId, "state"),
            (snapshot) => {
                const brief = snapshot.docs.find((d) => d.id === "recoveryBrief");
                state.recoveryBrief = brief ? brief.data() : null;
                deriveAgentThoughts();
                renderAll();
            },
            (error) => state.addConsoleLog?.("DASHBOARD", "FAULT", error.message, "rose")
        )
    );

    subscribeToAgentTelemetry();

    // Artifact store subscription
    const artifactUnsub = subscribeToArtifacts({
      db,
      uid: state.user.uid,
      projectId: state.projectId,
      sourceId: null,
      caseId: null,
      onChange: (artifacts, totals) => {
        state.artifacts = artifacts;
        state.artifactTotals = totals;
        renderAll();
      },
      onError: (error) => {
        console.error("Artifact subscription failed", error);
      }
    });
    state.unsubscribers.push(artifactUnsub);

    if (state.investigationId) {
        subscribeToSynthesis(state.investigationId);
    }

    state.addConsoleLog?.("DASHBOARD", "SYNCING", "Loading project ingestion loop.", "cyan");
    renderAll();
}

export function initDashboardSync({ dashboardPaneEl, vaultPaneEl, timelinePaneEl, chronosRecoveryPaneEl, configPaneEl, addConsoleLog }) {
    state.dashboardPaneEl = dashboardPaneEl;
    state.vaultPaneEl = vaultPaneEl;
    state.timelinePaneEl = timelinePaneEl;
    state.addConsoleLog = addConsoleLog;
    state.projectId = appConfig.projectId;

    window.__sherlockTemporalSummaries = function () {
        return state.temporalSummaries || [];
    };

    window.__sherlockIndexedCaseStats = function () {
        const artifactList = state.artifacts || [];
        const fileArtifacts = artifactList.filter((a) => {
            const t = String(a.type || "").toLowerCase();
            return t !== "conversation" && t !== "chat";
        });
        const times = artifactList
            .map((a) => {
                const raw = a.timestamp || a.createdAt || a.created;
                if (!raw) return 0;
                try {
                    const v = raw?.toDate ? raw.toDate().getTime() : Date.parse(raw);
                    return Number.isFinite(v) ? v : 0;
                } catch (_) { return 0; }
            })
            .filter((t) => t > 0)
            .sort((a, b) => a - b);
        const srcDoc = state.sources?.[0];
        return {
            artifacts: state.artifactTotals?.artifacts ?? artifactList.length ?? 0,
            conversations: state.artifactTotals?.conversations ?? 0,
            messages: state.artifactTotals?.messages ?? 0,
            characters: state.artifactTotals?.characters ?? 0,
            sources: (state.sources || []).length,
            timelineEvents: (state.timelineEvents || []).length,
            recoveredFiles: fileArtifacts.length,
            sourceName: srcDoc ? String(srcDoc.data?.().fileName || srcDoc.data?.().title || "") : "",
            warningCount: 0,
            dateRange: times.length ? { start: new Date(times[0]), end: new Date(times[times.length - 1]) } : null,
            caseId: state.activeCaseId,
            caseName: state.activeCaseName
        };
    };

    renderAll();

    const techToggle = document.getElementById("case-tech-toggle");
    const techBody = document.getElementById("case-tech-body");
    if (techToggle && techBody) {
        techToggle.addEventListener("click", () => {
            const expanded = techToggle.getAttribute("aria-expanded") !== "false";
            techToggle.setAttribute("aria-expanded", String(!expanded));
            techBody.hidden = expanded;
        });
    }

    return {
        setSession(user, tierInfo = {}) {
            state.user = user || null;
            state.projectId = tierInfo.projectId || state.projectId || appConfig.projectId;
            state.tierInfo = tierInfo || null;
            mountDashboardHeader();
            restoreActiveCase().finally(() => {
                // Case context has settled (active case validated/restored).
                // The lander's file-triggered login continuation waits for
                // this before releasing a pending File, so ingestion can
                // never route into a stale previous case.
                window.dispatchEvent(new CustomEvent("sherlock:case-context-ready", {
                    detail: { caseId: state.activeCaseId }
                }));
                subscribeToData();
            });
        },
        detach() {
            state.user = null;
            state.tierInfo = null;
            tearDown();
            mountDashboardHeader();
            renderAll();
        },
        createCase(name) {
            return createCase(name);
        },
        getActiveCaseId() {
            return state.activeCaseId;
        },
        /**
         * Clear the authoritative active-case context (state + persisted
         * identity) and re-render the header from the cleared state. Used by
         * the lander's file-triggered login continuation so a pending File is
         * never routed into a stale previous case.
         */
        clearActiveCaseContext() {
            clearActiveCaseSelection();
            mountDashboardHeader();
            renderAll();
        },
        getActiveProjectId() {
            return state.projectId;
        },
        getActiveCaseName() {
            return state.activeCaseName;
        },
        getArtifacts() {
            return [...state.artifacts];
        },
        getArtifactTotals() {
            return { ...state.artifactTotals };
        }
    };
}
