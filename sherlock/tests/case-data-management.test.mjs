import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const root = "D:\\Sherlock_Copy";
const read = (...parts) => readFileSync(join(root, ...parts), "utf-8");

/* ─── validateCaseName: pure function ─── */

function validateCaseName(input, currentName) {
    if (input == null) return { valid: false, reason: "empty" };
    const trimmed = String(input).trim();
    if (!trimmed) return { valid: false, reason: "empty" };
    if (trimmed.length > 128) return { valid: false, reason: "too_long" };
    if (trimmed === currentName) return { valid: false, reason: "unchanged" };
    return { valid: true, value: trimmed };
}

test("validateCaseName: empty string → invalid", () => {
    const r = validateCaseName("", "Old Name");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "empty");
});

test("validateCaseName: whitespace only → invalid", () => {
    const r = validateCaseName("   ", "Old Name");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "empty");
});

test("validateCaseName: null → invalid", () => {
    const r = validateCaseName(null, "Old Name");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "empty");
});

test("validateCaseName: undefined → invalid", () => {
    const r = validateCaseName(undefined, "Old Name");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "empty");
});

test("validateCaseName: same as current → unchanged", () => {
    const r = validateCaseName("My Case", "My Case");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "unchanged");
});

test("validateCaseName: over 128 chars → too_long", () => {
    const long = "A".repeat(129);
    const r = validateCaseName(long, "Old");
    assert.equal(r.valid, false);
    assert.equal(r.reason, "too_long");
});

test("validateCaseName: valid new name → trimmed", () => {
    const r = validateCaseName("  New Case  ", "Old Case");
    assert.equal(r.valid, true);
    assert.equal(r.value, "New Case");
});

test("validateCaseName: exactly 128 chars → valid", () => {
    const name = "A".repeat(128);
    const r = validateCaseName(name, "Old");
    assert.equal(r.valid, true);
    assert.equal(r.value, name);
});

/* ─── Source scanning: Manage Case button in renderCaseStory ─── */

test("Manage Case button rendered in case-story-identity", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes('case-story-manage-btn'), "manage button class exists");
    assert.ok(src.includes('id="case-manage-btn"'), "manage button id exists");
    assert.ok(src.includes('title="Manage Case"'), "manage button has title");
});

test("Manage Case button uses gear icon", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes('fa-gear'), "gear icon used for manage button");
});

test("showCaseManagementPanel function exists", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("function showCaseManagementPanel"), "panel function defined");
});

test("handleCaseRename function exists", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("function handleCaseRename"), "rename handler defined");
});

test("validateCaseName function exists in source", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("function validateCaseName"), "validator defined");
});

/* ─── Source scanning: Panel delegates to existing workflows ─── */

test("Panel calls confirmDeleteAllData for delete action", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("confirmDeleteAllData()"), "delete delegates to existing workflow");
});

test("Panel navigates to artifact inventory for export", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("view-artifact-inventory"), "export navigates to inventory tab");
});

test("Rename calls updateDoc on case document", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("updateDoc(caseRef,"), "rename persists to Firestore");
});

test("Rename calls renderCaseStory after update", () => {
    const src = read("src", "dashboardSync.js");
    const idx = src.indexOf("function handleCaseRename");
    const chunk = src.slice(idx, idx + 600);
    assert.ok(chunk.includes("renderCaseStory()"), "refreshes story after rename");
});

test("Rename calls updateCaseHeader after update", () => {
    const src = read("src", "dashboardSync.js");
    const idx = src.indexOf("function handleCaseRename");
    const chunk = src.slice(idx, idx + 600);
    assert.ok(chunk.includes("updateCaseHeader("), "updates header after rename");
});

/* ─── Source scanning: Deletion dialog wording ─── */

test("Deletion dialog mentions uploaded material", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("uploaded material"), "dialog mentions uploaded material");
});

test("Deletion dialog mentions recovered artifacts", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("recovered artifacts"), "dialog mentions recovered artifacts");
});

test("Deletion dialog mentions investigation records", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("investigation records"), "dialog mentions investigation records");
});

test("Deletion dialog mentions related outputs", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("related outputs"), "dialog mentions related outputs");
});

/* ─── Source scanning: No duplicate delete controls ─── */

test("No btn-manage-data in index.html (duplicate removed)", () => {
    const html = read("src", "index.html");
    assert.ok(!html.includes('id="btn-manage-data"'), "duplicate delete button removed from HTML");
});

test("No ops-manage-data div in index.html", () => {
    const html = read("src", "index.html");
    assert.ok(!html.includes('class="ops-manage-data"'), "manage-data wrapper removed from HTML");
});

test("Technical Activity section still exists", () => {
    const html = read("src", "index.html");
    assert.ok(html.includes('case-tech-activity'), "Technical Activity section preserved");
});

test("Console still exists in Technical Activity", () => {
    const html = read("src", "index.html");
    assert.ok(html.includes('live-console-feed'), "console feed preserved");
});

/* ─── Source scanning: Panel structure ─── */

test("Panel has rename section with input", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-rename-input"), "rename input exists in panel");
});

test("Panel has rename save button", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-rename-save"), "rename save button exists in panel");
});

test("Panel has export button", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-manage-export"), "export button exists in panel");
});

test("Panel has delete button", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-manage-delete"), "delete button exists in panel");
});

test("Panel has close button", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes("case-manage-close"), "close button exists in panel");
});

test("Panel supports Enter key for rename", () => {
    const src = read("src", "dashboardSync.js");
    assert.ok(src.includes('"Enter"'), "Enter key handler for rename");
});

/* ─── CSS: manage button styles exist ─── */

test("CSS contains case-story-manage-btn style", () => {
    const css = read("src", "styles", "mission-control.css");
    assert.ok(css.includes(".case-story-manage-btn"), "manage button CSS exists");
});

test("CSS contains case-manage-section style", () => {
    const css = read("src", "styles", "mission-control.css");
    assert.ok(css.includes(".case-manage-section"), "panel section CSS exists");
});

test("CSS contains case-manage-action--danger style", () => {
    const css = read("src", "styles", "mission-control.css");
    assert.ok(css.includes(".case-manage-action--danger"), "danger action CSS exists");
});

/* ─── updateDoc import ─── */

test("updateDoc imported from firebase-firestore", () => {
    const src = read("src", "dashboardSync.js");
    const firstLine = src.split("\n")[0];
    assert.ok(firstLine.includes("updateDoc"), "updateDoc in Firestore import");
});
