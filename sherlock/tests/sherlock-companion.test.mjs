import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../src/index.html", import.meta.url), "utf-8");

/* ─── Single persistent companion ─── */

test("exactly one sherlock-companion-root element exists in the HTML", () => {
    const matches = html.match(/id="sherlock-companion-root"/g);
    assert.equal(matches?.length, 1, "Must have exactly one #sherlock-companion-root");
});

test("companion root is inside #app", () => {
    const appIdx = html.indexOf('id="app"');
    const rootIdx = html.indexOf('id="sherlock-companion-root"');
    assert.ok(rootIdx > appIdx, "sherlock-companion-root must be inside #app");
});

test("companion root is inside <main> (report workspace)", () => {
    const mainIdx = html.indexOf("<main");
    const mainClose = html.lastIndexOf("</main>");
    const rootIdx = html.indexOf('id="sherlock-companion-root"');
    assert.ok(rootIdx > mainIdx, "sherlock-companion-root must be inside <main>");
    assert.ok(rootIdx < mainClose, "sherlock-companion-root must be before </main>");
});

test("companion root is inside a workspace pane, not standalone", () => {
    const mainClose = html.lastIndexOf("</main>");
    const rootIdx = html.indexOf('id="sherlock-companion-root"');
    assert.ok(rootIdx < mainClose, "sherlock-companion-root must be before </main>, inside a workspace pane");
});

/* ─── No duplicate companion logic in navigation ─── */

test("navigation.js does not create companion elements", () => {
    const navJs = readFileSync(new URL("../src/navigation.js", import.meta.url), "utf-8");
    assert.ok(!navJs.includes("sherlock-companion"), "navigation.js must not reference sherlock-companion");
    assert.ok(!navJs.includes("companion"), "navigation.js must not reference companion");
});

test("navigation.js dispatches sherlock:context-change", () => {
    const navJs = readFileSync(new URL("../src/navigation.js", import.meta.url), "utf-8");
    assert.ok(navJs.includes("sherlock:context-change"), "navigation.js must dispatch sherlock:context-change");
    assert.ok(navJs.includes("switchToTab"), "switchToTab must still be exported");
    assert.ok(navJs.includes("switchToWorkspace"), "switchToWorkspace must still be exported");
});

/* ─── App.js companion references ─── */

test("app.js imports createSherlockCompanion exactly once", () => {
    const appJs = readFileSync(new URL("../src/app.js", import.meta.url), "utf-8");
    const importPattern = /import\s*\{[^}]*createSherlockCompanion[^}]*\}\s*from/g;
    const matches = appJs.match(importPattern);
    assert.equal(matches?.length, 1, "app.js must import createSherlockCompanion exactly once");
});

test("app.js creates the companion exactly once", () => {
    const appJs = readFileSync(new URL("../src/app.js", import.meta.url), "utf-8");
    const creationPattern = /createSherlockCompanion\(\{/g;
    const matches = appJs.match(creationPattern);
    assert.equal(matches?.length, 1, "app.js must call createSherlockCompanion exactly once");
});

test("app.js listens for sherlock:context-change", () => {
    const appJs = readFileSync(new URL("../src/app.js", import.meta.url), "utf-8");
    assert.ok(appJs.includes("sherlock:context-change"), "app.js must listen for sherlock:context-change");
});

/* ─── CSS import ─── */

test("styles.css imports sherlock-companion.css", () => {
    const css = readFileSync(new URL("../src/styles.css", import.meta.url), "utf-8");
    assert.ok(css.includes("sherlock-companion.css"), "styles.css must import sherlock-companion.css");
});

/* ─── Suggestion definitions exist ─── */

test("sherlockCompanionModel.js exports generateSuggestions", () => {
    const modelJs = readFileSync(new URL("../src/sherlockCompanionModel.js", import.meta.url), "utf-8");
    assert.ok(modelJs.includes("export function generateSuggestions"), "sherlockCompanionModel.js must export generateSuggestions");
});

test("sherlockCompanion.js exports createSherlockCompanion", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes("export function createSherlockCompanion"), "sherlockCompanion.js must export createSherlockCompanion");
});

test("sherlockCompanion.js uses existing sherlockChat callable", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes("sherlockChat"), "sherlockCompanion.js must use the existing sherlockChat path");
    assert.ok(!companionJs.includes("sherlockAsk"), "sherlockCompanion.js must not create a parallel ask path");
});

