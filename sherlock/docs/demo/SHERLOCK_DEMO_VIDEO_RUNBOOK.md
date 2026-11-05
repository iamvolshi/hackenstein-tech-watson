# SHERLOCK Demo Video Runbook

**Status:** READY FOR LIVE CAPTURE (build + verification passed; live capture requires a signed-in session — see "Pre-recording setup").

---

## 1. Demo goal

Show SHERLOCK as an evidence-investigation tool in one filmable pass:

```text
SHERLOCK indexes messy evidence.
SHERLOCK reconstructs what happened.
SHERLOCK lets the user inspect the record.
SHERLOCK produces an evidence-derived initial breakdown.
SHERLOCK can answer against the indexed case record.
WATSON is the premium deep-investigation/reporting path (locked upsell).
Exports package finished work.
```

## 2. Golden case

| Field | Value |
|---|---|
| Case name | Meridian Integrity Review |
| Case id | `meridian-golden` |
| Content | 3 conversations (Meridian integrity review, Meridian timeline reconstruction, Meridian remediation decision), Alice/Bob/Charlie, dates 2026-06-03/04, a release-checksum incident with a clean narrative arc |
| Artifact count | 3 conversation artifacts (intentionally small, every artifact meaningful) |
| Date range | 2026-06-03 – 2026-06-04 |
| Coverage | Temporal summaries exist for both days (day-tier); coverage banner will read "3 of 3 artifacts" |

Seeding: the case is seeded from the e2e fixture `tests/e2e/fixtures/rich-investigation.zip` (or via the Admin-SDK seed script under `tools/` if rebuilding). Do NOT rely on live ingestion during recording — the demo uses an already-indexed case.

## 3. Pre-recording setup

1. Confirm the demo environment is reachable: `https://sherlock-xprize.web.app`.
2. Sign in with the demo account (Google).
3. Open the case "Meridian Integrity Review" (My Cases → Meridian Integrity Review).
4. Smoke-check in this order before recording:
   - Evidence shows 3 artifacts.
   - Reports shows "SHERLOCK INITIAL BREAKDOWN" with a coverage banner.
   - Ask Sherlock answers question 1 (below) with sources.
5. Screen recorder: record the full tab at 1080p+.
6. Clear browser console before recording (F12 → console → clear) so stray logs don't appear.

## 4. Exact click path

```text
1. Landing page            → note the clean landing; click "Open workspace".
2. INDEXER / Chronos       → the ingestion chamber shows the indexed source as complete; no spinners, no failure states.
   - Footer: click VIEW SUMMARY → Reports opens. (Back to INDEXER.)
   - Footer: click OPEN EVIDENCE → Evidence Room opens. (Back to INDEXER.)
3. Evidence Room           → 3 artifacts listed. Search "checksum" (1 match). Clear. Select the
                             "Meridian integrity review" row (plain click) → preview updates.
                             Shift+click a second row → contiguous range, no text highlight.
                             Click ADD TO WATSON → locked upsell toast (WATSON requires unlock) — do NOT
                             proceed to checkout on camera; dismiss.
4. Reports                 → Summary tab: Sherlock Summary at top, then "SHERLOCK INITIAL BREAKDOWN":
                             coverage banner, Key topics detected, Chronological breakdown,
                             Notable evidence-backed observations, Important conversations,
                             Unanswered questions, Sources used. Scroll to the bottom (full breakdown
                             visible). WATSON Report tab exists but is not the base summary.
5. Ask Sherlock            → type question 1 (below). Watch the activity watch ("Examining the record…"
                             with elapsed seconds). Answer arrives with sources.
6. WATSON boundary         → optional: show the Reports "WATSON Report" tab / ADD TO WATSON → "WATSON
                             requires unlock" is the clean locked boundary. Do not show fake unlocked WATSON.
7. Exports / Recovery Export → search, sort by SIZE/DATE, select a row, note "Export Selected" is honest
                             (entitled exports; locked shows the unlock toast). Archive tab opens.
```

## 5. Exact narration beats

```text
1. "SHERLOCK takes a messy export and makes it a case you can inspect."
2. "Indexing is done — 3 conversations recovered from one archive."
3. "Every artifact is searchable and selectable."
4. "The Initial Breakdown is built from the indexed record, not a metadata table — here's what the
   evidence actually contains."
5. "Ask SHERLOCK a question about the record — it searches the case and answers with sources."
6. "WATSON is the paid deep-investigation path. In this demo, it's shown locked, as it should be."
7. "Exports packages the finished work."
```

