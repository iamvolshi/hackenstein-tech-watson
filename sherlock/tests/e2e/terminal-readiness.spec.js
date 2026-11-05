import { expect, test } from "@playwright/test";

// Agent Decision Terminal CURRENT STATE: authoritative active-case cognition
// readiness ONLY. No legacy fallback, no historical decisions, no task-state
// inference may ever produce "Ready for review". The projection must belong
// to the active case; absence is neutral; filters keep the terminal open.

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
  });
});

async function signInDisposableUser(page) {
  await page.evaluate(async () => {
    const { appConfig } = await import("/src/config.js");
    localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    const [{ signInAnonymously }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signInAnonymously(auth);
  });
  await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

async function seedTerminalContext(page) {
  await page.evaluate(() => {
    localStorage.setItem("sherlock.activeCaseId", "c_readiness");
    localStorage.setItem("sherlock.activeCaseName", "Readiness");
    window.__sherlockCurrentData = { investigation: { id: "inv_readiness", caseId: "c_readiness", status: "processing" } };
    window.__sherlockInvestigations = [{ id: "inv_readiness", caseId: "c_readiness", status: "processing" }];
    window.__adtData = { investigationId: "inv_readiness", decisions: [], tasks: [], claims: [], evidence: [] };
    window.dispatchEvent(new CustomEvent("sherlock:investigation-change", { detail: { investigation: { id: "inv_readiness", caseId: "c_readiness" } } }));
  });
  await page.waitForTimeout(800);
}

async function openTerminal(page) {
  await page.evaluate(() => {
    if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace();
  });
  const launcher = page.locator("#agent-decisions-launcher");
  await expect(launcher).toBeVisible({ timeout: 20000 });
  await launcher.click();
  await expect(page.locator("#agent-decisions-terminal")).toBeVisible();
  await seedTerminalContext(page);
  // openPanel triggers an async readiness refresh; let it settle.
  await expect(page.locator(".adt-state-value")).toBeVisible({ timeout: 15000 });
}

async function setProjection(page, caseCognition, caseId = "c_readiness") {
  await page.evaluate(({ caseCognition, caseId }) => {
    window.__sherlockCaseCognition = { caseCognition, caseId };
    window.dispatchEvent(new CustomEvent("sherlock:cognition-readiness", {
      detail: { caseCognition, caseId }
    }));
  }, { caseCognition, caseId });
}

async function clearProjection(page) {
  await page.evaluate(() => {
    window.__sherlockCaseCognition = null;
  });
}

test("CURRENT STATE follows the authoritative active-case projection, never historical decisions", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await openTerminal(page);

  await setProjection(page, "BUILDING");
  await expect(page.locator(".adt-state-value")).toHaveText("Processing", { timeout: 10000 });

  await setProjection(page, "READY");
  await expect(page.locator(".adt-state-value")).toHaveText("Ready for review", { timeout: 10000 });

  await setProjection(page, "FAILED");
  await expect(page.locator(".adt-state-value")).toHaveText("Processing issue", { timeout: 10000 });

  await setProjection(page, "WAITING");
  await expect(page.locator(".adt-state-value")).toHaveText("Waiting", { timeout: 10000 });
});

test("projection absent -> neutral state, NEVER Ready for review", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await openTerminal(page);
  await clearProjection(page);
  await page.evaluate(() => {
    window.dispatchEvent(new CustomEvent("sherlock:cognition-readiness", { detail: { caseCognition: null } }));
  });
  await page.waitForTimeout(500);
  const label = await page.locator(".adt-state-value").textContent();
  expect(label).not.toBe("Ready for review");
  await expect(page.locator(".adt-state-value")).toHaveText("Checking case status");
});

test("projection arrives after the terminal opened -> updates without reopen (ORDER B)", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await openTerminal(page);
  await clearProjection(page);
  await page.evaluate(() => {
    window.dispatchEvent(new CustomEvent("sherlock:cognition-readiness", { detail: { caseCognition: null } }));
  });
  await expect(page.locator(".adt-state-value")).toHaveText("Checking case status", { timeout: 10000 });

  await setProjection(page, "READY");
  await expect(page.locator(".adt-state-value")).toHaveText("Ready for review", { timeout: 10000 });
  await expect(page.locator("#agent-decisions-terminal")).toBeVisible();
});

test("wrong-case READY projection is rejected; the active case decides (ORDER C)", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await openTerminal(page);

  // A READY projection from a DIFFERENT case must not leak into this case.
  await setProjection(page, "READY", "c_other_case");
  await expect(page.locator(".adt-state-value")).toHaveText("Checking case status", { timeout: 10000 });

  // The active case's own projection arrives FAILED.
  await setProjection(page, "FAILED", "c_readiness");
  await expect(page.locator(".adt-state-value")).toHaveText("Processing issue", { timeout: 10000 });
});

test("ALL/AGENT/ERIE filters keep the terminal open", async ({ page }) => {
  await page.goto("/app");
  await signInDisposableUser(page);
  await openTerminal(page);

  const panel = page.locator("#agent-decisions-terminal");
  await setProjection(page, "READY");

  for (const filter of ["ALL", "AGENT", "ERIE", "ALL"]) {
    const btn = page.locator(".adt-source-btn", { hasText: filter });
    await expect(btn).toBeVisible();
    await btn.click();
    await page.waitForTimeout(300);
    await expect(panel).toBeVisible();
    await expect(page.locator(".adt-source-btn.is-active", { hasText: filter })).toBeVisible();
  }
});
