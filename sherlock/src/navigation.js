const WORKSPACE_TO_LABEL = Object.freeze({
    ingestion: "INGESTION",
    evidence: "EVIDENCE",
    timeline: "TIMELINE",
    reports: "REPORTS",
    exports: "EXPORTS"
});

const LABEL_TO_WORKSPACE = Object.freeze({
    INGESTION: "ingestion",
    INDEXING: "ingestion",
    EVIDENCE: "evidence",
    TIMELINE: "timeline",
    REPORTS: "reports",
    EXPORTS: "exports"
});

const LEGACY_WORKSPACE_ALIASES = Object.freeze({
    case: "ingestion",
    report: "reports",
    export: "exports"
});

export const WORKSPACE_LABELS = Object.freeze(Object.assign({}, WORKSPACE_TO_LABEL));
export const NAVIGABLE_WORKSPACES = Object.freeze(["ingestion", "evidence", "timeline", "reports", "exports"]);

const DEFAULT_WORKSPACE = "ingestion";
const DEFAULT_WORKSPACE_LABEL = "INGESTION";

function readWorkspaceFromUrl() {
    if (typeof window === "undefined") return null;
    const hash = window.location.hash || "";
    const match = hash.match(/workspace=([a-zA-Z]+)/);
    if (match) {
        const workspaceId = match[1].toLowerCase();
        const mappedWorkspace = LABEL_TO_WORKSPACE[workspaceId.toUpperCase()];
        if (mappedWorkspace) return mappedWorkspace;
        if (LEGACY_WORKSPACE_ALIASES[workspaceId]) return LEGACY_WORKSPACE_ALIASES[workspaceId];
        if (LABEL_TO_WORKSPACE[LABEL_TO_WORKSPACE[workspaceId]]) return LABEL_TO_WORKSPACE[LABEL_TO_WORKSPACE[workspaceId]];
        if (WORKSPACE_TO_LABEL[workspaceId]) return workspaceId;
    }
    const params = new URLSearchParams(window.location.search || "");
    const value = (params.get("workspace") || params.get("view") || "").toLowerCase();
    if (!value) return null;
    if (LABEL_TO_WORKSPACE[value.toUpperCase()]) return LABEL_TO_WORKSPACE[value.toUpperCase()];
    if (LEGACY_WORKSPACE_ALIASES[value]) return LEGACY_WORKSPACE_ALIASES[value];
    if (WORKSPACE_TO_LABEL[value]) return value;
    return null;
}

function writeWorkspaceToUrl(workspaceId, { replace = false } = {}) {
    if (typeof window === "undefined") return;
    const label = WORKSPACE_TO_LABEL[workspaceId] || workspaceId;
    const hash = `#workspace=${label.toLowerCase()}`;
    const currentHash = window.location.hash || "";
    if (currentHash === hash) return;
    if (replace) {
        window.history.replaceState({ workspace: workspaceId }, "", `${window.location.pathname}${window.location.search}${hash}`);
    } else {
        window.history.pushState({ workspace: workspaceId }, "", `${window.location.pathname}${window.location.search}${hash}`);
    }
}

function makeReportsBandButton(label, icon, variant) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "reports-action-band-btn" + (variant ? " reports-action-band-btn--" + variant : "");
    btn.innerHTML = `<i class="${icon}"></i><span>${label}</span>`;
    return btn;
}

let watsonEntitlementReady = false;
let watsonGenerationActive = false;
let watsonGenerationComplete = false;
let watsonGenerationFailed = false;

