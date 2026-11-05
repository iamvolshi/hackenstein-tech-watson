import { expect, test } from "@playwright/test";

// FREE SHERLOCK Summary download: the Summary surface shows a DOWNLOAD SUMMARY
// button that downloads a Markdown serialization of the EXISTING summary data.
// No payment, no entitlement, no document-export, no WATSON.

test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
        globalThis.__SHERLOCK_USE_FIREBASE_EMULATORS__ = true;
    });
});

async function signIn(page) {
    await page.evaluate(async () => {
        const [{ signInAnonymously }, { auth }] = await Promise.all([
            import("https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js"),
            import("/src/firebaseClient.js")
        ]);
        await signInAnonymously(auth);
    });
    await expect(page.locator("#profile-btn")).toHaveClass(/profile-btn--authenticated/);
}

test("summary surface downloads the displayed findings for free", async ({ page }) => {
    await page.goto("/app");
    await signIn(page);

    await page.evaluate(() => {
        localStorage.setItem("sherlock.activeCaseId", "c_prod");
        localStorage.setItem("sherlock.activeCaseName", "Team Alpha");
        // Same data the summary surface reads (dashboardSync globals + current data).
        window.__sherlockIndexedCaseStats = () => ({
            artifacts: 12,
            conversations: 3,
            messages: 40,
            sources: 1,
            timelineEvents: 25,
            recoveredFiles: 9,
            sourceName: "Team Alpha Export.json",
            caseName: "Team Alpha",
            dateRange: { start: new Date("2026-08-01T00:00:00Z"), end: new Date("2026-08-10T00:00:00Z") }
        });
        window.__sherlockTemporalSummaries = () => ([
            {
                tier: "day",
                summaryId: "day_2026-08-01",
                dateKey: "2026-08-01",
                evidenceCount: 4,
                narrative: "The team pivoted the architecture plan on day one.",
                sections: { dominantThemes: ["architecture"], decisionsMade: ["Chose modular build"], openQuestions: ["Who owns the API contract?"] },
                sourceIds: ["src-a"]
            }
        ]);
        window.__sherlockCurrentData = {
            investigation: { id: "inv-1", title: "Is the project on schedule?" },
            synthesis: {
                summary: "SHERLOCK reconstructed the project timeline.",
                conclusion: "The project is behind schedule.",
                keyFindings: ["The team pivoted to a modular build.", "Milestones slipped by two weeks."],
                structuredFindings: [
                    { id: "f1", confidence: 0.82, supportingEvidence: ["e1", "e2", "e3"], conflictingEvidence: ["e4"] },
                    { id: "f2", confidence: null, supportingEvidence: [], conflictingEvidence: [] }
                ],
                contradictions: [{ statement: "Schedule conflicts with staffing notes.", status: "unresolved" }],
                recommendations: ["Reconcile the staffing timeline."],
                confidence: 0.82,
                evidenceQuality: "strong"
            },
            findings: [{ id: "f1", statement: "The team pivoted to a modular build.", agent: "sherlock", createdAt: new Date() }],
            evidence: [{ id: "e1" }, { id: "e2" }, { id: "e3" }, { id: "e4" }],
            claims: [{ status: "confirmed" }, { status: "confirmed" }, { status: "confirmed" }, { status: "disputed" }, { status: "unknown" }],
            decisions: [{ agent: "sherlock", id: "d1" }],
            tasks: [{ id: "t1", title: "Pivot decision recorded", status: "complete", updatedAt: new Date() }]
        };
    });

    await page.evaluate(() => { if (typeof window.sherlockEnterWorkspace === "function") window.sherlockEnterWorkspace(); });
    await page.evaluate(() => { if (typeof window.__sherlockActivateWorkspace === "function") window.__sherlockActivateWorkspace("view-observatory"); });
    await page.evaluate(() => { window.dispatchEvent(new CustomEvent("sherlock:chronos-state")); });

    const root = page.locator("#results-summary-root");
    await expect(root).toContainText("SHERLOCK SUMMARY");
    await expect(root).toContainText("Case Summary");
    await expect(root).toContainText("The team pivoted to a modular build.");

    const downloadBtn = page.locator(".rs-basic-download");
    await expect(downloadBtn).toBeVisible();
    await expect(downloadBtn).toHaveText("DOWNLOAD SUMMARY");

    const surfaceText = await root.innerText();
    for (const forbidden of ["$5", "buy", "ticket", "entitlement", "purchase"]) {
        expect(surfaceText.toLowerCase()).not.toContain(forbidden);
    }

    const [download] = await Promise.all([
        page.waitForEvent("download"),
        downloadBtn.click()
    ]);
    expect(download.suggestedFilename()).toMatch(/^SHERLOCK-Summary-team-alpha\.md$/);

    const stream = await download.createReadStream();
    const content = await new Promise((resolve, reject) => {
        let data = "";
        stream.on("data", (chunk) => { data += chunk; });
        stream.on("end", () => resolve(data));
        stream.on("error", reject);
    });

    expect(content).toContain("# SHERLOCK Summary");
    expect(content).toContain("- Case: Team Alpha");
    expect(content).toContain("## SHERLOCK SUMMARY");
    expect(content).toContain("SHERLOCK indexed 12 artifacts");
    expect(content).toContain("## SHERLOCK INITIAL BREAKDOWN");
    expect(content).toContain("The team pivoted the architecture plan on day one.");
    expect(content).toContain("## Investigation Outcome");
    expect(content).toContain("## Confidence");
    expect(content).toContain("High (82%)");
    expect(content).toContain("## Key Findings");
    expect(content).toContain("The team pivoted to a modular build.");
    expect(content).toContain("## Unresolved Items");
    expect(content).toContain("Schedule conflicts with staffing notes.");
    expect(content).toContain("## Recommended Next Actions");
    expect(content).toContain("## Evidence Summary");
    expect(content).toContain("- Total Evidence: 12");
    expect(content).toContain("## Recent Timeline");
    for (const forbidden of ["$5", "Buy 1 Ticket", "entitlement", "recover/export up to 500"]) {
        expect(content.toLowerCase()).not.toContain(forbidden.toLowerCase());
    }
});