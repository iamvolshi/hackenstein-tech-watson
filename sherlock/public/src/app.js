import { appConfig } from "./config.js";
import { initAuth } from "./auth.js";
import { initNavigation, switchToWorkspace, switchToTab } from "./navigation.js";
import { uploadSourceFile, validateSourceFile } from "./uploader.js";
import { createUploadModal } from "./uploadModal.js";
import { initDashboardSync } from "./dashboardSync.js?v=20260810-ocme045";
import { createConsoleLogger, resetDropZone, showCasePrompt } from "./ui.js";
import { signInWithPopup } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js";
import { auth, googleProvider } from "./firebaseClient.js";
import { initChronosImportOverlay } from "./chronosImportOverlay.js";
import { createArtifactInventory } from "./artifactInventory.js";
import { welcomeModalState } from "./authBootstrapModel.js";
import { WATSON_CHECKOUT_RETURN_KEY, watsonCheckoutReturnIntent, CHECKOUT_RETURN_KEY, recoveryCheckoutReturnIntent } from "./checkoutReturnModel.js";
import { createTempusLivingExplorer } from "./tempusLivingExplorer.js";
import { createInvestigationNotifications } from "./investigationNotifications.js";
import { createInvestigationObservatory } from "./investigationObservatory.js";
import { createStudy } from "./study.js";
import { createTerminal } from "./terminal.js";
import { createDecisionLedger } from "./decisionLedger.js";
import { createResultsSummary } from "./resultsSummary.js";
import { createSherlockCompanion } from "./sherlockCompanion.js";
import { createInvestigationPlayback } from "./investigationPlayback.js";
import { enhanceDashboard } from "./dashboardEnhancer.js";
import { initNotificationSystem, notify } from "./notifications.js";
import { createCompletionBanner } from "./completionBanner.js";

const state = {
    currentUserId: null,
    currentProjectId: appConfig.projectId,
    currentUserEmail: null,
    userTier: "free",
    maxPreviewItems: 10
};

const elements = {
    welcomeModal: document.getElementById("welcome-modal"),
    closeModalBtn: document.getElementById("close-modal-btn"),
    loginBtn: document.getElementById("google-login-btn"),
    tierBadge: document.getElementById("tier-badge"),
    premiumGate: document.getElementById("premium-upsell-gate"),
    consoleFeed: document.getElementById("live-console-feed"),
    clearConsoleBtn: document.getElementById("clear-console-btn"),
    refreshTimelineBtn: document.getElementById("refresh-timeline-btn"),
    dashboardPane: document.getElementById("view-dashboard"),
    vaultPane: document.getElementById("vault-content"),
    inventoryRoot: document.getElementById("artifact-inventory-root"),
    timelinePane: document.getElementById("timeline-bucket-list"),
    chronosRecoveryPane: document.getElementById("view-chronos-recovery"),
    configPane: document.getElementById("view-config"),
    dropZone: document.getElementById("drop-zone"),
    fileInput: document.getElementById("file-input"),
    navButtons: document.querySelectorAll(".nav-link"),
    viewPanes: document.querySelectorAll(".view-pane"),
    workspaceTitle: document.getElementById("workspace-title"),
    navCollapseBtn: document.getElementById("nav-collapse-btn"),
    navToggleBtn: document.getElementById("nav-toggle-btn"),
    sherlockNav: document.getElementById("sherlock-nav"),
    uploadModal: document.getElementById("upload-modal"),
    uploadModalFileInput: document.getElementById("upload-modal-file-input")
};

const addConsoleLog = createConsoleLogger(elements.consoleFeed);

function privacyAccepted() {
    try {
        return localStorage.getItem(appConfig.privacyAcknowledgementKey) === "true";
    } catch (_) {
        return false;
    }
}

function setWelcomeModalVisible(visible, authenticated = false) {
    if (!elements.welcomeModal) return;
    elements.welcomeModal.classList.toggle("hidden", !visible);
    elements.welcomeModal.setAttribute("aria-hidden", visible ? "false" : "true");
    if (elements.closeModalBtn) {
        elements.closeModalBtn.textContent = authenticated ? "Continue to SHERLOCK" : "Continue with Google";
    }
}

