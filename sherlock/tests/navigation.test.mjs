import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../src/index.html", import.meta.url), "utf-8");

/* ─── Extractors ─── */

const WORKSPACE_BTN_RE = /<button\s+data-workspace="([^"]+)"[^>]*class="nav-link[^"]*"[^>]*>/g;
const TOOL_BTN_RE = /<button\s+data-target="([^"]+)"[^>]*class="nav-link[^"]*"[^>]*>/g;
const WORKSPACE_PANE_RE = /<div\s+id="workspace-([^"]+)"\s+class="workspace-pane[^"]*"/g;
const TAB_RE = /<button\s+class="workspace-tab[^"]*"\s+data-tab="([^"]+)"/g;
const VIEW_PANE_RE = /<div\s+id="([^"]+)"\s+class="view-pane[^"]*"/g;
const TAB_PANE_RE = /<div\s+id="tab-([^"]+)"\s+class="tab-pane[^"]*"/g;
const GROUP_LABEL_RE = /<div\s+class="nav-group-label"[^>]*>([^<]+)<\/div>/g;

function extract(regex) {
    const results = [];
    let m;
    while ((m = regex.exec(html)) !== null) results.push(m[1]);
    return results;
}

const workspaceButtons = extract(WORKSPACE_BTN_RE);
const toolButtons = extract(TOOL_BTN_RE);
const workspacePanes = extract(WORKSPACE_PANE_RE);
const tabs = extract(TAB_RE);
const viewPanes = extract(VIEW_PANE_RE);
const tabPanes = extract(TAB_PANE_RE);
const groupLabels = extract(GROUP_LABEL_RE);

/* ─── Test: 5 workspace nav buttons ─── */

test("exactly 5 workspace nav buttons: case, report, evidence, timeline, export", () => {
    assert.deepEqual(workspaceButtons, ["case", "report", "evidence", "timeline", "export"]);
});

/* ─── Test: tool nav buttons exist ─── */

test("tool nav buttons include view-tempus and view-study", () => {
    assert.ok(toolButtons.includes("view-tempus"), "Missing view-tempus tool button");
    assert.ok(toolButtons.includes("view-study"), "Missing view-study tool button");
});

/* ─── Test: workspace panes include the 5 nav workspaces plus internal investigation ─── */

test("workspace panes include case, report, evidence, timeline, export, and internal investigation", () => {
    assert.ok(workspacePanes.includes("case"), "Missing workspace-case");
    assert.ok(workspacePanes.includes("report"), "Missing workspace-report");
    assert.ok(workspacePanes.includes("evidence"), "Missing workspace-evidence");
    assert.ok(workspacePanes.includes("timeline"), "Missing workspace-timeline");
    assert.ok(workspacePanes.includes("export"), "Missing workspace-export");
    assert.ok(workspacePanes.includes("investigation"), "Missing internal workspace-investigation");
});

/* ─── Test: every workspace button has a corresponding workspace pane ─── */

test("every workspace button has a corresponding workspace pane", () => {
    for (const ws of workspaceButtons) {
        assert.ok(workspacePanes.includes(ws), `Workspace button "${ws}" has no matching pane`);
    }
});

/* ─── Test: CASE workspace tabs ─── */

test("CASE workspace has tabs: case-overview, case-ingestion, case-inventory", () => {
    const caseSection = html.split('id="workspace-case"')[1]?.split('id="workspace-investigation"')[0] || "";
    const caseTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(caseSection)) !== null) caseTabs.push(m[1]);
    assert.deepEqual(caseTabs, ["case-overview", "case-ingestion", "case-inventory"]);
});

/* ─── Test: INVESTIGATION workspace tabs (internal, reduced) ─── */

test("INVESTIGATION workspace has tabs: inv-overview, inv-ledger, inv-playback", () => {
    const invSection = html.split('id="workspace-investigation"')[1]?.split('id="workspace-evidence"')[0] || "";
    const invTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(invSection)) !== null) invTabs.push(m[1]);
    assert.deepEqual(invTabs, ["inv-overview", "inv-ledger", "inv-playback"]);
});

/* ─── Test: REPORT workspace tabs ─── */

test("REPORT workspace has tabs: report-summary, report-reports", () => {
    const reportSection = html.split('id="workspace-report"')[1]?.split('<!-- ═══════════════ TOOLS')[0] || "";
    const reportTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(reportSection)) !== null) reportTabs.push(m[1]);
    assert.deepEqual(reportTabs, ["report-summary", "report-reports"]);
});

/* ─── Test: EVIDENCE workspace tab ─── */

test("EVIDENCE workspace has tab: evidence-view", () => {
    const evSection = html.split('id="workspace-evidence"')[1]?.split('id="workspace-timeline"')[0] || "";
    const evTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(evSection)) !== null) evTabs.push(m[1]);
    assert.deepEqual(evTabs, ["evidence-view"]);
});

/* ─── Test: TIMELINE workspace tab ─── */

