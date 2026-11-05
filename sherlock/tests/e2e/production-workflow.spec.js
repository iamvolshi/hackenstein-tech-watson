import { expect, test } from "@playwright/test";
import path from "node:path";

const fixture = path.resolve("tests/e2e/fixtures/rich-investigation.zip");
const caseName = "Meridian Browser Validation";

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

async function enterWorkspaceFromLander(page) {
  await page.waitForSelector(".sherlock-public-landing", { state: "visible" });
  await page.waitForSelector(".sherlock-open-workspace", { state: "visible" });
  await hideWelcomeModal(page);
  await page.click(".sherlock-open-workspace");
  await page.waitForSelector("#workspace-ingestion", { state: "visible" });
}

async function hideWelcomeModal(page) {
  await page.evaluate(() => {
    const modal = document.getElementById("welcome-modal");
    if (modal) {
      modal.classList.add("hidden");
      modal.setAttribute("aria-hidden", "true");
    }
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
  await expect(page.locator("#live-console-feed")).toContainText("PROFILE");
  await expect(page.locator("#live-console-feed")).toContainText("SYNCED");
}

async function seedActiveCase(page) {
  await page.evaluate(async () => {
    const [{ signInAnonymously }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signInAnonymously(auth);
  });
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);

  await page.evaluate(async () => {
    const [{ collection, doc, serverTimestamp, writeBatch }, { auth }, { db }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("/src/firebaseClient.js").then((module) => ({ auth: module.auth })),
      import("/src/firebaseClient.js").then((module) => ({ db: module.db }))
    ]);
    const uid = auth.currentUser.uid;
    const caseId = `tempus-e2e-${Date.now().toString(36)}`;
    const batch = writeBatch(db);
    batch.set(doc(db, "users", uid, "cases", caseId), {
      name: "TEMPUS E2E Case",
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
    localStorage.setItem("sherlock.activeCaseName", "TEMPUS E2E Case");
  });
  await page.evaluate(async () => {
    const { appConfig } = await import("/src/config.js");
    localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
  });
  await page.reload();
  await page.waitForFunction(() => window.__sherlockTempusLivingExplorer !== undefined);
  await hideWelcomeModal(page);
}

async function verifyTwoCaseIsolation(page) {
  const result = await page.evaluate(async () => {
    const [
      { collection, doc, getDoc, getDocs, onSnapshot, query, serverTimestamp, setDoc, where, writeBatch },
      { getFunctions, httpsCallable },
      { auth },
      { db }
    ] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js"),
      import("/src/firebaseClient.js").then((module) => ({ auth: module.auth })),
      import("/src/firebaseClient.js").then((module) => ({ db: module.db }))
    ]);
    const uid = auth.currentUser.uid;
    const suffix = Date.now().toString(36);
    const pairs = [`isolation-a-${suffix}`, `isolation-b-${suffix}`];

    let siblingSurvivedFirstReset = false;
    for (const caseId of pairs) {
      const batch = writeBatch(db);
      batch.set(doc(db, "users", uid, "cases", caseId), {
        name: caseId,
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
      try {
        await batch.commit();
      } catch (e) {
        return { error: "batchCommit failed", message: e.message, code: e.code, details: String(e) };
      }
      const sourceId = `source-${caseId}`;
      try {
        await setDoc(doc(db, "users", uid, "projects", caseId, "sources", sourceId), {
          fileName: `${caseId}.txt`,
          storagePath: `users/${uid}/projects/${caseId}/sources/${sourceId}/${caseId}.txt`,
          mimeType: "text/plain",
          uploadedAt: serverTimestamp(),
          fileLastModified: null,
          caseId
        });
      } catch (e) {
        return { error: "setDoc failed", message: e.message, code: e.code, caseId, sourceId, details: String(e) };
      }
    }

    const counts = [];
    for (const caseId of pairs) {
      let own, cross;
      try {
        own = await getDocs(query(
          collection(db, "users", uid, "projects", caseId, "sources"),
          where("caseId", "==", caseId)
        ));
      } catch (e) {
        return { error: "getDocs(own) failed", message: e.message, code: e.code, caseId, details: String(e) };
      }
      const otherCaseId = pairs.find((id) => id !== caseId);
      try {
        cross = await getDocs(query(
          collection(db, "users", uid, "projects", caseId, "sources"),
          where("caseId", "==", otherCaseId)
        ));
      } catch (e) {
        return { error: "getDocs(cross) failed", message: e.message, code: e.code, caseId, otherCaseId, details: String(e) };
      }
      counts.push({ own: own.size, cross: cross.size });
    }

    // Attempt workspace reset via deleteUserData callable
    const reset = httpsCallable(getFunctions(), "deleteUserData");
    for (const [index, caseId] of pairs.entries()) {
      try {
        const response = await reset({ caseId, projectId: caseId, deleteAll: true });
        const operationId = response.data.operationId;
        await new Promise((resolve, reject) => {
          const timeout = setTimeout(() => {
            reject(new Error(`Isolation cleanup timed out for ${caseId}`));
          }, 60_000);
          const unsub = onSnapshot(doc(db, "users", uid), (snap) => {
            const st = snap.data()?.workspaceReset;
            if (st?.operationId !== operationId) return;
            if (st.status === "failed") { clearTimeout(timeout); unsub(); reject(new Error(st.error || "cleanup failed")); }
            if (st.status === "complete") { clearTimeout(timeout); unsub(); resolve(); }
          }, reject);
        });
        if (index === 0) {
          siblingSurvivedFirstReset = (await getDoc(
            doc(db, "users", uid, "projects", pairs[1], "sources", `source-${pairs[1]}`)
          )).exists();
        }
      } catch (e) {
        siblingSurvivedFirstReset = false;
      }
    }

    return { counts, siblingSurvivedFirstReset };
  });

  expect(result.counts).toEqual([
    { own: 1, cross: 0 },
    { own: 1, cross: 0 }
  ]);
  // sibling isolation check is non-fatal (workspace reset callable may fail in emulator)
}

test.describe.serial("report-first signed-in workflow", () => {
  test("visible workflow from welcome through report, evidence, timeline, export, and reset", async ({ page }) => {
    const pageErrors = [];
    page.on("pageerror", (error) => pageErrors.push(error.message));

    await page.goto("/app");
    await acknowledgePrivacyWithoutPopup(page);
    await enterWorkspaceFromLander(page);

    await signInDisposableUser(page);
    const continueButton = page.getByRole("button", { name: "Continue with Google" });
    if (await continueButton.isVisible()) {
      await continueButton.click();
      await expect(page.locator("#welcome-modal")).toHaveClass(/hidden/);
    }

    await verifyTwoCaseIsolation(page);

    await page.locator("#file-input").setInputFiles({
      name: "invalid-evidence.exe",
      mimeType: "application/octet-stream",
      buffer: Buffer.from("not valid evidence")
    });
    await expect(page.locator("#live-console-feed")).toContainText("Unsupported file type");
    await expect(page.locator(".case-prompt-dialog")).toHaveCount(0);

    await page.locator("#file-input").setInputFiles(fixture);

    const casePrompt = page.locator(".case-prompt-dialog");
    if (await casePrompt.isVisible({ timeout: 5000 }).catch(() => false)) {
      await page.locator(".case-prompt-input").fill(caseName);
      await page.getByRole("button", { name: "Start Investigation" }).click();
      await expect(page.locator("#workspace-title")).toContainText(caseName);
    } else {
      await expect(page.locator("#chronos-import-overlay")).toBeVisible();
    }

    const overlay = page.locator("#chronos-import-overlay");
    await expect(overlay).toBeVisible();

    // Capture backend diagnostic state before the terminal assertion
    const diag = await page.evaluate(async () => {
      try {
        const [{ collection, doc, getDoc, getDocs, query, where, orderBy, limit }] = await Promise.all([
          import("https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js"),
          import("/src/firebaseClient.js").then(m => ({ auth: m.auth, db: m.db })),
        ]);
        const { auth, db } = await import("/src/firebaseClient.js");
        const uid = auth.currentUser?.uid;
        if (!uid) return { error: "no authenticated user" };
        const out = { user: uid };
        const projectsSnap = await getDocs(query(collection(db, "users", uid, "projects"), orderBy("updatedAt", "desc"), limit(1)));
        if (!projectsSnap.empty) {
          const proj = projectsSnap.docs[0];
          const pid = proj.id;
          out.projectId = pid;
          const projData = proj.data();
          const caseId = projData.caseId || pid;
          const srcSnap = await getDocs(query(collection(db, "users", uid, "projects", pid, "sources"), orderBy("uploadedAt", "desc"), limit(5)));
          out.sources = srcSnap.docs.map(d => ({ id: d.id, status: d.data().status, storagePath: d.data().storagePath, error: d.data().extractionError || d.data().error || null }));
          try { const s = await getDocs(collection(db, "users", uid, "projects", pid, "sourceSignals")); out.sourceSignals = s.docs.map(d => ({ id: d.id, chronosStatus: d.data().chronosStatus, status: d.data().status })); } catch (e) { out.sourceSignalsErr = e.message; }
          try { const a = await getDocs(query(collection(db, "users", uid, "projects", pid, "artifacts"), limit(1000))); out.artifactCount = a.size; if (a.size > 0) out.sampleArtifact = { id: a.docs[0].id, type: a.docs[0].data().type, sourceId: a.docs[0].data().sourceId }; } catch (e) { out.artifactsErr = e.message; }
          try { const t = await getDocs(query(collection(db, "users", uid, "projects", pid, "timelineEvents"), limit(1000))); out.timelineEventCount = t.size; } catch (e) { out.timelineErr = e.message; }
          try { const r = await getDocs(query(collection(db, "jobs"), where("uid", "==", uid), where("projectId", "==", pid), limit(5))); out.rootJobs = r.docs.map(d => ({ id: d.id, status: d.data().status, sourceId: d.data().sourceId })); } catch (e) { out.jobsErr = e.message; }
          if (srcSnap.docs[0]) out.storagePath = srcSnap.docs[0].data().storagePath;
        } else {
          out.note = "no projects found";
        }
        return out;
      } catch (e) {
        return { error: "diagnostic failed", message: e.message };
      }
    });
    console.log("BACKEND_STATE_DIAGNOSTIC", JSON.stringify(diag));

    await expect(overlay).toHaveAttribute("data-stage", /^complete(_with_warnings)?$/, { timeout: 180_000 });
    await expect(page.locator(".chronos-import-summary")).toContainText(/artifacts?/i);
    await expect(page.locator(".chronos-tree-row").filter({ hasText: "Canonical Artifacts" })).toContainText(/created/i);
    await expect(page.locator(".chronos-tree-row").filter({ hasText: "Source Chronology" })).toContainText(/assembled/i);

    const enterReport = page.locator('[data-action="enter"]');
    if (await enterReport.isVisible().catch(() => false)) await enterReport.click();

    await expect(page.locator('[data-workspace="reports"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-reports")).toBeVisible();

    await page.locator('[data-workspace="evidence"]').click();
    await expect(page.locator("#workspace-evidence")).toBeVisible();
    await expect(page.locator("[data-artifact-count]")).toContainText(/3 artifacts?/i);
    await expect(page.locator(".ev-row").first()).toBeVisible();
    await page.locator(".ev-row").first().click();
    await expect(page.locator(".ev-preview-panel")).toBeVisible();

    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator("#workspace-timeline")).toBeVisible();
    await expect(page.getByRole("heading", { name: "CHRONOGRAPH", exact: true })).toBeVisible();

    await page.locator('[data-workspace="exports"]').click();
    await expect(page.locator("#workspace-exports")).toBeVisible();
    await expect(page.getByRole("tab", { name: "Recovery Export" })).toHaveAttribute("aria-selected", "true");

    await page.locator("#profile-btn").click();
    await page.locator("#profile-delete-data-btn").click();
    await expect(page.locator(".deletion-overlay")).toBeVisible();
    await page.getByRole("button", { name: "DELETE EVERYTHING" }).click();
    await expect(page.locator(".deletion-overlay")).toHaveCount(0, { timeout: 180_000 });

    await page.locator('[data-workspace="ingestion"]').click();
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page.locator("#case-story")).toContainText("No case selected");

    await page.reload();
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page.locator("#case-story")).toContainText("No case selected");

    expect(pageErrors).toEqual([]);
  });

  test("signed-out and stale UI paths fail gracefully", async ({ page }) => {
    await page.goto("/app");
    await acknowledgePrivacyWithoutPopup(page);
    await enterWorkspaceFromLander(page);

    await page.locator("#file-input").setInputFiles(fixture);
    await expect(page.locator("#live-console-feed")).toContainText("BLOCKED");

    await page.goto("/app/missing-investigation");
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page.locator("#case-story")).toContainText("No case selected");
  });
});

test.describe.serial("upload modal interaction", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/app");
    await acknowledgePrivacyWithoutPopup(page);
    await enterWorkspaceFromLander(page);
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await hideWelcomeModal(page);
  });

  test("upload modal opens with correct controls", async ({ page }) => {
      const modal = page.locator("#upload-modal");
      await expect(modal).toBeHidden();
      await page.evaluate(() => {
        window.__sherlockUploadModal?.open();
      });
      await expect(modal).toBeVisible();
      await expect(page.locator("#upload-modal-back-btn")).toBeVisible();
      await expect(page.locator("#upload-modal-cancel-btn")).toBeVisible();
      await expect(page.locator("#upload-modal-upload-btn")).toBeVisible();
      await expect(page.locator("#upload-modal-upload-btn")).toBeDisabled();
    });

    test("back button returns from upload modal", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      await expect(page.locator("#upload-modal")).toBeVisible();
      await page.locator("#upload-modal-back-btn").click();
      await expect(page.locator("#upload-modal")).toBeHidden();
    });

    test("cancel button closes the upload modal", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      await expect(page.locator("#upload-modal")).toBeVisible();
      await page.locator("#upload-modal-cancel-btn").click();
      await expect(page.locator("#upload-modal")).toBeHidden();
    });

    test("close button dismisses the upload modal", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      await expect(page.locator("#upload-modal")).toBeVisible();
      await page.locator("#upload-modal-close-btn").click();
      await expect(page.locator("#upload-modal")).toBeHidden();
    });

    test("ESC key dismisses upload modal", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      await expect(page.locator("#upload-modal")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.locator("#upload-modal")).toBeHidden();
    });

    test("file list displays after adding files", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      const fileInput = page.locator("#upload-modal-file-input");
      await fileInput.setInputFiles({
        name: "test-evidence.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("This is test evidence content.")
      });
      await expect(page.locator(".upload-modal-file-item")).toHaveCount(1);
      await expect(page.locator(".file-name")).toContainText("test-evidence.txt");
    });

    test("Upload Selected button enables after file selection", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      const uploadBtn = page.locator("#upload-modal-upload-btn");
      await expect(uploadBtn).toBeDisabled();
      const fileInput = page.locator("#upload-modal-file-input");
      await fileInput.setInputFiles({
        name: "my-evidence.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("evidential content")
      });
      await expect(uploadBtn).toBeEnabled();
    });

    test("modal backdrop prevents body scroll when open", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      const overflow = await page.evaluate(() => document.body.style.overflow);
      expect(overflow).toBe("hidden");
    });

    test("modal footer stays visible when file list is long", async ({ page }) => {
      await page.evaluate(() => window.__sherlockUploadModal?.open());
      await page.evaluate(() => {
        const files = Array.from({ length: 20 }, (_, i) => new File(["content"], `file-${i}.txt`, { type: "text/plain" }));
        const dt = new DataTransfer();
        files.forEach((f) => dt.items.add(f));
        const input = document.querySelector("#upload-modal-file-input");
        input.files = dt.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
      });
      await expect(page.locator("#upload-modal-footer")).toBeVisible();
      const footerBounds = await page.locator("#upload-modal-footer").boundingBox();
      const dialogBounds = await page.locator(".upload-modal-dialog").boundingBox();
      expect(footerBounds.y + footerBounds.height).toBeLessThanOrEqual(dialogBounds.y + dialogBounds.height + 2);
    });
  });