function resolveWelcomeModal(user) {
    const modalState = welcomeModalState({
        authResolved: true,
        user,
        privacyAccepted: privacyAccepted()
    });
    document.body.classList.toggle("auth-pending", modalState.pending);
    // The welcome/privacy modal must never block the public landing's file
    // entry surfaces (drop + manual picker). It reappears once the user
    // leaves the landing for the workspace, where privacy acceptance and
    // (for signed-out users) the workspace sign-in contract belong.
    const landingActive = document.body.classList.contains("sherlock-landing-active");
    setWelcomeModalVisible(landingActive ? false : modalState.visible, Boolean(user));
}

const VIEW_ROUTE_MAP = {
    "view-dashboard":       { workspace: "ingestion",        tab: "case-overview" },
    "view-dropzone":        { workspace: "ingestion",        tab: "case-overview" },
    "view-console":         { workspace: "ingestion",        tab: "case-overview" },
    "view-artifact-inventory": { workspace: "ingestion",    tab: "case-inventory" },
    "view-observatory":     { workspace: "reports",      tab: "report-summary" },
    "view-decision-ledger": { workspace: "reports",      tab: "report-summary" },
    "view-vaults":          { workspace: "evidence",    tab: "evidence-view" },
    "view-chronos":         { workspace: "timeline",    tab: "inv-timeline" },
    "view-playback":        { workspace: "reports",      tab: "report-summary" },
    "view-reports":         { workspace: "reports",      tab: "report-reports" },
    "view-export":          { workspace: "exports",      tab: "exp-export" },
    "view-archive":         { workspace: "exports",      tab: "exp-archive" },
};

function activateWorkspaceView(targetId) {
    const route = VIEW_ROUTE_MAP[targetId];
    if (route) {
        switchToWorkspace(route.workspace);
        switchToTab(route.workspace, route.tab);
        return document.getElementById(`workspace-${route.workspace}`);
    }

    const navButton = Array.from(elements.navButtons).find((button) => button.dataset.target === targetId);
    if (navButton) {
        navButton.click();
    } else {
        document.querySelectorAll(".workspace-pane").forEach((p) => p.classList.add("hidden"));
        elements.viewPanes.forEach((p) => p.classList.add("hidden"));
        const targetPane = document.getElementById(targetId);
        if (targetPane) targetPane.classList.remove("hidden");
    }

    const pane = document.getElementById(targetId);
    if (pane) {
        if (!pane.hasAttribute("tabindex")) pane.setAttribute("tabindex", "-1");
        window.requestAnimationFrame(() => pane.focus({ preventScroll: true }));
        return pane;
    }
    navButton?.focus?.({ preventScroll: true });
    return navButton || null;
}

function isWatsonCheckoutReturnActive() {
    let saved = null;
    try { saved = JSON.parse(sessionStorage.getItem(WATSON_CHECKOUT_RETURN_KEY) || "null"); } catch (_) {}
    const intent = watsonCheckoutReturnIntent({
        search: window.location.search,
        saved,
        hash: window.location.hash || ""
    });
    return Boolean(intent && intent.checkout === "success");
}

function isRecoveryCheckoutReturnActive() {
    let saved = null;
    try { saved = JSON.parse(sessionStorage.getItem(CHECKOUT_RETURN_KEY) || "null"); } catch (_) {}
    const intent = recoveryCheckoutReturnIntent({
        search: window.location.search,
        saved
    });
    return Boolean(intent && intent.checkout === "success");
}

function routeCheckoutReturnToReports() {
    if (typeof window.sherlockExitLanding === "function") window.sherlockExitLanding();
    activateWorkspaceView("view-reports");
    investigationNotifications?.refreshWatsonEntitlement?.();
    investigationNotifications?.refreshWatsonGeneration?.();
    return true;
}

function routeCheckoutReturnToExports() {
    if (typeof window.sherlockExitLanding === "function") window.sherlockExitLanding();
    activateWorkspaceView("view-archive");
    return true;
}