test("TIMELINE workspace has tab: inv-timeline", () => {
    const tlSection = html.split('id="workspace-timeline"')[1]?.split('id="workspace-export"')[0] || "";
    const tlTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(tlSection)) !== null) tlTabs.push(m[1]);
    assert.deepEqual(tlTabs, ["inv-timeline"]);
});

/* ─── Test: EXPORT workspace tabs ─── */

test("EXPORT workspace has tabs: exp-export, exp-archive", () => {
    const exSection = html.split('id="workspace-export"')[1]?.split('id="workspace-report"')[0] || html.split('id="workspace-export"')[1]?.split('<!-- ═══════════════ TOOLS')[0] || "";
    const exTabs = [];
    const re = /data-tab="([^"]+)"/g;
    let m;
    while ((m = re.exec(exSection)) !== null) exTabs.push(m[1]);
    assert.deepEqual(exTabs, ["exp-export", "exp-archive"]);
});

/* ─── Test: all tab panes have matching tab-pane divs ─── */

test("every data-tab has a corresponding tab-pane div", () => {
    for (const tabId of tabs) {
        assert.ok(tabPanes.includes(tabId), `Tab "${tabId}" has no matching tab-pane div`);
    }
});

/* ─── Test: CASE workspace is active by default ─── */

test("Case workspace button has active class by default", () => {
    assert.ok(
        html.includes('data-workspace="case"') && html.match(/data-workspace="case"[^>]*class="[^"]*active/),
        "Case workspace button should have 'active' class"
    );
});

/* ─── Test: first tab in each workspace is active by default ─── */

test("first tab in each workspace has is-active class", () => {
    const caseSection = html.split('id="workspace-case"')[1]?.split('id="workspace-investigation"')[0] || "";
    const evidenceSection = html.split('id="workspace-evidence"')[1]?.split('id="workspace-timeline"')[0] || "";
    const timelineSection = html.split('id="workspace-timeline"')[1]?.split('id="workspace-export"')[0] || "";
    const exportSection = html.split('id="workspace-export"')[1]?.split('id="workspace-report"')[0] || "";
    const reportSection = html.split('id="workspace-report"')[1]?.split('<!-- ═══════════════ TOOLS')[0] || "";

    assert.ok(caseSection.includes('class="workspace-tab is-active" data-tab="case-overview"'), "case-overview should be active");
    assert.ok(reportSection.includes('class="workspace-tab is-active" data-tab="report-summary"'), "report-summary should be active");
    assert.ok(evidenceSection.includes('class="workspace-tab is-active" data-tab="evidence-view"'), "evidence-view should be active");
    assert.ok(timelineSection.includes('class="workspace-tab is-active" data-tab="inv-timeline"'), "inv-timeline should be active");
    assert.ok(exportSection.includes('class="workspace-tab is-active" data-tab="exp-export"'), "exp-export should be active");
});

/* ─── Test: non-active tabs have aria-selected="false" ─── */

test("non-active tabs have aria-selected=false", () => {
    const nonActiveTabs = html.match(/class="workspace-tab"\s+data-tab="[^"]+"\s+role="tab"\s+aria-selected="false"/g) || [];
    assert.ok(nonActiveTabs.length >= 4, `Expected at least 4 non-active tabs, found ${nonActiveTabs.length}`);
});

/* ─── Test: Investigation workspace starts hidden (internal) ─── */

test("Investigation workspace pane starts hidden", () => {
    assert.ok(
        html.includes('id="workspace-investigation" class="workspace-pane hidden"'),
        "Investigation workspace should have hidden class"
    );
});

/* ─── Test: Report workspace starts hidden ─── */

test("Report workspace pane starts hidden", () => {
    assert.ok(
        html.includes('id="workspace-report" class="workspace-pane hidden"'),
        "Report workspace should have hidden class"
    );
});

/* ─── Test: Evidence workspace starts hidden ─── */

test("Evidence workspace pane starts hidden", () => {
    assert.ok(
        html.includes('id="workspace-evidence" class="workspace-pane hidden"'),
        "Evidence workspace should have hidden class"
    );
});

/* ─── Test: Timeline workspace starts hidden ─── */

test("Timeline workspace pane starts hidden", () => {
    assert.ok(
        html.includes('id="workspace-timeline" class="workspace-pane hidden"'),
        "Timeline workspace should have hidden class"
    );
});

/* ─── Test: Export workspace starts hidden ─── */

test("Export workspace pane starts hidden", () => {
    assert.ok(
        html.includes('id="workspace-export" class="workspace-pane hidden"'),
        "Export workspace should have hidden class"
    );
});

/* ─── Test: group labels ─── */

test("group labels include Tools", () => {
    assert.ok(groupLabels.includes("Tools"), "Missing 'Tools' group label");
});

/* ─── Test: no duplicate workspace pane IDs ─── */

test("no duplicate workspace pane IDs", () => {
    const unique = new Set(workspacePanes);
    assert.equal(unique.size, workspacePanes.length, "Duplicate workspace pane IDs found");
});