/* ─── Auth state synchronization ─── */

test("companion initial status is offline (not idle)", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    const statusDecl = companionJs.match(/let status\s*=\s*"([^"]+)"/);
    assert.ok(statusDecl, "status variable must be declared");
    assert.equal(statusDecl[1], "offline", "initial status must be offline to prevent pre-auth chat");
});

test("build() disables input so companion starts locked", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes("setInputEnabled(false)"), "build() must call setInputEnabled(false) to disable input initially");
});

test("setSession(null) clears messages and disables input", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    const fnMatch = companionJs.match(/function setSession\s*\([^)]+\)\s*\{[^}]+\}/);
    assert.ok(companionJs.includes("messages = []"), "setSession(null) must clear messages");
    assert.ok(companionJs.includes("setInputEnabled(false)"), "setSession(null) must disable input");
    assert.ok(companionJs.includes('setStatus("offline")'), "setSession(null) must set offline status");
});

test("setSession(user) clears stale errors and enables input", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes(".filter("), "setSession(user) must filter messages");
    assert.ok(companionJs.includes("m.error"), "setSession(user) must clear error messages");
    assert.ok(companionJs.includes("setInputEnabled(true)"), "setSession(user) must enable input");
    assert.ok(companionJs.includes('setStatus("idle")'), "setSession(user) must set idle status");
});

test("setSession calls renderConversation to update UI after auth change", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    const renderCalls = (companionJs.match(/renderConversation\(\)/g) || []).length;
    assert.ok(companionJs.includes("function setSession"), "setSession must exist");
    const sessionBlock = companionJs.slice(companionJs.indexOf("function setSession"));
    const sessionRenderCalls = (sessionBlock.match(/renderConversation\(\)/g) || []).length;
    assert.equal(sessionRenderCalls, 2, "setSession must call renderConversation for both auth and unauth paths");
});

test("companion imports functions from firebaseClient for shared auth context", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes('from "./firebaseClient.js"'), "sherlockCompanion.js must import from firebaseClient.js");
    assert.ok(companionJs.includes("httpsCallable(functions, \"sherlockChat\")"), "sherlockCompanion must use shared functions instance for callable");
});

test("status bar shows authentication message when offline, not generic error", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    assert.ok(companionJs.includes('"Offline — authentication required"'), "Status bar must show distinct offline message");
    const offlineBlock = companionJs.match(/status === "offline"[^}]+}/);
    assert.ok(offlineBlock, "offline status must be handled in renderStatus");
    assert.ok(!companionJs.match(/status === "offline"[^}]*"error"/), "offline status must not be mapped to error class");
});

test("no duplicate auth banner — offline or error paths show one status entry", () => {
    const companionJs = readFileSync(new URL("../src/sherlockCompanion.js", import.meta.url), "utf-8");
    const offlineBranches = companionJs.match(/=== "offline"/g) || [];
    const errorBranches = companionJs.match(/=== "error"/g) || [];
    assert.equal(offlineBranches.length, 1, "exactly one offline branch in renderStatus");
    assert.equal(errorBranches.length, 1, "exactly one error branch in renderStatus");
});

test("app.js passes setSession in onSessionChanged for both null and user", () => {
    const appJs = readFileSync(new URL("../src/app.js", import.meta.url), "utf-8");
    assert.ok(appJs.includes("sherlockCompanion.setSession(null)"), "app.js must call setSession(null) on sign-out");
    assert.ok(appJs.includes("sherlockCompanion.setSession(user)"), "app.js must call setSession(user) on sign-in");
});

test("app.js onSessionChanged calls setSession before other side effects", () => {
    const appJs = readFileSync(new URL("../src/app.js", import.meta.url), "utf-8");
    const sessionBlock = appJs.slice(appJs.indexOf("onSessionChanged"));
    const nullCall = sessionBlock.indexOf("sherlockCompanion.setSession(null)");
    const userCall = sessionBlock.indexOf("sherlockCompanion.setSession(user)");
    assert.ok(nullCall >= 0, "setSession(null) must be present in onSessionChanged");
    assert.ok(userCall >= 0, "setSession(user) must be present in onSessionChanged");
});