function renderReportsActions(host, tabId) {
    host.replaceChildren();
    if (tabId === "report-reports") {
        if (watsonEntitlementReady) {
            if (watsonGenerationComplete) {
                const viewExportsBtn = makeReportsBandButton("View Exports", "fa-solid fa-box-archive", "primary");
                viewExportsBtn.addEventListener("click", () => {
                    switchToWorkspace("exports");
                    switchToTab("exports", "exp-export");
                });
                const backBtn = makeReportsBandButton("Back to SHERLOCK Summary", "fa-solid fa-arrow-left");
                backBtn.addEventListener("click", () => {
                    switchToTab("reports", "report-summary");
                });
                host.append(viewExportsBtn, backBtn);
                return;
            }
            if (watsonGenerationActive) {
                const generatingBtn = makeReportsBandButton("Generating", "fa-solid fa-spinner fa-spin", "primary");
                generatingBtn.disabled = true;
                generatingBtn.title = "WATSON report generation is in progress.";
                const backBtn = makeReportsBandButton("Back to SHERLOCK Summary", "fa-solid fa-arrow-left");
                backBtn.addEventListener("click", () => {
                    switchToTab("reports", "report-summary");
                });
                host.append(generatingBtn, backBtn);
                return;
            }
            if (watsonGenerationFailed) {
                const retryBtn = makeReportsBandButton("Retry WATSON Report", "fa-solid fa-rotate-right", "primary");
                retryBtn.addEventListener("click", () => {
                    window.dispatchEvent(new CustomEvent("sherlock:watson-generate"));
                });
                const backBtn = makeReportsBandButton("Back to SHERLOCK Summary", "fa-solid fa-arrow-left");
                backBtn.addEventListener("click", () => {
                    switchToTab("reports", "report-summary");
                });
                host.append(retryBtn, backBtn);
                return;
            }
            const generateBtn = makeReportsBandButton("Generate WATSON Report", "fa-solid fa-brain", "primary");
            generateBtn.addEventListener("click", () => {
                window.dispatchEvent(new CustomEvent("sherlock:watson-generate"));
            });
            const backBtn = makeReportsBandButton("Back to SHERLOCK Summary", "fa-solid fa-arrow-left");
            backBtn.addEventListener("click", () => {
                switchToTab("reports", "report-summary");
            });
            host.append(generateBtn, backBtn);
            return;
        }
        const watsonBtn = makeReportsBandButton("Call WATSON", "fa-solid fa-brain", "primary");
        watsonBtn.addEventListener("click", () => {
            window.dispatchEvent(new CustomEvent("sherlock:watson-checkout"));
        });
        const backBtn = makeReportsBandButton("Back to SHERLOCK Summary", "fa-solid fa-arrow-left");
        backBtn.addEventListener("click", () => {
            switchToTab("reports", "report-summary");
        });
        host.append(watsonBtn, backBtn);
        return;
    }
    const openBtn = makeReportsBandButton("Open Evidence", "fa-solid fa-box-archive");
    openBtn.addEventListener("click", () => {
        switchToWorkspace("evidence");
        switchToTab("evidence", "evidence-view");
    });
    const watsonBtn = makeReportsBandButton("WATSON Report", "fa-solid fa-brain", "primary");
    watsonBtn.addEventListener("click", () => {
        switchToTab("reports", "report-reports");
    });
    host.append(openBtn, watsonBtn);
}

function syncWatsonEntitlementFromWindow() {
    watsonEntitlementReady = window.__sherlockWatsonEntitlement === true;
}

function syncWatsonGenerationFromWindow() {
    watsonGenerationActive = window.__sherlockWatsonGenerating === true;
    watsonGenerationComplete = window.__sherlockWatsonGenerationStatus === "complete";
    watsonGenerationFailed = window.__sherlockWatsonGenerationStatus === "failed";
}