const chronosImport = initChronosImportOverlay({
    onReturnMissionControl: () => {
        switchToWorkspace("evidence");
        switchToTab("evidence", "evidence-view");
    },
    onEnterPocketWatch: () => switchToWorkspace("timeline"),
    onViewResults: () => {
        switchToWorkspace("report");
        switchToTab("report", "report-summary");
        return true;
    }
});
window.__sherlockChronosOverlay = chronosImport;
// Case cognition readiness block (INDEXING workspace): live, read-only,
// zero-model projection of ingestion/Chronos/nouns/ERIE/summaries state.
import { initCaseCognitionStatus } from "./caseCognitionReadiness.js";
const caseCognitionStatus = initCaseCognitionStatus();
window.__sherlockCaseCognitionStatus = caseCognitionStatus;
const dashboardSync = initDashboardSync({
    dashboardPaneEl: elements.dashboardPane,
    vaultPaneEl: elements.vaultPane,
    timelinePaneEl: elements.timelinePane,
    addConsoleLog
});
const artifactInventory = createArtifactInventory({
    root: elements.inventoryRoot,
    getCaseId: () => dashboardSync.getActiveCaseId(),
    getProjectId: () => dashboardSync.getActiveProjectId()
});
const tempusLivingExplorer = createTempusLivingExplorer({
    root: document.getElementById("tempus-explorer-root"),
    getProjectId: () => dashboardSync.getActiveProjectId()
});
window.__sherlockTempusLivingExplorer = tempusLivingExplorer;
const investigationNotifications = createInvestigationNotifications({
    root: document.getElementById("reports-root"),
    navButton: document.querySelector('[data-tab="report-reports"]'),
    activateReports: () => activateWorkspaceView("view-reports"),
    openEvidence: (artifactId) => {
        activateWorkspaceView("view-vaults");
        window.requestAnimationFrame(() => document.querySelector(`[data-artifact-id="${CSS.escape(artifactId)}"]`)?.click());
    },
    getCaseId: () => dashboardSync.getActiveCaseId(),
    getProjectId: () => dashboardSync.getActiveProjectId()
});
const investigationObservatory = createInvestigationObservatory({
    root: document.getElementById("observatory-root"),
    openEvidence: (artifactId) => {
        activateWorkspaceView("view-vaults");
        window.requestAnimationFrame(() => document.querySelector(`[data-artifact-id="${CSS.escape(artifactId)}"]`)?.click());
    }
});
const study = createStudy({ root: document.getElementById("study-root") });
const terminal = createTerminal({ root: document.getElementById("terminal-root") });
const decisionLedger = createDecisionLedger({ root: document.getElementById("decision-ledger-root") });
const resultsSummary = createResultsSummary({ root: document.getElementById("results-summary-root") });
const sherlockCompanion = createSherlockCompanion({ root: document.getElementById("sherlock-companion-root") });
const investigationPlayback = createInvestigationPlayback({ root: document.getElementById("playback-root") });
const completionBanner = createCompletionBanner({
    root: document.getElementById("completion-banner"),
    completedReports: () => investigationNotifications.getReports?.() || []
});

window.__sherlockSelectInvestigation = study.subscribeInvestigation;
window.__sherlockSelectReport = investigationNotifications.openReport;
window.__sherlockActivateWorkspace = activateWorkspaceView;

const bannerRoot = document.getElementById("investigation-banner-root");
const dashboardEnhancer = enhanceDashboard({
    dashboardState: dashboardSync,
    bannerRoot
});

window.__sherlockEnhanceDashboard = () => {
    const host = document.querySelector(".mission-workspace-content");
    const container = host?.closest(".mission-workspace") || host?.parentElement;
    if (container) {
        dashboardEnhancer.addCaseCardsContainer(container);
        const invs = window.__sherlockInvestigations || [];
        dashboardEnhancer.renderCaseCards(container, invs);
    }
};

function syncLedgerScope() {
    const current = window.__sherlockCurrentData || {};
    const investigationId = current.investigation?.id;
    if (investigationId) {
        decisionLedger.subscribe(investigationId);
        return;
    }
    const activeProjectId = dashboardSync.getActiveProjectId?.();
    const uid = state.currentUserId;
    if (uid && activeProjectId && activeProjectId !== appConfig.projectId) {
        decisionLedger.subscribeProject({ userId: uid, projectId: activeProjectId });
    }
}

window.addEventListener("sherlock:investigation-change", (e) => {
    dashboardEnhancer.updateBanner(e.detail?.investigation || null);
    const investigationId = e.detail?.investigation?.id;
    syncLedgerScope();
    const currentData = window.__sherlockCurrentData || {};
    resultsSummary.setData(currentData || null);
    investigationPlayback.loadInvestigation(currentData);
});

