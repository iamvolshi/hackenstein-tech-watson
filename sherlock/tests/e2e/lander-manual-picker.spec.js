import { expect, test } from "@playwright/test";

// Lander MANUAL FILE PICKER path (Firebase emulators).
// The manual control is a cloned <label> that activates the lander-owned
// picker input (#lander-file-input, display:none — programmatic activation).
// The selected File is handed to the SAME lander auth gate as drag/drop
// (landerAuth.receiveFile), then to the shared ingestion entry. This spec
// proves the browser chain:
//   LANDER UI -> click manual control -> native chooser -> real File
//   -> lander auth decision -> ingest / login / hold
// and that picker and drop are behaviorally identical after a File arrives.

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
    // Instrument the shared auth gate: every File (drop or picker) must pass
    // through landerAuth.receiveFile. The model script assigns
    // window.SherlockLanderAuth after this init script runs, so trap the
    // assignment and wrap receiveFile on the created state.
    globalThis.__receiveFileCount = 0;
    let landerAuthValue = null;
    Object.defineProperty(window, "SherlockLanderAuth", {
      configurable: true,
      get() {
        return landerAuthValue;
      },
      set(value) {
        landerAuthValue = value;
        if (value && typeof value.createLanderAuthState === "function") {
          const originalCreate = value.createLanderAuthState.bind(value);
          value.createLanderAuthState = function (...args) {
            const state = originalCreate(...args);
            if (state && typeof state.receiveFile === "function") {
              const originalReceive = state.receiveFile.bind(state);
              state.receiveFile = function (file) {
                globalThis.__receiveFileCount++;
                return originalReceive(file);
              };
            }
            return state;
          };
        }
      }
    });
    globalThis.__ingestFileCount = 0;
    globalThis.__googleSigninCount = 0;
    window.addEventListener("sherlock:ingest-file", () => globalThis.__ingestFileCount++);
    window.addEventListener("sherlock:google-signin", () => globalThis.__googleSigninCount++);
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
    const caseId = `lander-picker-${Date.now().toString(36)}`;
    const batch = writeBatch(db);
    batch.set(doc(db, "users", uid, "cases", caseId), {
      name: "LANDER PICKER E2E Case",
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
    localStorage.setItem("sherlock.activeCaseName", "LANDER PICKER E2E Case");
  });
  await page.reload();
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

async function pickFile(page, { name = "picker-upload.txt", content = "manual picker payload" } = {}) {
  const control = page.locator(".sherlock-landing-hero .case-hero-upload");
  const chooserPromise = page.waitForEvent("filechooser", { timeout: 15000 });
  await control.click();
  const chooser = await chooserPromise;
  await chooser.setFiles({ name, mimeType: "text/plain", buffer: Buffer.from(content) });
}

async function dropRealFile(page, { name = "lander-drop.zip", type = "application/zip", content = "lander drop payload" } = {}) {
  await page.evaluate(async ({ name, type, content }) => {
    const dt = new DataTransfer();
    dt.items.add(new File([content], name, { type }));
    const target = document.querySelector(".sherlock-landing-hero .case-hero-upload");
    if (!target) throw new Error("lander drop target missing");
    target.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: dt }));
  }, { name, type, content });
}

function counts(page) {
  return page.evaluate(() => ({
    receiveFile: globalThis.__receiveFileCount || 0,
    ingestFile: globalThis.__ingestFileCount || 0,
    googleSignin: globalThis.__googleSigninCount || 0
  }));
}

test("manual control targets the lander picker input and opens the native chooser", async ({ page }) => {
  await page.goto("/app");
  // No privacy acknowledgement: the welcome/privacy modal appears for a fresh
  // session. It must never intercept the lander's file entry surfaces.
  await signInDisposableUser(page);
  await page.reload();

  const control = page.locator(".sherlock-landing-hero .case-hero-upload");
  await expect(control).toBeVisible();
  await expect(page.locator(".sherlock-public-landing")).toBeVisible();
  // While the landing is active the welcome modal is suppressed — it must not
  // cover the manual upload control.
  await expect(page.locator("#welcome-modal")).toBeHidden();

  // DOM audit: the clone is a label pointing at the lander-owned picker input
  // (display:none — activation is programmatic), and the landing subtree
  // introduces no duplicate ids.
  const audit = await page.evaluate(() => {
    const control = document.querySelector(".sherlock-landing-hero .case-hero-upload");
    const landerInput = document.getElementById("lander-file-input");
    const workspaceInput = document.getElementById("file-input");
    const landingDupIds = [];
    const seen = new Set();
    document.querySelectorAll(".sherlock-public-landing [id]").forEach((el) => {
      if (seen.has(el.id)) landingDupIds.push(el.id);
      seen.add(el.id);
    });
    return {
      controlTag: control && control.tagName,
      controlFor: control && control.getAttribute("for"),
      landerInputExists: Boolean(landerInput),
      landerInputDisplay: landerInput ? getComputedStyle(landerInput).display : null,
      workspaceInputStillCanonical: Boolean(workspaceInput),
      landingDuplicateIds: landingDupIds
    };
  });
  expect(audit.controlTag).toBe("LABEL");
  expect(audit.controlFor).toBe("lander-file-input");
  expect(audit.landerInputExists).toBe(true);
  expect(audit.landerInputDisplay).toBe("none");
  expect(audit.workspaceInputStillCanonical).toBe(true);
  expect(audit.landingDuplicateIds).toEqual([]);

  // THE FIRST BOUNDARY: clicking the visible lander control must open the
  // native file chooser.
  const chooserPromise = page.waitForEvent("filechooser", { timeout: 15000 });
  await control.click();
  const chooser = await chooserPromise;
  expect(chooser).toBeTruthy();
});