/* ─── Test: no duplicate tab IDs across all workspaces ─── */

test("no duplicate tab IDs across all workspaces", () => {
    const unique = new Set(tabs);
    assert.equal(unique.size, tabs.length, "Duplicate tab IDs found");
});

/* ─── Test: no duplicate tab-pane IDs ─── */

test("no duplicate tab-pane IDs", () => {
    const unique = new Set(tabPanes);
    assert.equal(unique.size, tabPanes.length, "Duplicate tab-pane IDs found");
});

/* ─── Test: hidden internal panes not in navigation ─── */

test("investigation is not in sidebar navigation (internal)", () => {
    assert.ok(!workspaceButtons.includes("investigation"), "Investigation should not be in sidebar");
});

test("view-terminal is not in sidebar navigation", () => {
    assert.ok(!toolButtons.includes("view-terminal"), "Terminal should not be in sidebar");
});

test("view-chronos-recovery is not in sidebar navigation", () => {
    assert.ok(!toolButtons.includes("view-chronos-recovery"), "Chronos Recovery should not be in sidebar");
});

test("view-config is not in sidebar navigation", () => {
    assert.ok(!toolButtons.includes("view-config"), "Config should not be in sidebar");
});

/* ─── Test: tab roles and ARIA attributes ─── */

test("workspace tabs have role=tab and aria-controls", () => {
    const tabWithRole = html.match(/<button\s+class="workspace-tab[^"]*"\s+data-tab="[^"]+"\s+role="tab"\s+aria-selected="[^"]+"\s+aria-controls="tab-[^"]+"/g) || [];
    assert.ok(tabWithRole.length >= 9, `Expected at least 9 tabs with full ARIA, found ${tabWithRole.length}`);
});

test("workspace tab bars have role=tablist", () => {
    const tablistCount = (html.match(/class="workspace-tab-bar"\s+role="tablist"/g) || []).length;
    assert.equal(tablistCount, 6, "Expected 6 workspace tab bars (5 nav + 1 internal investigation)");
});

/* ─── Test: tab-panes have role=tabpanel ─── */

test("tab-panes have role=tabpanel", () => {
    const tabpanelCount = (html.match(/class="tab-pane[^"]*"\s+role="tabpanel"/g) || []).length;
    assert.ok(tabpanelCount >= 9, `Expected at least 9 tab-panels, found ${tabpanelCount}`);
});

/* ─── Test: component mounting targets exist inside tab-panes ─── */

test("Observatory root exists in inv-overview tab", () => {
    const invOverview = html.split('id="tab-inv-overview"')[1]?.split('</div>')[0] || "";
    assert.ok(invOverview.includes('id="observatory-root"'), "observatory-root should be in inv-overview");
});

test("Decision Ledger root exists in inv-ledger tab", () => {
    const invLedger = html.split('id="tab-inv-ledger"')[1]?.split('id="tab-inv-playback"')[0] || "";
    assert.ok(invLedger.includes('id="decision-ledger-root"'), "decision-ledger-root should be in inv-ledger");
});

test("Artifact Inventory root exists in case-inventory tab", () => {
    const caseInventory = html.split('id="tab-case-inventory"')[1]?.split('</div>')[0] || "";
    assert.ok(caseInventory.includes('id="artifact-inventory-root"'), "artifact-inventory-root should be in case-inventory");
});

test("Reports root exists in report-reports tab", () => {
    const reportReports = html.split('id="tab-report-reports"')[1]?.split('</div>')[0] || "";
    assert.ok(reportReports.includes('id="reports-root"'), "reports-root should be in report-reports");
});

test("Companion root exists inside report workspace", () => {
    const reportSection = html.split('id="workspace-report"')[1]?.split('<!-- ═══════════════ TOOLS')[0] || "";
    assert.ok(reportSection.includes('id="sherlock-companion-root"'), "sherlock-companion-root should be inside workspace-report");
});

/* ─── Test: hidden panes preserved for component mounting ─── */

test("view-terminal hidden pane exists for component mounting", () => {
    assert.ok(html.includes('id="view-terminal" class="view-pane hidden"'), "view-terminal hidden pane must exist");
});

test("view-chronos-recovery hidden pane exists for component mounting", () => {
    assert.ok(html.includes('id="view-chronos-recovery" class="view-pane hidden"'), "view-chronos-recovery hidden pane must exist");
});

test("view-config hidden pane exists for component mounting", () => {
    assert.ok(html.includes('id="view-config" class="view-pane hidden"'), "view-config hidden pane must exist");
});

test("view-study hidden pane exists for component mounting", () => {
    assert.ok(html.includes('id="view-study" class="view-pane hidden"'), "view-study hidden pane must exist");
});

test("view-tempus hidden pane exists for component mounting", () => {
    assert.ok(html.includes('id="view-tempus" class="view-pane hidden"'), "view-tempus hidden pane must exist");
});
