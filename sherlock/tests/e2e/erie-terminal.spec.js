import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);

// ERIE terminal tab: real adapter (erieObservability.js) -> real model
// (erieObservabilityModel.js) -> real terminal (agentDecisionTerminal.js)
// against the Firestore emulator with production-shaped ERIE data.
//
// Production shape (chronos_fresh_verify_20260816c): erieLedger ready,
// erieEvents/erieProjections/erieTargets/erieCriteria/erieEventDependencies
// present, NO investigation for the case. The ERIE load is case-scoped and
// must resolve without any investigation.

const FUNCTIONS_DIR = fileURLToPath(new URL("../../functions/", import.meta.url));

function seedErie(uid, projectId, { empty = false, nounsFailed = false } = {}) {
  const script = `
    const admin = require(process.env.ADMIN_MOD);
    const app = admin.initializeApp({ projectId: "demo-sherlock" });
    const db = admin.firestore();
    const base = db.collection("users").doc(${JSON.stringify(uid)}).collection("projects").doc(${JSON.stringify(projectId)});
    async function run() {
      await base.set({ caseId: ${JSON.stringify(projectId)}, name: "ERIE Shape", status: "ready" });
      if (${empty ? "true" : "false"}) {
        console.log("EMPTY_CASE_SKIP_POPULATION");
        return;
      }
      await base.collection("state").doc("erieLedger").set({ status: "ready", eventsDiscovered: 3, projectionsCreated: 2, targets: 1, criteria: 1, commitments: 0, currentKnownUnknownCount: 1, conflictedProjectionCount: 0 });
      await base.collection("state").doc("nounSummary").set({ status: ${JSON.stringify(nounsFailed ? "failed" : "ready")}, discoveredNounCount: 10, materializedNounCount: 5 });
      await base.collection("state").doc("chronosSummaryGeneration").set({ status: "complete", counts: { day: 1, week: 0, month: 0, year: 0 } });
      await base.collection("erieEvents").doc("ev1").set({ eventId: "ev1", subject: { noun: "Alice" }, eventClass: "decision", values: [], evidenceRefs: [{ artifactId: "a1" }] });
      await base.collection("erieProjections").doc("p1").set({ projectionId: "p1", subject: { noun: "Alice" }, relation: "leads", object: { state: "known_unknown" } });
      await base.collection("erieProjections").doc("p2").set({ projectionId: "p2", subject: { noun: "Bob" }, relation: "manages", object: { state: "known", noun: "team" } });
      await base.collection("erieTargets").doc("t1").set({ targetId: "t1", target: "deliver", satisfactionState: "satisfied" });
      await base.collection("erieCriteria").doc("c1").set({ criterionId: "c1", criterion: "scope", state: "met", requirementStrength: "required" });
      await base.collection("erieEventDependencies").doc("d1").set({ dependencyId: "d1", relation: "causes", sourceEventId: "ev1", targetEventId: "ev2" });
      console.log("ERIE_SEEDED");
    }
    run().then(() => process.exit(0)).catch((e) => { console.error("SEED_ERR", e && e.message); process.exit(1); });
  `;
  execFileSync(process.execPath, ["-e", script], {
    cwd: FUNCTIONS_DIR,
    env: {
      ...process.env,
      FIRESTORE_EMULATOR_HOST: "127.0.0.1:8080",
      ADMIN_MOD: require.resolve("firebase-admin", { paths: [FUNCTIONS_DIR] })
    },
    encoding: "utf8",
    timeout: 30000
  });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
  });
});