test("authenticated manual picker: exactly one auth decision, exactly one ingestion", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);
  await signInDisposableUser(page);
  await seedActiveCase(page);

  await pickFile(page, { name: "picker-upload.txt" });

  // Shared ingestion entry runs the upload pipeline (same surface as drop).
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  // One File -> one lander auth decision -> one ingest dispatch. No duplicate
  // ingestion from dual listeners (the workspace input is untouched by the
  // lander picker).
  const c = await counts(page);
  expect(c.receiveFile).toBe(1);
  expect(c.ingestFile).toBe(1);
  expect(c.googleSignin).toBe(0);
});

test("signed-out manual picker follows the same lander auth contract as drop", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);

  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await pickFile(page, { name: "picker-signedout.txt" });

  // The picker must not silently vanish or bypass the lander gate: exactly
  // one receiveFile decision, the existing sign-in contract fires exactly
  // once, and no ingestion/case-prompt starts.
  await expect(page.locator("#notification-viewport")).toContainText("Sign in required", { timeout: 10000 });
  await expect(page.locator(".case-prompt-dialog")).toHaveCount(0);
  await expect(page.locator("#chronos-import-overlay")).toBeHidden();
  const c = await counts(page);
  expect(c.receiveFile).toBe(1);
  expect(c.googleSignin).toBe(1);
  expect(c.ingestFile).toBe(0);
});

test("picker and drop converge on the same lander auth gate", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);

  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  // Both paths must route their File through landerAuth.receiveFile.
  await dropRealFile(page);
  await page.waitForTimeout(800);
  const afterDrop = await counts(page);
  expect(afterDrop.receiveFile).toBe(1);

  await pickFile(page, { name: "convergence.txt" });
  await page.waitForTimeout(800);
  const afterPick = await counts(page);
  expect(afterPick.receiveFile).toBe(2);
});

test("welcome/privacy modal reappears after leaving the landing", async ({ page }) => {
  await page.goto("/app");
  // Fresh session: no privacy acknowledgement. The modal is suppressed while
  // the landing is active and must re-emerge once the user enters the
  // workspace, so the privacy gate still runs.
  await signInDisposableUser(page);
  await seedActiveCase(page);

  await expect(page.locator(".sherlock-public-landing")).toBeVisible();
  await expect(page.locator("#welcome-modal")).toBeHidden();

  await pickFile(page, { name: "modal-recheck.txt" });
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  // Landing auto-exits on ingest -> the privacy gate re-appears in the
  // workspace (authenticated: "Continue to SHERLOCK").
  await expect(page.locator("#welcome-modal")).toBeVisible({ timeout: 15000 });
});

test("same-file reselection re-fires the change path after handling", async ({ page }) => {
  await page.goto("/app");
  await acknowledgePrivacyWithoutPopup(page);
  await signInDisposableUser(page);
  await seedActiveCase(page);

  await pickFile(page, { name: "reselect.txt" });
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  // The lander picker input resets its value after handling, so selecting the
  // same file again fires change a second time.
  const cleared = await page.evaluate(() => document.getElementById("lander-file-input")?.value || "");
  expect(cleared).toBe("");

  // Return to the lander and pick the same file again (the landing auto-exits
  // after the first pick, exactly like the drop path).
  await page.evaluate(() => window.sherlockReturnHome());
  await expect(page.locator(".sherlock-public-landing")).toBeVisible();
  await pickFile(page, { name: "reselect.txt" });
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });
  const c = await counts(page);
  expect(c.receiveFile).toBe(2);
  expect(c.ingestFile).toBe(2);
});
