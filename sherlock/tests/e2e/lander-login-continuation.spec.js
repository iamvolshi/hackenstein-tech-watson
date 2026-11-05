import { expect, test } from "@playwright/test";

// Lander FILE-TRIGGERED LOGIN CONTINUATION (Firebase emulators).
// A File provided while signed out becomes pending intent: it survives
// authentication in memory, is released only after the case context settles,
// and ingests exactly once through the shared entry — no reselection, never
// into a stale previous case. Google sign-in uses the emulator's stable
// credential path (same uid across sign-out/sign-in).

const GOOGLE_TOKEN = '{"sub":"stable-google-user","email":"stable@example.com"}';
// Run-unique names: the emulator identity is stable across runs, so filenames
// and case names must be unique per run to avoid cross-run pollution.
const RUN = Date.now().toString(36);

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
    globalThis.__receiveFileCount = 0;
    let landerAuthValue = null;
    Object.defineProperty(window, "SherlockLanderAuth", {
      configurable: true,
      get() { return landerAuthValue; },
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

async function googleCredSignIn(page) {
  await page.evaluate(async (idToken) => {
    const [{ signInWithCredential, GoogleAuthProvider }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signInWithCredential(auth, GoogleAuthProvider.credential(idToken, "test-access-token"));
  }, GOOGLE_TOKEN);
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

async function googleSignOut(page) {
  await page.evaluate(async () => {
    const [{ signOut }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signOut(auth);
  });
  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");
}

async function pickFile(page, { name = "continuation.txt", content = "continuation payload" } = {}) {
  const control = page.locator(".sherlock-landing-hero .case-hero-upload");
  const chooserPromise = page.waitForEvent("filechooser", { timeout: 15000 });
  await control.click();
  const chooser = await chooserPromise;
  await chooser.setFiles({ name, mimeType: "text/plain", buffer: Buffer.from(content) });
}

async function dropRealFile(page, { name = "continuation-drop.zip", content = "drop payload" } = {}) {
  await page.evaluate(async ({ name, content }) => {
    const dt = new DataTransfer();
    dt.items.add(new File([content], name, { type: "application/zip" }));
    const target = document.querySelector(".sherlock-landing-hero .case-hero-upload");
    if (!target) throw new Error("lander drop target missing");
    target.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: dt }));
  }, { name, content });
}

async function confirmCasePrompt(page, name) {
  await expect(page.locator(".case-prompt-dialog")).toBeVisible({ timeout: 15000 });
  await page.locator(".case-prompt-input").fill(name);
  await page.locator(".case-prompt-btn").click();
}

function counts(page) {
  return page.evaluate(() => ({
    receiveFile: globalThis.__receiveFileCount || 0,
    ingestFile: globalThis.__ingestFileCount || 0,
    googleSignin: globalThis.__googleSigninCount || 0
  }));
}

async function caseByName(page, name) {
  return page.evaluate(async (n) => {
    const [{ collection, getDocs }, { auth }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js"),
      import("/src/firebaseClient.js")
    ]);
    const snap = await getDocs(collection(db, "users", auth.currentUser.uid, "cases"));
    return snap.docs.map((d) => ({ id: d.id, ...d.data() })).find((c) => c.name === n) || null;
  }, name);
}

async function jobsForFile(page, fileName) {
  return page.evaluate(async (n) => {
    const [{ collection, getDocs, query, where }, { auth }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js"),
      import("/src/firebaseClient.js")
    ]);
    const snap = await getDocs(query(
      collection(db, "jobs"),
      where("uid", "==", auth.currentUser.uid),
      where("fileInfo.name", "==", n)
    ));
    return snap.docs.map((d) => ({ id: d.id, projectId: d.data().projectId, status: d.data().status }));
  }, fileName);
}

test("signed-out manual picker -> login -> automatic ingestion, no reselection, fresh case", async ({ page }) => {
  await page.goto("/app");
  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await pickFile(page, { name: `post-login-pick-${RUN}.txt` });
  // Login contract fires; file is PENDING (not ingested, not discarded).
  await expect(page.locator("#notification-viewport")).toContainText("Sign in required", { timeout: 10000 });
  let c = await counts(page);
  expect(c.googleSignin).toBe(1);
  expect(c.ingestFile).toBe(0);
  const pending = await page.evaluate(() => {
    const auth = window.SherlockLanderAuth.createLanderAuthState();
    return auth.getPendingFile ? "api-present" : "missing";
  });
  expect(pending).toBe("api-present");

  // Complete authentication — the same Google identity as the login request.
  await googleCredSignIn(page);

  // Continuation: fresh case prompt (no active case), then ingestion.
  await confirmCasePrompt(page, `Post Login Fresh Case ${RUN}`);
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  const created = await caseByName(page, `Post Login Fresh Case ${RUN}`);
  expect(created).not.toBeNull();
  await expect(page.locator("#workspace-title")).toHaveText(`Post Login Fresh Case ${RUN}`);

  c = await counts(page);
  expect(c.ingestFile).toBe(1);

  const jobs = await jobsForFile(page, `post-login-pick-${RUN}.txt`);
  expect(jobs.length).toBe(1);
  expect(jobs[0].projectId).toBe(created.id);

  const trace = await page.evaluate(() => (window.__sherlockPickerTrace || []).map((e) => e.event));
  expect(trace).toContain("LANDER_FILE_PENDING");
  expect(trace).toContain("LANDER_CASE_CONTEXT_READY");
  expect(trace).toContain("LANDER_PENDING_FILE_RELEASED");
});