window.addEventListener("sherlock:context-change", (e) => {
    const { workspace } = e.detail || {};
    if (workspace === "case" || workspace === "reports" || workspace === "investigation") {
        syncLedgerScope();
    }
});

window.addEventListener("sherlock:open-terminal", (e) => {
    const { specialist, investigationId } = e.detail || {};
    if (!specialist) return;
    const data = window.__sherlockCurrentData || {};
    const subtitle = document.getElementById("terminal-subtitle");
    if (subtitle) subtitle.textContent = `${specialist} investigation record`;
    terminal.open(specialist, data);
    activateWorkspaceView("view-terminal");
});

window.addEventListener("sherlock:tier-changed", function (e) {
  var tier = e.detail?.tier;
  if (!tier) return;
  state.userTier = tier;
  state.maxPreviewItems = tier === "premium" ? 999999 : tier === "admin" ? 999999 : 10;
  investigationNotifications.setTier(tier);
  if (typeof dashboardSync?.setSession === "function") {
    dashboardSync.setSession(auth?.currentUser, { tier: state.userTier, maxPreviewItems: state.maxPreviewItems });
  }
  addConsoleLog("TIER", "UPGRADED", "Tier changed to " + tier + ". Premium content unlocked.", "emerald");
});

window.addEventListener("sherlock:companion-context", (e) => {
    const ctx = e.detail || {};
    if (ctx.completed) {
        sherlockCompanion.setContext({
            workspace: "report",
            tab: "report-reports",
            caseId: dashboardSync.getActiveCaseId() || state.currentProjectId || null,
            projectId: state.currentProjectId,
            investigationId: ctx.reportId || null,
            selectedItem: null,
            investigation: { status: "complete" },
            data: {},
            bannerMessage: ctx.message || "Investigation complete. Review the report or ask questions about the findings."
        });
    } else {
        sherlockCompanion.setContext({
            workspace: "report",
            tab: "report-summary",
            caseId: dashboardSync.getActiveCaseId() || state.currentProjectId || null,
            projectId: state.currentProjectId,
            investigationId: null,
            selectedItem: null,
            investigation: null,
            data: {},
            bannerMessage: null
        });
    }
});

window.addEventListener("sherlock:context-change", (e) => {
    const { workspace, tab } = e.detail || {};
    const currentData = window.__sherlockCurrentData || {};
    const investigation = currentData.investigation || {};
    sherlockCompanion.setContext({
        workspace: workspace || "case",
        tab: tab || "case-overview",
        caseId: dashboardSync.getActiveCaseId() || state.currentProjectId || null,
        projectId: state.currentProjectId,
        investigationId: investigation.id || null,
        selectedItem: null,
        investigation,
        data: currentData,
    });
});

document.getElementById("terminal-back-btn")?.addEventListener("click", () => {
    activateWorkspaceView("view-study");
    terminal.close();
});
document.getElementById("refresh-tempus-landing-btn")?.addEventListener("click", () => tempusLivingExplorer.refresh());
document.getElementById("refresh-ledger-btn")?.addEventListener("click", () => decisionLedger.refresh());

window.addEventListener("sherlock:playback-step", (e) => {
    const { event: pbEvent } = e.detail || {};
    if (!pbEvent) return;

    const pbTs = pbEvent.timestamp;
    if (pbTs) {
        const ts = typeof pbTs?.toMillis === "function" ? pbTs.toMillis() : (typeof pbTs === "number" ? pbTs : null);
        if (ts) {
            const timelineEl = document.getElementById("timeline-bucket-list");
            if (timelineEl) {
                const rows = timelineEl.querySelectorAll("[data-event-ts]");
                for (const row of rows) {
                    const rowTs = parseInt(row.dataset.eventTs, 10);
                    if (Math.abs(rowTs - ts) < 60000) {
                        row.scrollIntoView({ behavior: "smooth", block: "center" });
                        row.classList.add("playback-highlight");
                        setTimeout(() => row.classList.remove("playback-highlight"), 1200);
                        break;
                    }
                }
            }
        }
    }

    const tech = pbEvent.technical || {};
    const artifactIds = tech.artifactIds || [];
    if (artifactIds.length) {
        const evBody = document.getElementById("mc-evidence-body");
        if (evBody) {
            const items = evBody.querySelectorAll("[data-artifact-id]");
            for (const item of items) {
                if (artifactIds.includes(item.dataset.artifactId)) {
                    item.classList.add("playback-highlight");
                    setTimeout(() => item.classList.remove("playback-highlight"), 1200);
                }
            }
        }
    }
});

