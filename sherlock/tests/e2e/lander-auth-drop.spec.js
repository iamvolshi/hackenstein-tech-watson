import { expect, test } from "@playwright/test";

// Lander auth resolution + real drop acceptance (Firebase emulators).
// These tests exercise the browser's real event dispatch with a real File in
// a real DataTransfer on the deployed lander DOM — no synthetic handler
// invocation. OS-level drag gestures remain Darren's live acceptance.

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
  });
});

async function acknowledgePrivacyWithoutPopup(page) {
  await page.evaluate(async () => {
    const { appConfig } = await import("/src/config.js");
    localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
  });
}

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

async function seedActiveCase(page) {
  await page.evaluate(async () => {
    const [{ collection, doc, serverTimestamp, writeBatch }, { auth }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js").then((m) => ({ auth: m.auth })),
      import("/src/firebaseClient.js").then((m) => ({ db: m.db }))
    ]);
    const uid = auth.currentUser.uid;
    const caseId = `lander-e2e-${Date.now().toString(36)}`;
    const batch = writeBatch(db);
    batch.set(doc(db, "users", uid, "cases", caseId), {
      name: "LANDER E2E Case",
      owner: uid,
      status: "active",
      projectId: caseId,
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
      schemaVersion: 1
    });
    batch.set(doc(db, "users", uid, "projects", caseId), {
      ownerId: uid,
      caseId,
      projectId: caseId,
      status: "active",
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
      schemaVersion: 1
    });
    await batch.commit();
    localStorage.setItem("sherlock.activeCaseId", caseId);
    localStorage.setItem("sherlock.activeCaseName", "LANDER E2E Case");
  });
  await page.reload();
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

async function dropRealFileOnLander(page, { name = "lander-drop.zip", type = "application/zip", content = "lander drop payload" } = {}) {
  await page.evaluate(async ({ name, type, content }) => {
    const dt = new DataTransfer();
    dt.items.add(new File([content], name, { type }));
    const target = document.querySelector(".sherlock-landing-hero .case-hero-upload");
    if (!target) throw new Error("lander drop target missing");
    target.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: dt }));
    return { status: window.__sherlockLanderAuthStatus, signedIn: window.__sherlockSignedIn };
  }, { name, type, content });
}

test("existing session resolves immediately on direct lander load — no interaction required", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);
  await signInDisposableUser(page);

  // Hard reload with an existing session: auth must resolve on its own.
  await page.reload();
  await expect(page.locator(".sherlock-public-landing")).toBeVisible();
  await expect
    .poll(async () => page.evaluate(() => ({
      status: window.__sherlockLanderAuthStatus,
      signedIn: window.__sherlockSignedIn,
      user: window.__sherlockCurrentUserId || null
    })), { timeout: 15000 })
    .toMatchObject({ status: "authenticated", signedIn: true });

  // No upload click, no workspace navigation, no forced login popup.
  const stillOnLander = await page.locator(".sherlock-public-landing").isVisible();
  expect(stillOnLander).toBe(true);
});

test("signed-in lander drop reaches the shared ingestion entry", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);
  await signInDisposableUser(page);
  await seedActiveCase(page);

  // Real File + real DataTransfer dispatched through the browser's event path.
  await dropRealFileOnLander(page, { name: "lander-drop.zip", type: "application/zip", content: "landing page drop" });

  // The shared ingestion entry runs the upload pipeline (chronos import).
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });
});

test("signed-out lander drop follows the same auth contract as the picker", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);

  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await dropRealFileOnLander(page);

  // The drop must not silently vanish: the sign-in contract fires, and no
  // ingestion/case-prompt starts.
  await expect(page.locator("#notification-viewport")).toContainText("Sign in required", { timeout: 10000 });
  await expect(page.locator(".case-prompt-dialog")).toHaveCount(0);
  await expect(page.locator("#chronos-import-overlay")).toBeHidden();
});

test("drag-over permits the drop and the browser default is prevented", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);

  const target = page.locator(".sherlock-landing-hero .case-hero-upload");
  await expect(target).toBeVisible();

  const prevented = await page.evaluate(() => {
    const el = document.querySelector(".sherlock-landing-hero .case-hero-upload");
    let dragOverPrevented = false;
    el.addEventListener("dragover", (e) => { dragOverPrevented = e.defaultPrevented; }, { once: true });
    el.dispatchEvent(new DragEvent("dragover", { bubbles: true, cancelable: true }));
    return dragOverPrevented;
  });
  expect(prevented).toBe(true);
});
