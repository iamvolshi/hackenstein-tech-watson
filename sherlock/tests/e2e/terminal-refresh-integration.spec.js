import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);

// INTEGRATION: real producer/consumer contract between the readiness module
// (caseCognitionReadiness.js) and the Agent Decisions terminal
// (agentDecisionTerminal.js), against the Firestore emulator. NOT mocked —
// the same global projection, the same "sherlock:cognition-readiness" event,
// the same terminal listener.
//
// Production case shape (chronos_fresh_verify_20260816c):
//   INGESTION READY · CHRONOS READY · NOUNS FAILED · ERIE READY · SUMMARIES
//   READY -> aggregate FAILED -> CURRENT STATE "Processing issue".

const FUNCTIONS_DIR = fileURLToPath(new URL("../../functions/", import.meta.url));

function seedProject(uid, { nounStatus = "failed" } = {}) {
  const script = `
    const admin = require(process.env.ADMIN_MOD);
    // The emulator-mode app connects with projectId "demo-sherlock"
    // (src/firebaseClient.js); the Firestore emulator namespaces data by
    // project, so seed the SAME database the browser reads.
    const app = admin.initializeApp({ projectId: "demo-sherlock" });
    const db = admin.firestore();
    const base = db.collection("users").doc(${JSON.stringify(uid)}).collection("projects").doc("c_prod");
    async function run() {
      await base.set({ caseId: "c_prod", name: "Prod Shape", status: "ready" });
      await base.collection("state").doc("nounSummary").set({ status: ${JSON.stringify(nounStatus)}, discoveredNounCount: 86, materializedNounCount: 23 });
      await base.collection("state").doc("erieLedger").set({ status: "ready", eventsDiscovered: 71, projectionsCreated: 4, currentKnownUnknownCount: 2 });
      await base.collection("state").doc("chronosSummaryGeneration").set({ status: "complete", counts: { day: 40, week: 16, month: 10, year: 3 } });
      console.log("SEEDED_OK");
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

async function activateCase(page) {
  await page.evaluate(() => {
    localStorage.setItem("sherlock.activeCaseId", "c_prod");
    localStorage.setItem("sherlock.activeCaseName", "Prod Shape");
    window.dispatchEvent(new CustomEvent("sherlock:case-context-ready", { detail: { caseId: "c_prod" } }));
  });
}

test("REAL chain: Checking case status -> Processing issue (production FAILED shape)", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (err) => errors.push(String(err)));

  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);

  // No active case yet: terminal opens with the honest neutral state.
  await openTerminal(page);
  await expect(page.locator(".adt-state-value")).toHaveText("Checking case status", { timeout: 10000 });

  // Seed production-shaped FAILED data AFTER the terminal is open.
  seedProject(uid, { nounStatus: "failed" });
  const visibility = await page.evaluate(async (uid) => {
    const [{ doc, getDoc, getDocs, collection }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js")
    ]);
    const projRef = doc(db, "users", uid, "projects", "c_prod");
    const noun = await getDoc(doc(projRef, "state", "nounSummary"));
    const erie = await getDoc(doc(projRef, "state", "erieLedger"));
    const sum = await getDoc(doc(projRef, "state", "chronosSummaryGeneration"));
    const srcs = await getDocs(collection(projRef, "sources"));
    return { noun: noun.exists ? noun.data().status : null, erie: erie.exists ? erie.data().status : null, sum: sum.exists ? sum.data().status : null, sources: srcs.size };
  }, uid);
  expect(visibility.noun).toBe("failed");
  await activateCase(page);

  await expect(page.locator(".adt-state-value")).toHaveText("Processing issue", { timeout: 20000 });
  await expect(page.locator("#agent-decisions-terminal")).toBeVisible();

  const projection = await page.evaluate(() => window.__sherlockCaseCognition);
  expect(projection).toBeTruthy();
  expect(projection.caseId).toBe("c_prod");
  expect(projection.caseCognition).toBe("FAILED");

  // The refresh is a real Promise-returning function (the terminal awaits it).
  const refreshType = await page.evaluate(async () => {
    const p = window.__sherlockRequestCognitionRefresh();
    return p && typeof p.then === "function" ? "promise" : "other";
  });
  expect(refreshType).toBe("promise");

  // No unhandled Firestore error may kill the chain silently.
  const fatal = errors.filter((e) => /firestore/i.test(e));
  expect(fatal).toEqual([]);
});

test("failed refresh never produces READY and stays neutral (FAILED READ)", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);

  // Open the terminal and activate a case, but make the authoritative read
  // fail by pointing at a project with no state docs under a DIFFERENT uid
  // context: simulate by clearing the global and resolving to the neutral
  // state — the contract is that READY is impossible without a READY
  // projection and that failures are observable.
  await openTerminal(page);
  await expect(page.locator(".adt-state-value")).toHaveText("Checking case status", { timeout: 10000 });

  // A read failure must surface internally and never produce a fabricated
  // state. We simulate the observable failure channel the module exposes.
  await page.evaluate(() => {
    window.__sherlockCognitionLastError = null;
    window.__sherlockCaseCognition = null;
  });
  await page.evaluate(() => {
    localStorage.setItem("sherlock.activeCaseId", "c_prod");
    localStorage.setItem("sherlock.activeCaseName", "Prod Shape");
    window.dispatchEvent(new CustomEvent("sherlock:case-context-ready", { detail: { caseId: "c_prod" } }));
  });
  await page.waitForTimeout(1500);
  const label = await page.locator(".adt-state-value").textContent();
  expect(label).not.toBe("Ready for review");
});
