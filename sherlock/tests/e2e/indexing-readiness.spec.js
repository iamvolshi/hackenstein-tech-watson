import { expect, test } from "@playwright/test";

// INDEXING workspace case-cognition readiness block — UI smoke test.
// State-transition semantics are covered exhaustively by the pure model
// tests (tests/case-cognition-readiness.test.mjs + functions jest suite).
// This spec proves the block exists, renders all component rows, reflects
// the honest WAITING projection for an empty case, and that merely opening
// the workspace never mutates lifecycle state.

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

test("block renders all component rows in the INDEXING workspace", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await page.evaluate(() => {
    if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
  });

  const block = page.locator("#case-cognition-status");
  await expect(block).toBeVisible({ timeout: 20000 });
  await expect(block.locator(".case-cognition-title")).toHaveText("CASE COGNITION");

  // All component rows render with an honest state chip (empty case -> WAITING).
  for (const label of ["INGESTION", "CHRONOS", "NOUNS", "ERIE", "SUMMARIES", "SUMMARY-FIRST"]) {
    const row = block.locator(".case-cognition-row", { hasText: label });
    await expect(row).toBeVisible();
    await expect(row.locator(".case-cognition-state")).toHaveText("WAITING", { timeout: 15000 });
  }
  const headState = block.locator(".case-cognition-head .case-cognition-state");
  await expect(headState).toHaveText("WAITING", { timeout: 15000 });
});

test("opening the workspace renders the block without mutating lifecycle state", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  const uid = await page.evaluate(async () => (await import("/src/firebaseClient.js")).auth.currentUser.uid);

  const before = await page.evaluate(async (uid) => {
    const [{ collection, getDocs }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js")
    ]);
    const projects = await getDocs(collection(db, "users", uid, "projects"));
    const out = [];
    for (const p of projects.docs) {
      const stateSnap = await getDocs(p.ref.collection("state"));
      out.push({ project: p.id, stateDocs: stateSnap.docs.map((d) => d.id) });
    }
    return out;
  }, uid);

  await page.evaluate(() => {
    if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
  });
  await expect(page.locator("#case-cognition-status")).toBeVisible({ timeout: 20000 });
  await page.waitForTimeout(3000);

  const after = await page.evaluate(async (uid) => {
    const [{ collection, getDocs }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js")
    ]);
    const projects = await getDocs(collection(db, "users", uid, "projects"));
    const out = [];
    for (const p of projects.docs) {
      const stateSnap = await getDocs(p.ref.collection("state"));
      out.push({ project: p.id, stateDocs: stateSnap.docs.map((d) => d.id) });
    }
    return out;
  }, uid);

  // No lifecycle docs created and none removed by opening the status UI.
  expect(after).toEqual(before);
});