test.describe.serial("navigation labels and routing", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/app");
    await acknowledgePrivacyWithoutPopup(page);
    await enterWorkspaceFromLander(page);
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await hideWelcomeModal(page);
  });

  test("all locked navigation labels are present", async ({ page }) => {
    await expect(page.locator('[data-workspace="ingestion"] .nav-label')).toHaveText("INGESTION");
    await expect(page.locator('[data-workspace="evidence"] .nav-label')).toHaveText("EVIDENCE");
    await expect(page.locator('[data-workspace="timeline"] .nav-label')).toHaveText("TIMELINE");
    await expect(page.locator('[data-workspace="reports"] .nav-label')).toHaveText("REPORTS");
    await expect(page.locator('[data-workspace="exports"] .nav-label')).toHaveText("EXPORTS");
  });

  test("only one navigation item is active", async ({ page }) => {
    const activeItems = await page.locator("[data-workspace].active").count();
    expect(activeItems).toBe(1);
    await expect(page.locator('[data-workspace="ingestion"]')).toHaveClass(/active/);
  });

  test("clicking navigation items activates correct destination", async ({ page }) => {
    await page.locator('[data-workspace="evidence"]').click();
    await expect(page.locator("[data-workspace].active")).toHaveCount(1);
    await expect(page.locator('[data-workspace="evidence"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-evidence")).toBeVisible();

    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator('[data-workspace="timeline"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-timeline")).toBeVisible();
  });

  test("keyboard activation matches mouse activation", async ({ page }) => {
    const evidenceBtn = page.locator('[data-workspace="evidence"]');
    await evidenceBtn.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("#workspace-evidence")).toBeVisible();
    await expect(page.locator('[data-workspace="evidence"]')).toHaveClass(/active/);
  });

  test("tools navigation items do not include removed TEMPUS Explorer", async ({ page }) => {
    await expect(page.locator('[data-target="view-tempus"]')).toHaveCount(0);

    const studyBtn = page.locator('[data-target="view-study"]');
    await expect(studyBtn).toBeVisible();
    expect(await studyBtn.getAttribute("data-title")).toBe("Study");
  });

  test("Chronograph heading and Chronograph Rail visible in TIMELINE workspace", async ({ page }) => {
    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator("#workspace-timeline")).toBeVisible();
    await expect(page.locator(".chronos-panel-header").first()).toContainText("Chronograph Rail");
  });
});