function initReportsTabs() {
    const workspace = document.querySelector('#workspace-reports');
    if (!workspace) return;

    const summaryTab = workspace.querySelector('[data-tab="report-summary"]');
    const reportTab = workspace.querySelector('[data-tab="report-reports"]');
    if (summaryTab) summaryTab.textContent = "SHERLOCK Summary";
    if (reportTab) reportTab.textContent = "WATSON Report";

    const tabBar = workspace.querySelector(".workspace-tab-bar");
    const tabContent = workspace.querySelector(".workspace-tab-content");
    if (!tabBar || !tabContent || tabBar.querySelector(".reports-tab-actions")) return;

    // Action buttons live inside the same row as the tabs (right-aligned).
    const actionsHost = document.createElement("div");
    actionsHost.className = "reports-tab-actions";
    tabBar.appendChild(actionsHost);

    syncWatsonEntitlementFromWindow();
    syncWatsonGenerationFromWindow();
    const activeTab = workspace.querySelector(".workspace-tab.is-active");
    renderReportsActions(actionsHost, activeTab?.dataset.tab || "report-summary");

    tabBar.addEventListener("click", (e) => {
        const tabBtn = e.target.closest(".workspace-tab");
        if (!tabBtn) return;
        syncWatsonEntitlementFromWindow();
        syncWatsonGenerationFromWindow();
        renderReportsActions(actionsHost, tabBtn.dataset.tab);
    });

    window.addEventListener("sherlock:watson-entitlement", () => {
        syncWatsonEntitlementFromWindow();
        const activeTabBtn = workspace.querySelector(".workspace-tab.is-active");
        if (activeTabBtn?.dataset.tab === "report-reports") {
            renderReportsActions(actionsHost, "report-reports");
        }
    });

    window.addEventListener("sherlock:watson-generation", () => {
        syncWatsonEntitlementFromWindow();
        syncWatsonGenerationFromWindow();
        const activeTabBtn = workspace.querySelector(".workspace-tab.is-active");
        if (activeTabBtn?.dataset.tab === "report-reports") {
            renderReportsActions(actionsHost, "report-reports");
        }
    });
}