window.addEventListener("sherlock:playback-state", () => {});

function initWelcomeModal() {
    if (!elements.welcomeModal || !elements.closeModalBtn) return;
    // When the user leaves the public landing, re-resolve the welcome modal
    // so privacy acceptance (and the workspace sign-in contract) still run.
    new MutationObserver(() => {
        if (document.body.classList.contains("sherlock-landing-active")) return;
        resolveWelcomeModal(auth.currentUser);
    }).observe(document.body, { attributes: true, attributeFilter: ["class"] });

    elements.closeModalBtn.addEventListener("click", async () => {
        try {
            localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
        } catch (_) {}
        setWelcomeModalVisible(false, Boolean(auth.currentUser));
        addConsoleLog("SYSTEM", "INITIALIZED", "Privacy parameters accepted.", "cyan");
        if (!auth.currentUser) {
            try {
                await signInWithPopup(auth, googleProvider);
            } catch (err) {
                addConsoleLog("AUTH", "REJECTED", err.message, "rose");
                resolveWelcomeModal(null);
            }
        }
    });
}

/**
 * Shared file ingestion entry point. The manual file picker, the workspace
 * drop zone, and the lander drop all converge here — one validation, one
 * upload path. Returns { ok, reason } for the caller's bookkeeping.
 */
async function handleSelectedFile(file) {
    if (!state.currentUserId) {
        addConsoleLog("SECURITY", "BLOCKED", "Upload rejected — no authenticated session.", "rose");
        notify({ type: "error", title: "Sign in required", message: "Sign in before adding evidence.", duration: 6000 });
        return { ok: false, reason: "auth" };
    }
    try {
        validateSourceFile(file);
    } catch (error) {
        addConsoleLog("ERROR", "UPLOAD_FAILED", error.message, "rose");
        notify({ type: "error", title: "Unsupported file type", message: file.name + " cannot be added to the case. Choose a supported evidence format.", duration: 6000 });
        return { ok: false, reason: "validation" };
    }
    if (!dashboardSync.getActiveCaseId()) {
        const caseResult = await showCasePrompt(addConsoleLog);
        if (!caseResult) return { ok: false, reason: "cancelled" };
        const created = await dashboardSync.createCase(caseResult.name);
        if (!created) return { ok: false, reason: "case_failed" };
        state.currentProjectId = created.projectId;
    } else {
        state.currentProjectId = dashboardSync.getActiveProjectId();
    }
    try {
        await uploadSourceFile({
            file,
            state,
            dropZone: elements.dropZone,
            addConsoleLog,
            caseId: dashboardSync.getActiveCaseId(),
            ingestion: chronosImport
        });
        return { ok: true };
    } catch (err) {
        addConsoleLog("ERROR", "UPLOAD_FAILED", err.message || "Unknown upload error", "rose");
        resetDropZone(elements.dropZone);
        return { ok: false, reason: "upload" };
    }
}

function processFileBatch(files) {
    const list = Array.from(files || []);
    if (!list.length) return;
    let succeeded = 0, failed = 0;
    const run = async () => {
        for (const file of list) {
            const result = await handleSelectedFile(file);
            if (result.ok) succeeded++; else failed++;
        }
        if (list.length > 1) {
            if (failed > 0) {
                notify({ type: "warning", title: "Some evidence could not be added", message: succeeded + " of " + list.length + " files were accepted. Review the failed file and try again.", duration: 8000 });
            } else {
                notify({ type: "success", title: "Evidence received", message: succeeded + " files were added to the case.", duration: 5000 });
            }
            addConsoleLog("INTAKE", "SUMMARY", succeeded + " of " + list.length + " files uploaded successfully." + (failed ? " " + failed + " could not be processed." : ""), failed ? "amber" : "emerald");
        }
    };
    run();
}