## 6. Ask Sherlock demo questions

All three are deterministic against the golden case content.

**Question 1 (guaranteed answerable — film this one first)**
```text
What failed during the Meridian release on 2026-06-03?
```
- Expected answer: the release checksum failed at 09:15; the deployed package was 18,432 bytes larger; its SHA-256 differed from the approved hash; `post-install.js` appeared after approval; the decision was to quarantine the deployment, revoke the temporary credential, and preserve audit logs.
- Expected sources: "Meridian integrity review", "Meridian timeline reconstruction".
- Fallback if the answer is generic: rephrase to "What happened at 09:15 on 2026-06-03 in the Meridian release?"

**Question 2 (multi-artifact synthesis)**
```text
Who was involved in the Meridian review, and what was the final remediation?
```
- Expected answer: Alice, Bob, and Charlie formed the primary communication group; final remediation: rotate release credentials, require two-person approval, and monitor staging writes.
- Expected sources: "Meridian timeline reconstruction", "Meridian remediation decision".
- Fallback: "What was the final remediation for the Meridian release?"

**Question 3 (honest gap — only if the searched-state is clean)**
```text
What time was the temporary credential revoked?
```
- Expected: the record says "revoke the temporary credential" as a decision but contains no revocation timestamp → the honest searched-state: "I searched N artifacts in the active case record but did not find evidence for that." — optionally with the coverage banner visible.
- Do NOT record this unless the searched-state message appears clean (no "Sources: None", no "record does not specify").

## 7. Screens to avoid

```text
- Any workspace with 0 artifacts (empty-state shots only if intentional)
- The welcome modal (dismiss it before recording)
- The Google sign-in popup
- Ask Sherlock while WATSON language appears (locked state must use SHERLOCK language)
- The WATSON checkout
- Any stale failed-job or reset-failure banner
- The Exports "Export Selected" download dialog
```

## 8. Known caveats

```text
- Live screenshots in this repository were captured against the emulator; a few emulator-only
  limitations (ingestion pipeline, auth popup behavior, slow lander entry under Playwright) do not
  reproduce in production. Capture the final screenshots from the live signed-in session.
- The Ask Sherlock answer requires the production model; verify question 1 live before recording.
- The ADD TO WATSON locked toast routes to the unlock flow — do not click through on camera.
- The demo gate (`npm run verify:demo`) includes the slow full-workflow browser test, which has a
  known emulator-only lander-entry flake; run it in a clean environment (fresh emulators) before a
  release, and rely on the live manual path for the demo itself.
```

## 9. Recovery steps if a screen looks wrong

```text
- Evidence empty: confirm the active case is Meridian Integrity Review (My Cases) and artifacts = 3.
- Reports missing breakdown: confirm temporal summaries exist; wait for the coverage banner.
- Ask Sherlock generic answer: retry question 1; if still generic, confirm the case is active and
  the model call succeeds (console shows SHERLOCK_CHAT logs).
- Anything stuck: refresh the tab; the reset flow is backend-owned, so a refresh never corrupts state.
- Landing not entering: click "Open workspace"; if the welcome modal blocks, dismiss it.
```

## 10. Final recording checklist

```text
[ ] Signed in, case = Meridian Integrity Review, 3 artifacts
[ ] Console cleared
[ ] Landing loads clean
[ ] INDEXER shows complete state; VIEW SUMMARY and OPEN EVIDENCE work
[ ] Evidence: search "checksum" → 1 match; selection + preview work; no text highlight on shift-click
[ ] Reports: Sherlock Summary at top; Initial Breakdown reachable, evidence-derived, coverage visible; page scrolls
[ ] Ask Sherlock question 1 answered with sources (no "Sources: None")
[ ] WATSON boundary shown locked (ADD TO WATSON → "WATSON requires unlock")
[ ] Exports: Recovery Export clean, search/sort/selection work
[ ] No console errors during the pass
```

---

*This runbook is part of the demo-video hardening pass. The path was verified against the deployed
code (fast + backend test suites green); the live capture steps above are the recorded checklist.*