export function initNavigation({ navButtons, viewPanes, workspaceTitle }) {
    const workspaceButtons = document.querySelectorAll("[data-workspace]");
    const workspaceViews = document.querySelectorAll(".workspace-view");
    const indexingButton = document.querySelector('[data-workspace="ingestion"]');
    if (indexingButton) {
        indexingButton.dataset.title = "INDEXING";
        const indexingLabel = indexingButton.querySelector(".nav-label");
        if (indexingLabel) indexingLabel.textContent = "INDEXING";
    }

    const hideAllViews = () => {
        workspaceViews.forEach((view) => view.classList.add("hidden"));
    };

    const setActiveView = (targetId) => {
        document.body.dataset.activeView = targetId || "workspace-ingestion";
    };

    let suppressUrlSync = false;

    const syncFromUrl = () => {
        const workspaceId = readWorkspaceFromUrl();
        if (!workspaceId) return false;
        const btn = document.querySelector(`[data-workspace="${workspaceId}"]`);
        if (!btn) return false;
        suppressUrlSync = true;
        try {
            btn.click();
        } finally {
            suppressUrlSync = false;
        }
        return true;
    };

    window.addEventListener("popstate", () => {
        syncFromUrl();
    });

    const switchWorkspace = (workspaceId) => {
        navButtons.forEach((btn) => btn.classList.remove("active"));
        const activeBtn = document.querySelector(`[data-workspace="${workspaceId}"], [data-target="${workspaceId}"]`);
        activeBtn?.classList.add("active");

        hideAllViews();

        const workspaceView = document.getElementById(`workspace-${workspaceId}`);
        if (workspaceView) {
            workspaceView.classList.remove("hidden");
            setActiveView(`workspace-${workspaceId}`);
            if (workspaceTitle) {
                workspaceTitle.textContent = activeBtn?.dataset?.title || workspaceId;
            }
            if (!suppressUrlSync && activeBtn?.dataset?.workspace) {
                writeWorkspaceToUrl(workspaceId);
            }
            return;
        }

        const toolView = document.getElementById(workspaceId);
        if (toolView) {
            toolView.classList.remove("hidden");
            setActiveView(workspaceId);
            if (workspaceTitle) {
                workspaceTitle.textContent = activeBtn?.dataset?.title || workspaceId;
            }
            if (!suppressUrlSync) {
                writeWorkspaceToUrl(workspaceId);
            }
        }
    };

    const setActiveTab = (workspaceId, tabId) => {
        const workspacePane = document.getElementById(`workspace-${workspaceId}`);
        if (!workspacePane) return;

        workspacePane.querySelectorAll(".workspace-tab").forEach((tab) => {
            const isActive = tab.dataset.tab === tabId;
            tab.classList.toggle("is-active", isActive);
            tab.setAttribute("aria-selected", isActive ? "true" : "false");
        });

        workspacePane.querySelectorAll(".tab-pane").forEach((pane) => {
            pane.classList.add("hidden");
        });

        const targetPane = document.getElementById(`tab-${tabId}`);
        if (targetPane) {
            targetPane.classList.remove("hidden");
        }
    };

    workspaceButtons.forEach((button) => {
        button.addEventListener("click", () => {
            const workspaceId = button.dataset.workspace;
            switchWorkspace(workspaceId);

            const defaultTab = document.querySelector(`#workspace-${workspaceId} .workspace-tab.is-active`);
            if (defaultTab) {
                setActiveTab(workspaceId, defaultTab.dataset.tab);
                window.dispatchEvent(new CustomEvent("sherlock:context-change", {
                    detail: { workspace: workspaceId, tab: defaultTab.dataset.tab },
                }));
            }
        });
    });

    initReportsTabs();

    navButtons.forEach((button) => {
        if (button.dataset.workspace) return;

        button.addEventListener("click", () => {
            const targetId = button.dataset.target;
            if (!targetId) return;

            hideAllViews();

            navButtons.forEach((btn) => btn.classList.remove("active"));
            button.classList.add("active");

            const targetView = document.getElementById(targetId);
            if (targetView) {
                targetView.classList.remove("hidden");
                setActiveView(targetId);
                if (workspaceTitle) {
                    workspaceTitle.textContent = button.dataset.title || button.textContent.trim();
                }
            }
        });
    });

    document.querySelectorAll(".workspace-tab-bar").forEach((tabBar) => {
        tabBar.addEventListener("click", (e) => {
            const tabBtn = e.target.closest(".workspace-tab");
            if (!tabBtn) return;

            const workspaceView = tabBtn.closest(".workspace-view");
            if (!workspaceView) return;

            const workspaceId = workspaceView.id.replace("workspace-", "");
            setActiveTab(workspaceId, tabBtn.dataset.tab);
            window.dispatchEvent(new CustomEvent("sherlock:context-change", {
                detail: { workspace: workspaceId, tab: tabBtn.dataset.tab },
            }));
        });
    });

    let restoredFromUrl = syncFromUrl();

    const activeWorkspaceBtn = document.querySelector("[data-workspace].active, [data-target].active");
    if (!restoredFromUrl && activeWorkspaceBtn) {
        if (activeWorkspaceBtn.dataset.workspace) {
            switchWorkspace(activeWorkspaceBtn.dataset.workspace);
        } else {
            const targetId = activeWorkspaceBtn.dataset.target;
            const targetPane = document.getElementById(targetId);
            if (targetPane) targetPane.classList.remove("hidden");
            setActiveView(targetId);
        }
    }

    if (!restoredFromUrl && !activeWorkspaceBtn) {
        switchWorkspace(DEFAULT_WORKSPACE);
        writeWorkspaceToUrl(DEFAULT_WORKSPACE, { replace: true });
    }
}

export function switchToWorkspace(workspaceId) {
    if (workspaceId === "investigation") {
        workspaceId = "reports";
    }
    if (workspaceId === "case") {
        workspaceId = "ingestion";
    }
    if (workspaceId === "report") {
        workspaceId = "reports";
    }
    if (workspaceId === "export") {
        workspaceId = "exports";
    }
    const btn = document.querySelector(`[data-workspace="${workspaceId}"]`);
    btn?.click();
    window.dispatchEvent(new CustomEvent("sherlock:context-change", {
        detail: { workspace: workspaceId },
    }));
}

export function navigateToDefaultWorkspace() {
    switchToWorkspace(DEFAULT_WORKSPACE);
}

export function switchToTab(workspaceId, tabId) {
    const workspacePane = document.getElementById(`workspace-${workspaceId}`);
    if (!workspacePane) return;
    const tabBtn = workspacePane.querySelector(`[data-tab="${tabId}"]`);
    tabBtn?.click();
    window.dispatchEvent(new CustomEvent("sherlock:context-change", {
        detail: { workspace: workspaceId, tab: tabId },
    }));
}

export function switchToTool(targetId) {
    const btn = document.querySelector(`[data-target="${targetId}"]`);
    btn?.click();
}