function initDropZone() {
    const { dropZone, fileInput } = elements;
    if (!dropZone || !fileInput) return;

    ["dragenter", "dragover"].forEach((eventName) => {
        dropZone.addEventListener(eventName, (event) => {
            event.preventDefault();
            dropZone.classList.add("drag-over");
        });
    });

    ["dragleave", "drop"].forEach((eventName) => {
        dropZone.addEventListener(eventName, (event) => {
            event.preventDefault();
            dropZone.classList.remove("drag-over");
        });
    });

    dropZone.addEventListener("drop", (event) => {
        processFileBatch(event.dataTransfer?.files || []);
    });

    dropZone.addEventListener("click", () => fileInput.click());

    dropZone.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            fileInput.click();
        }
    });

    fileInput.addEventListener("change", () => {
        processFileBatch(fileInput.files || []);
        fileInput.value = "";
    });
}

function initConsoleControls() {
    if (!elements.clearConsoleBtn || !elements.consoleFeed) return;
    elements.clearConsoleBtn.addEventListener("click", () => {
        elements.consoleFeed.innerHTML = "";
        addConsoleLog("SYSTEM", "CLEARED", "Console feed reset.", "slate");
    });
}

function initTimelineSync() {
    if (!elements.refreshTimelineBtn) return;
    elements.refreshTimelineBtn.addEventListener("click", () => {
        addConsoleLog("SYSTEM", "SYNC_REQUESTED", "Manual timeline sync triggered.", "cyan");
    });
}

function initNavCollapse() {
    const { navCollapseBtn, navToggleBtn, sherlockNav } = elements;
    if (!sherlockNav) return;

    function toggleNav() {
        sherlockNav.classList.toggle("is-collapsed");
        const isCollapsed = sherlockNav.classList.contains("is-collapsed");
        if (navCollapseBtn) {
            navCollapseBtn.setAttribute("aria-label", isCollapsed ? "Expand navigation" : "Collapse navigation");
            navCollapseBtn.title = isCollapsed ? "Expand navigation" : "Collapse navigation";
        }
    }

    if (navCollapseBtn) navCollapseBtn.addEventListener("click", toggleNav);
    if (navToggleBtn) navToggleBtn.addEventListener("click", toggleNav);
}

initWelcomeModal();
initNotificationSystem(document.getElementById("notification-viewport"));

window.addEventListener("sherlock:google-signin", async () => {
    if (auth.currentUser) {
        if (isWatsonCheckoutReturnActive()) {
            routeCheckoutReturnToReports();
            return;
        }
        if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
        return;
    }
    try {
        localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    } catch (_) {}
    addConsoleLog("AUTH", "PENDING", "Opening Google sign-in...", "cyan");
    try {
        await signInWithPopup(auth, googleProvider);
        window.__sherlockSignedIn = Boolean(auth.currentUser);
        if (isWatsonCheckoutReturnActive()) {
            routeCheckoutReturnToReports();
            return;
        }
        if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
    } catch (error) {
        addConsoleLog("AUTH", "REJECTED", error.message, "rose");
    }
});

// Lander drops converge on the same validated ingestion entry as the picker.
window.addEventListener("sherlock:ingest-file", (event) => {
    const files = event.detail?.files || [];
    if (!files.length) return;
    processFileBatch(files);
});

// File-triggered login continuation: a File provided BEFORE authentication is
// released only now — after the case context has settled — and a stale
// previous case is cleared first so the File lands in a fresh case through
// the shared ingestion entry. Never the case active before authentication.
window.addEventListener("sherlock:lander-pending-file", (event) => {
    const file = event.detail?.file;
    if (!file) return;
    try {
        dashboardSync.clearActiveCaseContext?.();
    } catch (_) {}
    window.dispatchEvent(new CustomEvent("sherlock:ingest-file", {
        detail: { files: [file], source: "lander" }
    }));
});

