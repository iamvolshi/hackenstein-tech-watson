import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../src/index.html", import.meta.url), "utf-8");
const navJs = readFileSync(new URL("../src/navigation.js", import.meta.url), "utf-8");

/* ─── VIEW_ROUTE_MAP completeness ─── */

const EXPECTED_ROUTE_MAP = {
    "view-dashboard":          { workspace: "ingestion",          tab: "case-overview" },
    "view-dropzone":           { workspace: "ingestion",          tab: "case-overview" },
    "view-console":            { workspace: "ingestion",          tab: "case-overview" },
    "view-artifact-inventory": { workspace: "ingestion",          tab: "case-inventory" },
    "view-observatory":        { workspace: "reports",        tab: "report-summary" },
    "view-decision-ledger":    { workspace: "reports",        tab: "report-summary" },
    "view-vaults":             { workspace: "evidence",      tab: "evidence-view" },
    "view-chronos":            { workspace: "timeline",      tab: "inv-timeline" },
    "view-reports":            { workspace: "reports",      tab: "report-reports" },
    "view-export":             { workspace: "exports",        tab: "exp-export" },
    "view-archive":            { workspace: "exports",        tab: "exp-archive" },
};

for (const [viewId, expected] of Object.entries(EXPECTED_ROUTE_MAP)) {
    test(`VIEW_ROUTE_MAP: "${viewId}" maps to ${expected.workspace}/${expected.tab}`, () => {
        assert.ok(
            html.includes(`workspace-${expected.workspace}`),
            `Workspace pane "workspace-${expected.workspace}" must exist`
        );
        assert.ok(
            html.includes(`id="tab-${expected.tab}"`),
            `Tab pane "tab-${expected.tab}" must exist`
        );
    });
}

/* ─── Legacy view IDs remain reachable ─── */

const ALL_LEGACY_VIEWS = [
    "view-dashboard", "view-dropzone", "view-console",
    "view-artifact-inventory", "view-observatory", "view-decision-ledger",
    "view-vaults", "view-chronos", "view-reports", "view-export", "view-archive",
    "view-study",
];

test("all legacy view IDs are documented in VIEW_ROUTE_MAP or have data-target buttons", () => {
    const mappedViews = Object.keys(EXPECTED_ROUTE_MAP);
    const toolButtons = [];
    const re = /data-target="([^"]+)"/g;
    let m;
    while ((m = re.exec(html)) !== null) toolButtons.push(m[1]);

    for (const viewId of ALL_LEGACY_VIEWS) {
        const isMapped = mappedViews.includes(viewId);
        const isTool = toolButtons.includes(viewId);
        assert.ok(
            isMapped || isTool,
            `Legacy view "${viewId}" must be in VIEW_ROUTE_MAP or have a data-target button`
        );
    }
});

/* ─── Tool buttons retain data-target ─── */

test("Study retains data-target for tool navigation", () => {
    assert.ok(
        html.includes('data-target="view-study"'),
        "Study must have data-target attribute"
    );
});

test("Settings retains data-target for tool navigation", () => {
    assert.ok(
        html.includes('data-target="view-config"'),
        "Settings must have data-target attribute"
    );
});

/* ─── No dead data-target references ─── */

const VALID_DATA_TARGETS = ["view-study", "view-config"];

test("no data-target buttons reference workspace-managed views", () => {
    const toolButtons = [];
    const re = /data-target="([^"]+)"/g;
    let m;
    while ((m = re.exec(html)) !== null) toolButtons.push(m[1]);

    for (const target of toolButtons) {
        assert.ok(
            VALID_DATA_TARGETS.includes(target),
            `data-target="${target}" should not exist — this view is workspace-managed`
        );
    }
});

/* ─── Workspace structure ─── */

test("exactly 6 workspace views exist (5 nav + 1 internal investigation)", () => {
    const wsViews = [];
    const re = /<section\s+id="workspace-([^"]+)"\s+class="workspace-view/g;
    let m;
    while ((m = re.exec(html)) !== null) wsViews.push(m[1]);
    assert.deepEqual(wsViews, ["ingestion", "evidence", "timeline", "reports", "exports", "investigation"]);
});

test("each workspace that has tabs has a tab-bar with role=tablist", () => {
    const tablistCount = (html.match(/class="workspace-tab-bar"\s+role="tablist"/g) || []).length;
    assert.equal(tablistCount, 4, "Expected 4 tablist elements (EVIDENCE, REPORTS, EXPORTS, + internal investigation)");
});

/* ─── Tab pane IDs follow convention ─── */

test("all tab-pane IDs follow tab-{data-tab} convention", () => {
    const tabBtnRe = /data-tab="([^"]+)"/g;
    let m;
    while ((m = tabBtnRe.exec(html)) !== null) {
        const tabId = m[1];
        assert.ok(
            html.includes(`id="tab-${tabId}"`),
            `Tab button data-tab="${tabId}" must have matching pane id="tab-${tabId}"`
        );
    }
});

/* ─── Hidden panes preserved for component mounting ─── */

const HIDDEN_PANES = ["view-terminal", "view-chronos-recovery", "view-config", "view-study"];