test("signed-out drop -> login -> automatic ingestion, no re-drop", async ({ page }) => {
  await page.goto("/app");
  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await dropRealFile(page, { name: `post-login-drop-${RUN}.zip` });
  await expect(page.locator("#notification-viewport")).toContainText("Sign in required", { timeout: 10000 });

  await googleCredSignIn(page);
  await confirmCasePrompt(page, `Post Login Drop Case ${RUN}`);
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  const created = await caseByName(page, `Post Login Drop Case ${RUN}`);
  expect(created).not.toBeNull();
  const jobs = await jobsForFile(page, `post-login-drop-${RUN}.zip`);
  expect(jobs.length).toBe(1);
  expect(jobs[0].projectId).toBe(created.id);
  const c = await counts(page);
  expect(c.ingestFile).toBe(1);
});

test("stale previous case is never the destination or the displayed identity", async ({ page }) => {
  await page.goto("/app");
  await googleCredSignIn(page);

  // Seed OLD_CASE under the authenticated identity and persist it as the
  // active case (the stale state that survives in localStorage).
  const oldCase = await page.evaluate(async () => {
    const [{ collection, doc, serverTimestamp, writeBatch }, { auth }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js"),
      import("/src/firebaseClient.js")
    ]);
    const uid = auth.currentUser.uid;
    const caseId = `stale-old-case-${Date.now().toString(36)}`;
    const batch = writeBatch(db);
    batch.set(doc(db, "users", uid, "cases", caseId), {
      name: "STALE OLD CASE",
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
    localStorage.setItem("sherlock.activeCaseName", "STALE OLD CASE");
    return caseId;
  });

  // Sign out, hard-reload: the lander is signed out but localStorage still
  // holds the stale case identity.
  await googleSignOut(page);
  await page.reload();
  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await pickFile(page, { name: `stale-routing-${RUN}.txt` });
  await expect(page.locator("#notification-viewport")).toContainText("Sign in required", { timeout: 10000 });

  // Re-authenticate with the SAME identity: the app would restore the stale
  // case — the continuation must clear it before ingestion.
  await googleCredSignIn(page);
  await confirmCasePrompt(page, `Post Login Fresh Case 2 ${RUN}`);
  await expect(page.locator("#chronos-import-overlay")).toBeVisible({ timeout: 30000 });

  const fresh = await caseByName(page, `Post Login Fresh Case 2 ${RUN}`);
  expect(fresh).not.toBeNull();
  expect(fresh.id).not.toBe(oldCase);

  // Header renders the fresh case, never the stale name.
  await expect(page.locator("#workspace-title")).toHaveText(`Post Login Fresh Case 2 ${RUN}`);

  // The file was routed to the fresh case, never to the old one.
  const jobs = await jobsForFile(page, `stale-routing-${RUN}.txt`);
  expect(jobs.length).toBe(1);
  expect(jobs[0].projectId).toBe(fresh.id);
  expect(jobs[0].projectId).not.toBe(oldCase);

  const activeId = await page.evaluate(() => localStorage.getItem("sherlock.activeCaseId"));
  expect(activeId).toBe(fresh.id);
});

test("login without a File stays normal: no case, no ingestion", async ({ page }) => {
  await page.goto("/app");
  await expect
    .poll(async () => page.evaluate(() => window.__sherlockLanderAuthStatus), { timeout: 15000 })
    .toBe("unauthenticated");

  await googleCredSignIn(page);
  await page.waitForTimeout(2500);

  await expect(page.locator("#chronos-import-overlay")).toBeHidden();
  await expect(page.locator(".case-prompt-dialog")).toHaveCount(0);
  const jobs = await jobsForFile(page, "continuation.txt");
  expect(jobs.length).toBe(0);
  const c = await counts(page);
  expect(c.ingestFile).toBe(0);
});