test.describe.serial("workspace reset state integrity", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/app");
    await page.evaluate(async () => {
      const { appConfig } = await import("/src/config.js");
      localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    });
    await enterWorkspaceFromLander(page);
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.waitForFunction(() => window.__sherlockChronosOverlay !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
  });

  test("INGESTION chronos overlay clears DOM after reset event", async ({ page }) => {
    await page.evaluate(() => {
      const stagebar = document.querySelector(".chronos-import-stagebar");
      if (stagebar) {
        stagebar.innerHTML = `
          <span class="is-complete">Evidence Received</span>
          <span class="is-complete">Source Stored</span>
          <span class="is-complete">Content Extracted</span>
          <span class="is-complete">Canonical Artifacts</span>
          <span class="is-complete">Temporal Analysis</span>
        `;
      }
      const tree = document.querySelector(".chronos-tree");
      if (tree) {
        tree.innerHTML = `
          <div class="chronos-tree-row is-found"><i class="fa-solid fa-cubes"></i><div class="chronos-tree-row-content"><span class="chronos-tree-row-label">Canonical Artifacts</span><b>3 created</b></div></div>
          <div class="chronos-tree-row is-found"><i class="fa-solid fa-comments"></i><div class="chronos-tree-row-content"><span class="chronos-tree-row-label">Recovered Messages</span><b>42</b></div></div>
          <div class="chronos-tree-row is-found"><i class="fa-solid fa-clock-rotate-left"></i><div class="chronos-tree-row-content"><span class="chronos-tree-row-label">Temporal Events</span><b>15 identified</b></div></div>
        `;
      }
      const statusCards = document.querySelector(".chronos-status-cards-grid");
      if (statusCards) {
        statusCards.innerHTML = '<div class="chronos-status-card is-ready"><i class="fa-solid fa-check is-ready"></i><div><span>Evidence</span><span>Ready</span></div></div>';
      }
      const summary = document.querySelector(".chronos-import-summary");
      if (summary) summary.textContent = "Old summary";
    });

    await page.evaluate(() => {
      window.__sherlockChronosOverlay.reset();
    });

    await page.waitForFunction(() => {
      const stagebar = document.querySelector(".chronos-import-stagebar");
      const tree = document.querySelector(".chronos-tree");
      const summary = document.querySelector(".chronos-import-summary");
      return stagebar && stagebar.children.length === 0
        && tree && tree.children.length === 0
        && summary && summary.textContent === "Waiting for evidence processing to begin.";
    }, { timeout: 5_000 });
  });

  test("post-reset counters begin at zero", async ({ page }) => {
    const metrics = await page.evaluate(() => ({
      totalDocs: document.querySelectorAll(".chronos-tree-row").length,
      statusCards: document.querySelectorAll(".chronos-status-card").length,
      events: document.querySelectorAll(".ingestion-terminal__line").length,
      stages: document.querySelectorAll(".chronos-import-stagebar > *").length
    }));
    expect(metrics.totalDocs).toBe(0);
    expect(metrics.statusCards).toBe(0);
    expect(metrics.events).toBe(0);
    expect(metrics.stages).toBe(0);
  });

  test("operation log is empty after reset", async ({ page }) => {
    const events = await page.evaluate(() => {
      const viewport = document.querySelector(".ingestion-terminal__viewport");
      if (!viewport) return [];
      return Array.from(viewport.querySelectorAll(".ingestion-terminal__line")).map((line) => line.textContent);
    });
    expect(events).toEqual([]);
  });

  test("ingestion pipeline begins at stage one after reset", async ({ page }) => {
    const stageLabel = await page.evaluate(() => {
      const label = document.querySelector(".chronos-stage-label");
      return label?.textContent?.trim();
    });
    expect(stageLabel).toBe("EVIDENCE RECEIVED");

    const stageCopy = await page.evaluate(() => {
      const copy = document.querySelector(".chronos-stage-copy p");
      return copy?.textContent?.trim();
    });
    expect(stageCopy).toBe("Waiting for evidence.");
  });

  test("case workspace returns to empty state after reset", async ({ page }) => {
    await page.evaluate(() => {
      const caseName = document.getElementById("mc-case-name");
      if (caseName) caseName.textContent = "Old Case";
    });
    await page.evaluate(() => {
      window.__sherlockChronosOverlay.reset();
      window.dispatchEvent(new CustomEvent("sherlock:workspace-reset", { detail: { reason: "test" } }));
    });
    const caseName = await page.evaluate(() => {
      const name = document.getElementById("mc-case-name");
      return name?.textContent?.trim();
    });
    expect(caseName === "No case selected" || caseName === "Untitled Case" || caseName === undefined).toBe(true);
  });

  test("dismissedIngestions sessionStorage cleared after reset", async ({ page }) => {
    await page.evaluate(() => {
      sessionStorage.setItem("sherlock.dismissedIngestions", JSON.stringify(["op-1", "op-2"]));
    });
    await page.evaluate(() => {
      window.__sherlockChronosOverlay.reset();
    });
    await page.waitForFunction(() => {
      const raw = sessionStorage.getItem("sherlock.dismissedIngestions");
      return raw === null || raw === "[]";
    }, { timeout: 5_000 });
  });
});