async function signInDisposableUser(page) {
  await page.evaluate(async () => {
    const [{ signInAnonymously }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signInAnonymously(auth);
  });
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

async function activateCase(page, projectId) {
  await page.evaluate((projectId) => {
    localStorage.setItem("sherlock.activeCaseId", projectId);
    localStorage.setItem("sherlock.activeCaseName", "ERIE Shape");
    window.dispatchEvent(new CustomEvent("sherlock:case-context-ready", { detail: { caseId: projectId } }));
  }, projectId);
}

async function openTerminal(page) {
  await page.evaluate(() => {
    if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
  });
  const launcher = page.locator("#agent-decisions-launcher");
  await expect(launcher).toBeVisible({ timeout: 20000 });
  await page.evaluate(() => {
    const node = document.getElementById("agent-decisions-launcher");
    if (node) node.click();
  });
  await expect(page.locator("#agent-decisions-terminal")).toBeVisible();
  await expect(page.locator(".adt-state-value")).toBeVisible({ timeout: 15000 });
}

// The source filter buttons are labelled "ALL", "Agent", "Erie" (first
// letter capitalized from the source constant).
async function selectFilter(page, label) {
  await page.evaluate((label) => {
    const btn = [...document.querySelectorAll(".adt-source-btn")].find((b) => b.textContent.trim() === label);
    if (btn) btn.click();
  }, label);
  await page.waitForTimeout(400);
}

async function expectErieRow(page, text) {
  await expect(page.locator(".adt-entry", { hasText: text }).first()).toBeVisible({ timeout: 15000 });
}

test("ERIE success: rows render from real production-shaped data (no investigation needed)", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);
  seedErie(uid, "c_erie");

  await activateCase(page, "c_erie");
  await openTerminal(page);
  await selectFilter(page, "Erie");

  // Loading is transient; rows must arrive without reopening the terminal.
  await expectErieRow(page, "Alice leads ______");
  await expectErieRow(page, "Bob manages team");
  await expectErieRow(page, "deliver");
  await expectErieRow(page, "scope");
  await expectErieRow(page, "ev1 causes ev2");
  await expectErieRow(page, "noun universe: 10 discovered");
  await expectErieRow(page, "temporal summaries: 1 days / 0 weeks / 0 months / 0 years");

  const trace = await page.evaluate(() => window.__sherlockErieTerminalTrace || []);
  expect(trace.some((t) => t.event === "ERIE_READ_START")).toBe(true);
  expect(trace.some((t) => t.event === "ERIE_RENDER_DONE")).toBe(true);
  expect(trace.every((t) => t.caseId === "c_erie")).toBe(true);
});

test("ERIE zero: honest empty state after a successful empty read (never infinite loading)", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);
  seedErie(uid, "c_zero", { empty: true });

  await activateCase(page, "c_zero");
  await openTerminal(page);
  await selectFilter(page, "Erie");

  await expect(page.locator(".adt-empty", { hasText: "No ERIE cognition has been observed for this case yet." })).toBeVisible({ timeout: 20000 });
  const trace = await page.evaluate(() => window.__sherlockErieTerminalTrace || []);
  expect(trace.some((t) => t.event === "ERIE_RENDER_DONE")).toBe(true);
});

test("ERIE with cognition FAILED: ERIE tab is independent of CURRENT STATE", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);
  seedErie(uid, "c_failed", { nounsFailed: true });

  await activateCase(page, "c_failed");
  await openTerminal(page);
  // Readiness projects FAILED -> CURRENT STATE "Processing issue".
  await expect(page.locator(".adt-state-value")).toHaveText("Processing issue", { timeout: 20000 });

  await selectFilter(page, "Erie");
  await expectErieRow(page, "Alice leads ______");
  await expectErieRow(page, "deliver");
});

test("case switch: old ERIE records are cleared; new case loads fresh", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);
  seedErie(uid, "c_erie");
  seedErie(uid, "c_zero", { empty: true });

  await activateCase(page, "c_erie");
  await openTerminal(page);
  await selectFilter(page, "Erie");
  await expectErieRow(page, "Alice leads ______");

  // Switch to a case with no ERIE data: records must be cleared, no stale rows.
  await activateCase(page, "c_zero");
  await page.evaluate(() => {
    window.dispatchEvent(new CustomEvent("sherlock:context-change", { detail: { caseId: "c_zero" } }));
  });
  await expect(page.locator(".adt-empty", { hasText: "No ERIE cognition has been observed for this case yet." })).toBeVisible({ timeout: 20000 });
  await expect(page.locator(".adt-entry", { hasText: "Alice leads ______" })).toHaveCount(0);
});

test("filter regression: ALL -> Erie -> Agent -> Erie -> ALL keeps terminal open with rows", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);
  seedErie(uid, "c_erie");

  await activateCase(page, "c_erie");
  await openTerminal(page);

  const panel = page.locator("#agent-decisions-terminal");
  for (const f of ["ALL", "Erie", "Agent", "Erie", "ALL"]) {
    await selectFilter(page, f);
    await expect(panel).toBeVisible();
    await page.waitForTimeout(200);
  }
  await expect(panel).toBeVisible();
  await selectFilter(page, "Erie");
  await expectErieRow(page, "Alice leads ______");
});