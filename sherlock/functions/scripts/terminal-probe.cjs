const { chromium } = require("D:/Sherlock/node_modules/playwright");
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push("PAGEERROR: " + e.message.slice(0, 250)));
  await page.addInitScript(() => { globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true; });
  await page.goto("http://127.0.0.1:4173/app");
  await page.waitForTimeout(2500);
  await page.evaluate(async () => {
    const { appConfig } = await import("/src/config.js");
    localStorage.setItem(appConfig.privacyAcknowledgementKey, "true");
    const [{ signInAnonymously }, { auth }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
      import("/src/firebaseClient.js")
    ]);
    await signInAnonymously(auth);
  });
  await page.waitForTimeout(2000);
  await page.evaluate(() => { if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace(); });
  await page.waitForTimeout(1500);
  await page.locator("#agent-decisions-launcher").click();
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    localStorage.setItem("sherlock.activeCaseId", "c_readiness");
    localStorage.setItem("sherlock.activeCaseName", "Readiness");
    window.__sherlockCurrentData = { investigation: { id: "inv_readiness", caseId: "c_readiness", status: "processing" } };
    window.__sherlockInvestigations = [{ id: "inv_readiness", caseId: "c_readiness", status: "processing" }];
    window.__adtData = { investigationId: "inv_readiness", decisions: [], tasks: [], claims: [], evidence: [] };
    window.dispatchEvent(new CustomEvent("sherlock:investigation-change", { detail: { investigation: { id: "inv_readiness", caseId: "c_readiness" } } }));
  });
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    window.__sherlockCaseCognition = { caseCognition: "BUILDING" };
    window.dispatchEvent(new CustomEvent("sherlock:cognition-readiness", { detail: { caseCognition: "BUILDING" } }));
  });
  await page.waitForTimeout(1200);
  const info = await page.evaluate(() => ({
    signedIn: window.__sherlockSignedIn,
    projection: window.__sherlockCaseCognition,
    invId: (window.__sherlockCurrentData || {}).investigation?.id,
    stateHTML: document.querySelector(".adt-state")?.innerHTML || "(no .adt-state)",
    filterHTML: document.querySelector(".adt-source-filter")?.innerHTML?.slice(0, 300) || "(no filter row)",
    bodyHTML: document.querySelector(".adt-body")?.innerHTML?.slice(0, 400) || "(no .adt-body)"
  }));
  console.log(JSON.stringify(info, null, 1));
  console.log("ERRORS:", errors.length ? errors.join("\n") : "(none)");
  await browser.close();
  process.exit(0);
})().catch((e) => { console.error("PROBE FAILED:", e && e.message); process.exit(1); });