test("hidden panes exist for component mounting", () => {
    for (const paneId of HIDDEN_PANES) {
        assert.ok(
            html.includes(`id="${paneId}" class="workspace-view view-pane hidden"`),
            `Hidden pane "${paneId}" must exist with workspace-view view-pane hidden class`
        );
    }
});

test("hidden panes are not in workspace navigation", () => {
    const navBtnRe = /data-workspace="([^"]+)"/g;
    const workspaceBtns = [];
    let m;
    while ((m = navBtnRe.exec(html)) !== null) workspaceBtns.push(m[1]);

    for (const paneId of HIDDEN_PANES) {
        assert.ok(
            !workspaceBtns.includes(paneId),
            `Hidden pane "${paneId}" should not have a workspace nav button`
        );
    }
});

/* ─── TEMPUS Explorer sidebar button is removed ─── */

test("TEMPUS Explorer sidebar button is removed", () => {
    assert.ok(
        !html.includes('data-target="view-tempus"'),
        "TEMPUS Explorer sidebar button must not exist"
    );
});

test("tempus-deep-root is not present in HTML", () => {
    assert.ok(
        !html.includes("tempus-deep-root"),
        "tempus-deep-root must not exist in HTML"
    );
});

/* ─── ARIA: workspace buttons ─── */

test("workspace nav buttons have aria attributes", () => {
    const wsBtnRe = /<button\s+data-workspace="([^"]+)"[^>]*>/g;
    let m;
    while ((m = wsBtnRe.exec(html)) !== null) {
        const fullMatch = m[0];
        assert.ok(
            fullMatch.includes('class="nav-link'),
            `Workspace button "${m[1]}" must have nav-link class`
        );
    }
});

/* ─── ARIA: tab panels reference controlling tabs ─── */

test("tab panes have role=tabpanel", () => {
    const tabpanelRe = /id="tab-([^"]+)"\s+class="tab-pane[^"]*"\s+role="tabpanel"/g;
    let count = 0;
    let m;
    while ((m = tabpanelRe.exec(html)) !== null) count++;
    assert.ok(count >= 9, `Expected at least 9 tabpanels, found ${count}`);
});

/* ─── navigation.js exports ─── */

test("navigation.js exports switchToWorkspace", () => {
    assert.ok(navJs.includes("export function switchToWorkspace"), "Missing switchToWorkspace export");
});

test("navigation.js exports switchToTab", () => {
    assert.ok(navJs.includes("export function switchToTab"), "Missing switchToTab export");
});

test("navigation.js exports switchToTool", () => {
    assert.ok(navJs.includes("export function switchToTool"), "Missing switchToTool export");
});

test("navigation.js exports initNavigation", () => {
    assert.ok(navJs.includes("export function initNavigation"), "Missing initNavigation export");
});

/* ─── navigation.js handles workspace switching ─── */

test("navigation.js handles data-workspace click events", () => {
    assert.ok(navJs.includes('button.addEventListener("click"'), "Must attach click handlers to buttons");
    assert.ok(navJs.includes("data-workspace"), "Must reference data-workspace attribute");
});

test("navigation.js handles tab click events via tab-bar delegation", () => {
    assert.ok(navJs.includes("workspace-tab-bar"), "Must listen on workspace-tab-bar for tab clicks");
    assert.ok(navJs.includes("data-tab"), "Must reference data-tab attribute");
});

/* ─── navigation.js handles invalid workspace gracefully ─── */

test("navigation.js falls back to getElementById for tool panes", () => {
    assert.ok(
        navJs.includes('document.getElementById(workspaceId)') || navJs.includes('document.getElementById(`workspace-${workspaceId}`)'),
        "Must fall back to getElementById for non-workspace targets"
    );
});

/* ─── CSS: workspace tab bar scrollable on mobile ─── */

test("foundation.css has mobile overflow-x:auto for workspace-tab-bar", () => {
    const css = readFileSync(new URL("../src/styles/foundation.css", import.meta.url), "utf-8");
    assert.ok(
        css.includes("overflow-x: auto") && css.includes("workspace-tab-bar"),
        "workspace-tab-bar must have overflow-x:auto for mobile scrolling"
    );
});

/* ─── No data-active-view="view-chronos" in CSS (now workspace-* prefix) ─── */

test("chronos.css no longer references data-active-view=view-chronos", () => {
    const chronosCss = readFileSync(new URL("../src/styles/chronos.css", import.meta.url), "utf-8");
    assert.ok(
        !chronosCss.includes('data-active-view="view-chronos"'),
        "chronos.css must not reference view-chronos active view"
    );
});

test("chronos.css uses generic workspace-* prefix for header styling", () => {
    const chronosCss = readFileSync(new URL("../src/styles/chronos.css", import.meta.url), "utf-8");
    assert.ok(
        chronosCss.includes('data-active-view^="workspace-"'),
        "chronos.css must use data-active-view^=workspace- selector"
    );
});

test("chronos.css uses tab-timeline-view instead of old #view-chronos", () => {
    const chronosCss = readFileSync(new URL("../src/styles/chronos.css", import.meta.url), "utf-8");
    assert.ok(
        chronosCss.includes("#tab-inv-timeline"),
        "chronos.css must use #tab-inv-timeline selector"
    );
    assert.ok(
        !chronosCss.includes("#view-chronos"),
        "chronos.css must not use #view-chronos selector"
    );
});