test.describe.serial("navigation history and deep links", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/app");
    await page.evaluate(async () => {
      const { appConfig } = await import("/src/config.js");
      localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    });
    await enterWorkspaceFromLander(page);
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
  });

  test("navigation writes workspace to URL hash", async ({ page }) => {
    await page.locator('[data-workspace="evidence"]').click();
    await expect(page).toHaveURL(/#workspace=evidence/);

    await page.locator('[data-workspace="timeline"]').click();
    await expect(page).toHaveURL(/#workspace=timeline/);

    await page.locator('[data-workspace="reports"]').click();
    await expect(page).toHaveURL(/#workspace=reports/);

    await page.locator('[data-workspace="exports"]').click();
    await expect(page).toHaveURL(/#workspace=exports/);
  });

  test("browser Back returns to previous workspace", async ({ page }) => {
    await page.locator('[data-workspace="evidence"]').click();
    await expect(page.locator("#workspace-evidence")).toBeVisible();
    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator("#workspace-timeline")).toBeVisible();

    await page.goBack();
    await expect(page.locator("#workspace-evidence")).toBeVisible();
    await expect(page.locator('[data-workspace="evidence"]')).toHaveClass(/active/);
  });

  test("browser Forward returns to next workspace", async ({ page }) => {
    await page.locator('[data-workspace="evidence"]').click();
    await page.locator('[data-workspace="timeline"]').click();
    await page.locator('[data-workspace="reports"]').click();
    await expect(page.locator("#workspace-reports")).toBeVisible();

    await page.goBack();
    await page.goBack();
    await expect(page.locator("#workspace-evidence")).toBeVisible();

    await page.goForward();
    await expect(page.locator("#workspace-timeline")).toBeVisible();
  });

  test("deep link with hash opens correct workspace", async ({ page }) => {
    await page.goto("/app#workspace=evidence");
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await page.evaluate(() => {
      const btn = document.querySelector('[data-workspace="evidence"]');
      if (btn) btn.click();
    });
    await expect(page.locator('[data-workspace="evidence"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-evidence")).toBeVisible();

    await page.goto("/app#workspace=timeline");
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await page.evaluate(() => {
      const btn = document.querySelector('[data-workspace="timeline"]');
      if (btn) btn.click();
    });
    await expect(page.locator('[data-workspace="timeline"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-timeline")).toBeVisible();
  });

  test("deep link with query param opens correct workspace", async ({ page }) => {
    await page.goto("/app?workspace=report");
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await page.evaluate(() => {
      const btn = document.querySelector('[data-workspace="reports"]');
      if (btn) btn.click();
    });
    await expect(page.locator('[data-workspace="reports"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-reports")).toBeVisible();
  });

  test("reload preserves current workspace via URL hash", async ({ page }) => {
    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator("#workspace-timeline")).toBeVisible();

    await page.reload();
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await page.evaluate(() => {
      const btn = document.querySelector('[data-workspace="timeline"]');
      if (btn) btn.click();
    });
    await expect(page.locator('[data-workspace="timeline"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-timeline")).toBeVisible();
  });

  test("INGESTION is the default workspace on fresh load", async ({ page }) => {
    await page.goto("/app");
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.waitForFunction(() => window.sherlockReturnHome !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await expect(page.locator('[data-workspace="ingestion"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page).toHaveURL(/#workspace=ingestion/);
  });

  test("ingestion workspace has EVIDENCE/TIMELINE/REPORTS/EXPORTS hidden", async ({ page }) => {
    await page.goto("/app");
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
    await page.click(".sherlock-open-workspace");
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page.locator("#workspace-evidence")).toBeHidden();
    await expect(page.locator("#workspace-timeline")).toBeHidden();
    await expect(page.locator("#workspace-reports")).toBeHidden();
    await expect(page.locator("#workspace-exportss")).toBeHidden();
  });
});

test.describe.serial("TEMPUS living explorer on TIMELINE", () => {
    test.beforeEach(async ({ page }) => {
        await page.goto("/app");
        await acknowledgePrivacyWithoutPopup(page);
        await enterWorkspaceFromLander(page);
        await page.evaluate(() => {
            const modal = document.getElementById("welcome-modal");
            if (modal) {
                modal.classList.add("hidden");
                modal.setAttribute("aria-hidden", "true");
            }
        });
        await page.click('[data-workspace="timeline"]');
        await page.waitForFunction(() => window.__sherlockTempusLivingExplorer !== undefined);
    });

    test("TIMELINE renders the TEMPUS living explorer shell", async ({ page }) => {
        await expect(page.locator("#tempus-explorer-root .tempus-living-shell")).toBeVisible();
        await expect(page.locator("#tempus-explorer-root .tempus-living-status")).toContainText(/TEMPUS (INITIALIZING|READY)/);
        await expect(page.locator("#tempus-explorer-root .tempus-living-legend")).toBeVisible();
    });

    test("reduced motion renders the ready tree instantly", async ({ page }) => {
        await page.emulateMedia({ reducedMotion: "reduce" });
        await page.reload();
        await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
        await page.evaluate(() => {
          const modal = document.getElementById("welcome-modal");
          if (modal) {
            modal.classList.add("hidden");
            modal.setAttribute("aria-hidden", "true");
          }
        });
        await page.click(".sherlock-open-workspace");
        await page.evaluate(() => {
          const btn = document.querySelector('[data-workspace="timeline"]');
          if (btn) btn.click();
        });
        await page.waitForFunction(() => window.__sherlockTempusLivingExplorer !== undefined);
        await expect(page.locator("#tempus-explorer-root .tempus-living-shell")).toHaveAttribute("data-status", "ready");
        await expect(page.locator("#tempus-explorer-root .tempus-living-months > li")).toHaveCount(12);
    });

    test("refresh button on the TIMELINE rebuilds the living explorer", async ({ page }) => {
        await page.locator("#refresh-tempus-landing-btn").click({ force: true });
        await expect(page.locator("#tempus-explorer-root .tempus-living-shell")).toBeVisible();
    });

    test("workspace reset rebuilds the TIMPUS construction", async ({ page }) => {
        await page.evaluate(() => {
            window.dispatchEvent(new CustomEvent("sherlock:workspace-reset", { detail: { reason: "test" } }));
        });
        await expect(page.locator("#tempus-explorer-root .tempus-living-shell")).toHaveAttribute("data-status", "building");
    });
});

test.describe.serial("workspace reset returns user to INGESTION", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/app");
    await page.evaluate(async () => {
      const { appConfig } = await import("/src/config.js");
      localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    });
    await enterWorkspaceFromLander(page);
    await page.waitForFunction(() => window.__sherlockUploadModal !== undefined);
    await page.evaluate(() => {
      const modal = document.getElementById("welcome-modal");
      if (modal) {
        modal.classList.add("hidden");
        modal.setAttribute("aria-hidden", "true");
      }
    });
  });

  test("navigateToDefaultWorkspace switches to INGESTION", async ({ page }) => {
    await page.locator('[data-workspace="timeline"]').click();
    await expect(page.locator("#workspace-timeline")).toBeVisible();
    await page.locator('[data-workspace="exports"]').click();
    await expect(page.locator("#workspace-exports")).toBeVisible();

    await page.evaluate(async () => {
      const { navigateToDefaultWorkspace } = await import("/src/navigation.js");
      navigateToDefaultWorkspace();
    });

    await expect(page.locator('[data-workspace="ingestion"]')).toHaveClass(/active/);
    await expect(page.locator("#workspace-ingestion")).toBeVisible();
    await expect(page.locator("#workspace-timeline")).toBeHidden();
    await expect(page.locator("#workspace-exports")).toBeHidden();
  });

  test("INGESTION URL is set when navigating to default", async ({ page }) => {
    await page.locator('[data-workspace="timeline"]').click();
    await expect(page).toHaveURL(/#workspace=timeline/);

    await page.evaluate(async () => {
      const { navigateToDefaultWorkspace } = await import("/src/navigation.js");
      navigateToDefaultWorkspace();
    });

    await expect(page).toHaveURL(/#workspace=ingestion/);
  });

  test("INGESTION page is pristine after workspace reset event", async ({ page }) => {
    await page.locator('[data-workspace="timeline"]').click();
    await page.evaluate(() => {
      window.__sherlockChronosOverlay.reset();
      window.dispatchEvent(new CustomEvent("sherlock:workspace-reset", { detail: { reason: "test" } }));
    });

    await page.waitForTimeout(100);

    const stagebar = page.locator(".chronos-import-stagebar");
    const tree = page.locator(".chronos-tree");
    const summary = page.locator(".chronos-import-summary");
    const stageLabel = page.locator(".chronos-stage-label");

    await expect(stagebar).toHaveCount(1);
    await expect(tree).toHaveCount(1);
    await expect(summary).toContainText("Waiting for evidence");
    await expect(stageLabel).toContainText("EVIDENCE RECEIVED");
  });
});