document.body.addEventListener("sherlock:create-case", async () => {
    if (!state.currentUserId) {
        addConsoleLog("AUTH", "BLOCKED", "Link Google before creating a case.", "amber");
        return;
    }
    const caseResult = await showCasePrompt(addConsoleLog);
    if (!caseResult) return;
    const created = await dashboardSync.createCase(caseResult.name);
    if (!created) return;
    state.currentProjectId = created.projectId;
    addConsoleLog("CASE", "CREATED", "Case \"" + (caseResult.name || created.caseId) + "\" created.", "emerald");
    notify({ type: "success", title: "Case created", message: "Add evidence to begin the investigation.", duration: 5000, action: { label: "Add evidence", callback: function() { document.getElementById("drop-zone")?.click(); } } });
});

initNavigation(elements);
initNavCollapse();
initAuth({
    state,
    loginBtn: elements.loginBtn,
    tierBadge: elements.tierBadge,
    premiumGate: elements.premiumGate,
    addConsoleLog,
    onSessionChanged: (user, tierInfo) => {
        window.__sherlockSignedIn = Boolean(user);
        resolveWelcomeModal(user);
        if (!user) {
            dashboardSync.detach?.();
            artifactInventory.setSession(null);
            investigationNotifications.setSession(null, null);
            investigationObservatory.setSession(null);
            study.setSession(null);
            decisionLedger.setSession(null);
            resultsSummary.setData(null);
            sherlockCompanion.setSession(null);
            tempusLivingExplorer.refresh();
            if (typeof window.sherlockReturnHome === "function") window.sherlockReturnHome();
            return;
        }

        dashboardSync.setSession(user, tierInfo);
        artifactInventory.setSession(user);
        investigationNotifications.setSession(user, tierInfo);
        investigationObservatory.setSession(user);
        study.setSession(user);
        decisionLedger.setSession(user);
        resultsSummary.setData(window.__sherlockCurrentData || null);
        sherlockCompanion.setSession(user);
        tempusLivingExplorer.refresh();

        const urlView = new URLSearchParams(window.location.search).get("view");
        if (urlView) {
            const REDIRECT_MAP = {
                "archive": "view-artifact-inventory",
                "reports": "view-reports",
                "observatory": "view-observatory",
                "study": "view-study",
                "ledger": "view-decision-ledger",
                "evidence": "view-vaults",
                "timeline": "view-chronos",
            };
            activateWorkspaceView(REDIRECT_MAP[urlView] || `view-${urlView}`);
        }
        if (isWatsonCheckoutReturnActive()) {
            routeCheckoutReturnToReports();
        } else if (isRecoveryCheckoutReturnActive()) {
            routeCheckoutReturnToExports();
        }
    }
});
initDropZone();
initConsoleControls();
initTimelineSync();
resetDropZone(elements.dropZone);

const uploadModal = createUploadModal({
    onUpload: async (files) => {
        const projectId = dashboardSync.getActiveProjectId();
        if (!projectId) {
            addConsoleLog("SECURITY", "BLOCKED", "Cannot upload — no active case. Create a case first.", "rose");
            return;
        }
        let succeeded = 0, failed = 0;
        for (const file of files) {
            try {
                await uploadSourceFile({
                    file,
                    state,
                    dropZone: elements.dropZone,
                    addConsoleLog,
                    caseId: dashboardSync.getActiveCaseId(),
                    ingestion: chronosImport
                });
                succeeded++;
            } catch (err) {
                failed++;
            }
        }
        if (files.length > 1) {
            const type = failed === files.length ? "error" : "warning";
            notify({
                type,
                title: failed === files.length ? "Upload failed" : "Upload incomplete",
                message: succeeded + " of " + files.length + " files succeeded." + (failed ? " " + failed + " failed." : ""),
                duration: 6000
            });
        }
    },
    onCancel: (reason) => {
        if (reason === "back") {
            addConsoleLog("INTAKE", "CANCELLED", "Upload cancelled — Back pressed.", "slate");
        }
    },
    getCaseName: () => dashboardSync.getActiveCaseId(),
    addConsoleLog
});

document.body.addEventListener("sherlock:open-upload-modal", () => uploadModal?.open());
document.body.addEventListener("sherlock:add-files-to-upload-modal", (e) => {
    const files = e?.detail?.files;
    if (files && uploadModal) {
        if (!uploadModal.isOpen()) uploadModal.open();
        uploadModal.addFiles(files);
    }
});

window.__sherlockUploadModal = uploadModal;

addConsoleLog("INIT", "WAITING", "Nodes online.", "slate");
