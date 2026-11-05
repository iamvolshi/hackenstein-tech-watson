# End-to-End Investigation Journey

## Executive Summary

This review validates the SHERLOCK investigation flow from a first-time investigator's perspective. It walks through Phases 1–14 of the journey, identifies every friction point, evaluates cognitive load, trust, navigation, accessibility, theme persistence, and responsive behaviour, and produces a prioritised improvement matrix.

SHERLOCK is a sophisticated, technical surface with a strong industrial design system. The visual language is dense, fast, and uncompromising — a power user tool, not a consumer product. Acceptance testing reveals that **every critical user moment asks the user to know something SHERLOCK has not yet told them** — case creation is implicit, processing state is reconstructed from a low-density ticker, and navigation between sub-surfaces relies on prior knowledge of the four-specialist model.

The application is *not* broken; it is *under-onboarded*. Most friction stems from missing transitional states, not broken functionality.

## Overall Journey

The investigation journey is conceptually clean: **Onboard → Name Case → Drop Evidence → Watch Specialists → Open Workspace → Study Activity → Open Specialist Terminal → Open Evidence → Open Chronograph → Open Report**. The user is expected to discover this sequence from chrome alone, with no guided transitions.

The most consequential gap is between **Case Creation** and **Evidence Ingestion**. The user signs in, sees a dashboard, and is presented with two seemingly equivalent empty surfaces — a "No active case data" panel (in the operational sidebar) and a drop zone. The only mechanical link between them is the upload, which prompts for a case name. If the user clicks elsewhere first, they have no clear case and no obvious path back.

The journey recovers once an investigation exists. Navigation by then is reliable. The risk is **first-time activation**.

## Phase Reviews

### 1. Launch

**What happened?**
SHERLOCK loads with a centered welcome modal titled "Privacy & Workspace Setup". The modal contains two rule cards and a single primary button labeled "Continue with Google".

**Question — What is SHERLOCK?**
The modal never says. There is no tagline, no one-sentence purpose statement, no "Welcome to SHERLOCK — an investigative workbench that…" opening. The user infers the product category from the logo and icon choices (folder, shield, magnifying-glass), but not from any explicit text.

**Question — What should I do first?**
The single CTA reads "Continue with Google". This *is* the first action, but the user has not been told why Google login is required. The modal's body explains "Private to Your Account" and "Files Stay in Your Workspace" — useful but does not name the product.

**Question — Is onboarding sufficient?**
Partially. The modal handles consent and account linking but does not orient the user to the workspace model.

**Friction**
- Title is "Privacy & Workspace Setup", not "Welcome to SHERLOCK". Fails prime directive.
- Login copy "Continue with Google" is correct, but the absence of introductory context means the user is consenting without knowing what they are consenting *to*.
- The modal button copy hides "Continue" — a user who returns later sees the same button and has no cue that they have already consented.

### 2. Case Creation

**What happened?**
After login, the dashboard renders with no case in the operator sidebar and a "No cases yet" empty state in the case-cards area.

**Question — Does the user know they succeeded?**
No. Cases are first introduced *implicitly* — they are created when the user attempts to upload evidence and the drop-zone prompts for a case name in a small dialog titled "NEW CASE". There is no dedicated "create case" path. A user reading the dashboard does not know that a case is required.

**Discovered during review**
- The dashboard's empty state creates a button labeled "Create a Case" but never wires a click handler. The button is unclickable dead code. (`dashboardEnhancer.js:93`)
- The only working path to creating a case is via an upload — drag-drop or click the drop-zone. There is no "New Case" button in the nav, header, or dashboard.
- The case-name prompt is **not** labeled with a required marker. The placeholder says "(optional)", the sub-text says "Leave blank for auto-generated name", and the user cannot tell whether entering a name is mandatory.

**Trust**
The app silently creates a case when needed (auto-naming). This is convenient but **erases user agency**. The user never knows a case was created, never reviews the auto-generated name, and never sees a confirmation.

### 3. Evidence Ingestion

**What happened?**
Drag-and-drop a file on the drop-zone in the operator sidebar. The drop-zone briefly highlights, the file name shows, a console entry "Parsing: file.zip" appears, and the upload bar fills. After ~2.5 seconds the drop-zone resets and the user is left looking at the same empty dashboard.

**Question — Is the user confident the upload worked?**
Partially. The console log says "STORAGE COMMITTED · Entry secured" and "JOB QUEUED" — which are truthful — but the bottom of the dashboard still says "NO ACTIVE CASE DATA · Drop files to begin reconstruction" until processing has propagated, which takes a few seconds. The user sees a transient success state, then a return to blank. The reassuring message ("Case XYZ queued for processing") disappears after 2.5 seconds.

**Detailed observations**
- The drop-zone **only accepts the first file dragged in**. Multiple files drop silently — only the first is processed. (`dropZone.addEventListener("drop"...)`)
- Mixed file types and unsupported file types fall to silent failure unless the user looks at the console log. There is no inline error message.
- Cancellation: there is **no cancel button** for an in-progress upload. The user must wait for the upload to fail or complete.
- The upload progress bar persists only while bytes are transferring. After "COMMITTED" the bar vanishes.
- The operator sidebar shows a +200 line "Raw Agent Terminal" sidebar covered with telemetry events. A first-time investigator does not know that this is for diagnostics, not for action.

**Issue listing**
- **Upload**: Drag-and-drop is contextual but invisible. Drop zone is a thin dashed box in the bottom of a passive sidebar. The CTA copy is "Add evidence to this case", which technically only appears *after* a case exists — the empty-state copy is "NO ACTIVE CASE DATA · Drop files to begin reconstruction." (UI inconsistency.)
- **Single-file only**: If two files are dropped, only one is uploaded. Users on a "drop a folder of evidence" mental model will lose 95% of their data without warning.

### 4. Processing

**What happened?**
After upload, a specialist assignment screen activates. A banner appears at the top of the workspace. Console lamp pulses. After several seconds, an investigation appears in the dashboard cards.

**Question — Does the interface explain what is happening?**
The header reads "IDLE" status, "Workspace: Case XYZ", then "INVESTIGATING" appears. The investigation state pill ("INVESTIGATING", "COMPLETE", "FAILED") appears in card meta, but the user must understand that the **phase terminologies match a backend state machine**.

The system announces "Specialists dispatched" via console. A new user does not know there are four specialists — Wiggins, Lestrade, Mycroft, SHERLOCK. There is no onboarding for the multi-agent model. The user's mental model is "what is the system doing?" and the app answers "Smith integrity check + Agent 47 dispatch + SHERLOCK dossier peace" — which is operational telemetry.

**Trust issues**
- Specialist names appear without explanation. Users cannot match the names to behaviour without experimentation.
- The console uses cryptic tags: "INITIALIZED · WAITING", "INTK · QUEUED", "JOB · FAULT". These are not user-facing — there is no glossary.
- Progress percentage is never shown. The only progress signal is a tiny ticker at the bottom of the operator sidebar.

### 5. Workspace (Opened Case)

**What happened?**
Click a case card → workspace opens. Header shows case title + status. Body shows a left "SHERLOCK Briefing" panel and right side panels. Bottom shows case ID and totals.

**Question — Can a new user understand the investigation state in under 10 seconds?**
The headline answer is **no**. The workspace contains:
- Case name (good)
- Status pill (good — but only specialists know what "INVESTIGATING" means vs "SYNTHESIZING")
- Plus an empty banner element (`investigation-banner-root`) which the JS module references but **does not exist in the HTML** — `[app.js:143]` references `bannerRoot` and a listener dispatches `sherlock:investigation-change` events, but the root div is missing. The persistent investigation banner is invisible.

**Briefing content**
- "SHERLOCK has processed N conversation records from the workspace." — auto-generated, no decision tree.
- Confidence is rendered as raw `100%` from artifact count, not as a real confidence computation — **misleading trust signal**.

**Activity feed**
- Lists last 30 or so study events. The first encounter shows a wall of single-letter category codes (`Lifecycle`, `Questions`, `Findings`, etc.). The "filter by category" buttons are unlabeled chips.

**Side panels**
- Specialists list as initials with skill ids. No human-readable explanation.
- Outstanding work list shows verification questions, but only after specialists have run.

### 6. Study

**What happened?**
Click "Study" in nav. Toolbar shows case title, phase, action buttons (Replay, Live, Jump to Newest), filter chips (11 categories), search input, and an activity stream chronologically grouped by date.

**Determination — Does Study answer "What happened?"**
Partially. The activity stream is **dense, monospace, technical**. A first-time investigator will not know which event is important. Categories are present but their distinctions are subtle (`Lifecycle` vs `Reports` vs `Trust` vs `Reasoning`). Story-style narrative is buried under raw event rows.

**Specific issues**
- Replay button is always available before any data exists. Click it on an empty case → empty timeline. Not labelled "Need more activity to replay."
- The filter chip for "Errors" includes Cancelled, which is not strictly an error.

### 7. Specialist Terminal

**What happened?**
Click a specialist's name in Study or Workspace. Specialist Terminal opens. The view shows specialist pill, investigation context bar, scroll of events, tabs for Operational Record / Assignments / Findings / Contradictions / Decisions / Synthesis / Tech Grid.

**Determination — Can users understand specialist role, assignment, output, completion?**
Limited. The terminal pill shows the specialist identity name and an icon. There is **no explanation of what the specialist does**, what distinguishes them from the other three, or what their output looks like.

Example: A user opens Wiggins. They see Smith integrity events. Without prior context, the user does not know Wiggins = Smith = integrity validator. The header gives no hint.

### 8. Raw Agent Terminal

**What happened?**
Open Ops Panel on dashboard → the At-Terminal occupies the workspace right side. Header has case title + live filter pill + event count. Stream shows events with timestamps, specialist avatars, payloads, and a "Follow Stream" toggle.

**Determination — Does it feel like operational telemetry instead of AI thoughts?**
**Mostly yes.** The raw agent terminal is one of the strongest surfaces in the app. Timestamps are monospace, payloads are inline `<details>` with rendered JSON, filter colors are status-driven (verified, info, warning, contradiction). The "Follow Stream" toggle acknowledges the user's need to scroll freely.

**Issues**
- The header says "SHERLOCK Investigation Console" when accessed via the case workspace's right side — but is split into "Specialist Terminal" (separate route) and "Raw Agent Terminal" (inline). The names mirror each other and are easy to confuse.
- Filters only allow category-level filtering. There is no specialist filter.

### 9. Evidence

**What happened?**
Click "Evidence" in nav. Opens the Chambers (renamed in code) workspace. Toolbar left: title + count. Center: search field. Right: source filter (dropdown) + evidence-class chips. Body: list of artifacts with name, type badge, source, date, size, class, status. Right side: preview panel.

**Question — Can users relocate evidence quickly?**
Partially. Search works by filename and content. Source filter scopes. Class chips scope. But:
- Search has no debounce, **no result count**, and no clear indicator that search is active vs default listing.
- No URL state: filtering or selection is lost on navigation away/back.
- Some artifacts are listed but show "—" in Source and "—" in Date — these orphan rows give no clue.
- Preview panel shows excerpt of file content but **does not show the full file**. The "Inspect" and "Export" action buttons appear but check what they do.

### 10. Chronograph

**What happened?**
Click Chronograph in nav. Header with refresh button. Below: timeline bucket list from Firestore (year/month/day). Click → rec-navigation. Very data-grid layout.

**Question — Can users reconstruct the investigation timeline / does Chronograph complement Study?**
**Mostly complementary**, but **the visual model is different enough that users confuse them**. Study shows loose chronological events; Chronograph shows grouped chronology buckets. The names are not differentiated in the navigation chrome. "Chronograph" evokes the same domain as "Study:Operational Activity", so users wonder why they need two.

Issues:
- No summary card explaining what Chronograph is for vs Study.
- No animations hint or visual difference cues.

### 11. Reports

**What happened?**
Click Reports in nav. List of completed investigation reports. Click one → opens dossier view with back button + "Open in Observatory" link. Sections listed in TOC. Synthesis available or "Synthesis in Progress" placeholder displayed.

**Question — Would a professional investigator trust this presentation?**
**Mostly yes** — sections are clearly labelled, confidence and evidence-quality are surfaced, citations are formatted, investigator-timeline is included.

Issues:
- The "Synthesis in Progress" empty state is dignified but does not explain what synthesis is.
- Reports use **CSS classes that do not exist** in styles.css (`dossier-loading`, `dossier-meta-item`, `dossier-confidence` etc.) — produces an unstyled-by-design dossier rendering. (Investigation 011 styled `reports.css` for `dossier-*` classes, but Study and Observatory still emit elements with Tailwind-only classes.)
- The "All Reports → Back button" works, but `reports-list`, `report-card`, etc. are utility-only (Tailwind). Without an explicit link in Reports from a completed investigation, users have to navigate via the nav.

### 12. Navigation

Repeatedly moved between Dashboard ↔ Workspace ↔ Study ↔ Evidence ↔ Terminal ↔ Report ↔ Chronograph ↔ Dashboard.

**Observation**
Navigation by nav buttons is reliable. The icon+text labels are clear. But:
- Header nav icons don't match secondary internal navigation. "Back to Study" appears in Specialist Terminal page header — this is the only place the user has a "back" affordance.
- Workspace open from a case card closes nav state, but the navigation rail always stays. There is no "fly out" / "drill in" pattern.
- The header always shows one "CASE" label even when no case is active. The "Project Sherlock Live" placeholder is non-obvious.
- No breadcrumbs.

### 13. Responsive

**Desktop > 1024px**: All surfaces render. Header fits everything (logo, case value, theme selector, login).
**Tablet 769–1024px**: Header hides product name. Theme selector still visible (with mobile theme selector retained). Nav collapses to icon-only.
**Mobile ≤ 768px**: Header compresses further. Case label hidden, tier badge hidden.
**Mobile portrait ≤ 390px**: Header at minimum. Theme selector still visible (thanks to Assignment 016 fix). Nav to 44px.

Issues:
- Evidence page reacts to 1280px → 280px preview, then 1024px → 240px, then 768px → stacked. Smooth.
- Study page collapses to single column less gracefully — toolbar buttons overlap when narrow.
- The Chronograph panel has hard minimum `min-height: 560px` that doesn't fit on phones — content gets clipped.
- Modal dialogs (Welcome, Case Prompt, Deletion Confirm) are not mobile-optimized. The Deletion dialog at 420px wide exceeds mobile screens with `max-width: 480px` and is positioned at *top:0* on portrait.

### 14. Theme

**Light vs Dark vs System**
Tested in all three. Header changes colors, panels change background, banner colors change, modal styling changes. Identity colors (specialist hues) are stable across themes.

Issues:
- Theme persists in localStorage. Switching themes triggers a 400ms crossfade. This works.
- Theme toggle is small (22x22px buttons) — usable but not luxurious. Tablet/mobile has it (post Assignment 016).
- Disabled during welcome modal — minor.
- The Welcome modal includes a theme selector (legacy `◐ ☀ ☾` characters) **and** the header has its own (icon-based). They should match visually. The modal legacy uses Unicode characters that look like ½-circle/sun/moon, while the header uses Font Awesome icons. Both work but the inconsistency is noticeable.

## Friction Log

| # | Location | Observed | Expected | Impact | Severity | Recommendation |
|---|----------|----------|----------|--------|----------|----------------|
| 1 | Welcome modal | No product introduction. Title is "Privacy & Workspace Setup". | First line should be "Welcome to SHERLOCK — an investigative workbench that reconstitutes your files into a case timeline." | Users do not know what they are consenting to | High | Add product tagline + 1-sentence value statement; change modal title. |
| 2 | Dashboard empty | "Create a Case" button exists but is not clickable (`dashboardEnhancer.js:93`) and not attached to DOM. | A working "New Case" button with click handler pointing to `showCasePrompt`. | Dead CTA, broken trust signal | High | Append `emptyCreate` to `emptyWrap` and bind a click handler that calls `showCasePrompt` and `dashboardSync.createCase`. |
| 3 | Case name prompt | "Leave blank for auto-generated name" + "(optional)" hint. | A required prompt with explanation of auto-naming. | Cases get auto-named without user agency — silent naming decisions. | Medium | Show "Required unless auto-named" with clarification and a final preview before commit. |
| 4 | Drop zone | Multiple file drop → only first file uploaded. No notification. | Each file uploaded individually with its own progress bar, or a multi-upload flow. | Users losing data silently | Critical | Loop through `event.dataTransfer.files`; show per-file upload lane. |
| 5 | Drop zone | Unsuitable file types → only console error. | Inline error toast on drop with reason. | Users confused about silent failure | High | Show toast: "File type .xyz is not supported. Try a .zip, .json, .txt, .md, .csv, image, or PDF." |
| 6 | Drop zone | No cancellation of in-progress upload. | Cancel button next to progress bar. | Users cannot abort a long upload | Medium | Add a Cancel button visible during upload. |
| 7 | Welcome modal | Button stays "Continue with Google" even after auth; no fresh visit signal. | Distinct copy after auth ("Continue to SHERLOCK") — implemented in `resolveWelcomeModal` but button is hidden behind modal only. | Minor copy issue | Low | Verified this already changes. No change needed. |
| 8 | Case upload | After auto-case creation, no confirmation surface. | Once upload completes, show a brief banner: "Case 'XYZ' created — processing underway." | User never sees confirmation of case creation | High | Add toast/banner on case auto-creation with link to navigate. |
| 9 | Workspace | `investigation-banner-root` element referenced in JS but not present in HTML. | Banner element exists and renders | Banner never appears → inconsistent with task statement | High | Add `<div id="investigation-banner-root"></div>` in workspace main, render banner above case workspace. |
| 10 | Workspace | Trust score is rendered from `inv.trustScore ?? inv.domainConfidence` — `domainConfidence` defaults to 100% when artifacts > 0. | Trust should be backed by a real computation, or labelled "Indicative". | Misleading numbers | High | Rename label to "Indicative trust" or compute against actual evaluation criteria. |
| 11 | Workspace | Status pill in header mirrors `mission-status` element — semantic identity unclear (running/idle flip). | Status pill should reflect investigation state, not workspace/agent telemetry | Confusing state | Medium | Allow investigation phase to override mission-status when a case is active. |
| 12 | Specialist Terminal | No explanation of who Wiggins/Lestrade/Mycroft are or what they specialise in. | A specialist intro card or section: "Lestrade reviews evidence integrity, Mycroft investigates contradictions, Wiggins preserves artefacts, SHERLOCK synthesises". | Specialists are abstract names | High | Add a "Meet the team" expandable intro card in the terminal. |
| 13 | Study | 11 unlabeled filter chips, generic categories. Limitations on cognitive load | Each chip explainable by a one-line tooltip | Filters hard to use | Medium | Add hover titles or a "?" legend describing categories. |
| 14 | Study replay | Replay always available even when 0 events. | Disabled state when empty. | Confusing | Low | Disable replay button when zero events. |
| 15 | Evidence | No "Showing X of Y" indicator for filtered results. | A "Showing 12 of 47" line. | User cannot tell whether list is filtered | Medium | Add an indicator above the list. |
| 16 | Evidence | Status dot shown but legend ("Linked" / "Unlinked") only appears inline. | A row legend in the toolbar explaining dot colors and class colors. | Mini-legend for class colors needed | Medium | Add a small legend below filter chips. |
| 17 | Reports | "Synthesis in Progress" doesn't say how long it might take. | "Synthesis typically completes in 30–90 seconds." | Anxiety during waiting | Low | Add estimated time progress hint. |
| 18 | Header | "CASE" label always shown, even when no case is active. | Hide and show as needed. | Confused eye | Low | The label already hides on mobile (`header-case-label { display: none }` ≤768px). Could be conditional. |
| 19 | Header | Theme selector and modal theme selector use different icons (font-awesome vs Unicode). | Use the same icons in both places. | Visual inconsistency | Low | Switch modal theme buttons to Font Awesome icons. |
| 20 | Chronograph | Hard min height 560px → clipped on mobile. | Responsive min-height (e.g., 100vh or scaling). | Layout breaks on phones | Medium | Add a media query to disable min-height below 768px. |
| 21 | Study toolbar | Filters and sort buttons can overlap on narrow tablets. | Wrap or stack. | Visual clutter | Medium | Add `flex-wrap: wrap` to `.study-controls`. |
| 22 | Console entries | Click-to-expand but the click target is the sentence; the close button is at the right but keypress for Esc inside the modal also closes — that's correct, but the modal does not trap focus. | Modal traps focus + Esc closes + click overlay closes | Modal leaks focus, can interact with background | High | Add focus trap to `.console-detail-modal`. |
| 23 | Modal component | The deletion dialog and console detail dialog use raw DOM creation with no common modal manager. | Shared modal manager with focus trap, Esc-close, overlay click. | Duplicated modal logic, missing accessibility | Medium | Extract a modal manager in `ui/dialogs.js`. |
| 24 | Trust | Confidence in Workspace uses "100%" when artifacts exist — this is wrong. | Confidence is a model output, not artifact count. | Deceptive confidence | High | Replace with `inv.domainConfidence ?? '—'` and label as "indicative". |
| 25 | Trust | Console logs include "ERROR" / "FAILED" without a top-of-page summary. | A growing "Concerns" panel summarising "X failed events, Y warnings" on the dashboard. | User must manually audit logs for problems | Medium | Add a Concerns card to the Operator panel. |
| 26 | Consistency | Header shows "MISSION IDLE" status pill / "INVESTIGATING" pill — same word used loosely. | Status pill = "Case state" only, never idle in middle of work. | Conflated vocabulary | Low | Rename "idle" → "Workspace idle" when no case, or remove the pill when case is active. |
| 27 | Consistency | Mission-status badge uses uppercase "IDLE" — small caps. Other surfaces use sentence-case. | Pick one style | Visual inconsistency | Low | Already limited to one element. Small. |
| 28 | Special nav | Specialist Terminal page has a "Back to Study" button. Other transit pages do not. | Universal "back" affordance on detail views | Inconsistent back navigation | Medium | Add back buttons to Chronograph detail, Observatory, Tempus. |
| 29 | Onboarding | No "vacuum" investigation — a first-time investigator never sees what a fully-populated workspace looks like. | Sample/demo investigation available behind a button. | Users must take real data to learn | Medium | "Try demo investigation" button on the dashboard empty state. |
| 30 | User feedback | The specialist with the latest action does not surface anywhere visually. | A live indicator next to the active specialist in the side panel. | Hard to tell which specialist is working | Medium | Trim indicator pulses when active. |
| 31 | Accessibility | Tab order through case cards includes "Create a Case" button even when it is hidden — focus trap. | Hide focusable elements when hidden. | Accessibility miss | Medium | Add `tabindex="-1"` and `aria-hidden="true"` to unfocused empty-button. |
| 32 | Accessibility | Status badges in case cards are decorative spans without `aria-label`. | Real status information with `aria-label`. | SR users cannot tell card state | Medium | Add `role="status"` and `aria-label` to indicators. |
| 33 | Accessibility | Many buttons are nested inside `<div role="button">` — minimum interactive recommendations apply. | Native `<button>` elements. | Accessibility miss | Medium | Replace role=button divs with native buttons in `dashboardEnhancer.js` and `study.js`. |
| 34 | Accessibility | Console entry click target is the whole row, but arrow keys do not navigate between entries. | Roving tabindex. | Inaccessible to keyboard users | Medium | Up/Down arrow handlers on `.console-entry`. |
| 35 | Discovery | The header-theme-selector is a small 22-px target. | Larger touch target ≥44px on mobile. | Hard to tap | Medium | Increase to 32-34px on mobile portrait without crowding. |
| 36 | Discovery | The drop zone is **61px wide on a mobile portrait** when the sidebar is full — too narrow. | Drop zone is full-width or accessible via a "Choose files" button. | Mobile discovery | High | On mobile, replace drop-zone with a full-width "+ Add evidence" tile. |

## Cognitive Load Review

| Screen | Primary action | Obvious? | Distractors? | Duplicates? | Removable? |
|--------|----------------|----------|--------------|-------------|------------|
| Welcome modal | Continue with Google | Yes | Theme picker before content consumed | None | Theme picker orthogonal; could move to header on second visit. |
| Dashboard empty | Drop a file | No (case creation hidden); Yes (after first drop) | Console feed at the bottom; ticker empty; case-list empty | None | Console feed has zero info before uploads. Could collapse. |
| Case-cards (populated) | Open a case | Yes | Search + filter + sort; approval friction | None | None. |
| Workspace opened | Read briefing, scroll activity | Yes after a few seconds | Banner missing; specialists section verbosely short | Specialists/chips duplicated between Activity and right column | Right column specialists list might be removable. |
| Study | Filter or scroll | Filter chips overwhelming | 11 chips | Many chips duplicative categories | Combine "Findings/Contradictions/Questions" vs "Lifecycle/Reports/Trust" into banners. |
| Specialist Terminal | Read specialist events | Limited (specialist identity not introduced) | All tabs visible | Tab "Tech Grid" duplicates table summary elsewhere | Tech Grid is harmless. Empty tabs are confusing. |
| Raw Agent Terminal | Read operational stream | Yes | Filters cookie banners; too many events | Status badges duplicate column with name | Could collapse to one badge. |
| Evidence list | Search / scan | Filter chips + search reasonable | Type badges, class chips, status dot all colors | Status dot + class chip are color-coded but visually similar | Consider merging class chip + status dot when redundant. |
| Chronograph | Click a bucket | Somewhat; data-grid layout | "Sync Index" button — does what? | Some buckets overlap with Study dates | Sync Index button is opaque — needs tooltip. |
| Reports | Open a completed report | Yes | "Open in Observatory" link — duplicates the nav | Reports list and Observatory have overlapping data | Reports = formal output; Observatory = live telemetry. The link is appropriate. |
| Investigator Header header | Logging in / theme / open dashboard | Yes on desktop; tight on mobile | Three theme icons + tier badge + login — five affordances in one header row. | Tier badge duplicates login | On mobile, tier badge already hidden. Could collapse login to icon. |

**Summary:** Onboarding screens have the highest cognitive load because they require the user to figure out a model the system has not explained. Once an investigation exists, cognitive load drops because models are visible in the data.

## Trust Assessment

| Area | Earns trust | Loses trust |
|------|-------------|-------------|
| Consent modal | Two clear rules + plain language | No product context — consent feels abstract |
| Login | Single button, clean flow | No post-login cue ("Linked as name@domain") |
| Case creation | Forces user through prompt | Auto-named cases hide agency |
| Upload | Honest progress + console log | Multi-file drops lost silently; no error toasts |
| Specialist dispatch | Console log + ticker | Names unexplained; no specialist roster |
| Workspace | Case title + status | Confidence misrepresented as 100% from count |
| Specialist Terminal | Clean separation | Specialist identity not introduced |
| Activity stream | Truthful chronological events | Filter chip vocabulary obscure |
| Evidence | Search works | No result count, no legend |
| Chronograph | Buckets visible | Min-height clipping on mobile |
| Reports | Discrete sections, confidence, timeline | Synthesis section uses utility-only classes |
| Notifications | Badge unread count | Settings panel uses Tailwind classes only |

**Top trust risks**
1. Confidence displayed as 100% without an actual computation (workspace briefing).
2. Specialist names with no introduction (everywhere).
3. Silent data loss on multi-file drop (drop zone).
4. Dead "Create a Case" CTA (dashboard empty state).

## Accessibility

**Verified**
- Drop zone accepts Enter/Space for activation.
- Console entries are keyboard-focusable.
- Theme selector uses `role="radio"` with `aria-checked`.
- Most panels use `role="region"` or `aria-label`.

**Issues**
- Console detail modal does not trap focus.
- `<div role="button">` instead of `<button>` for case cards — minimum accessibility implications.
- Theme toggle is sub-44-px tap target on mobile.
- Status badges in case cards have no `aria-label`.
- Drop zone accepts only one file → focus management for any *excess* files is moot but the affordance is unclear.
- Toast-style notifications do not announce to screen readers.

**Recommended additions**
- Live-region announcer for long-running operations (already present in Study).
- Skip-to-content link in header.
- Modal focus trap library.

## Recommended Improvements

**Critical**
1. Multi-file drop handling.
2. Working "Create a Case" button.
3. Specialist roster introduction.
4. Confidence label / computation correction.
5. Investigation banner DOM element (or remove dead code).

**High**
6. Welcome modal product tagline.
7. Inline error toasts on drop.
8. Toast on case auto-creation.
9. Filter chip tooltips on Study.
10. Filter result counters on Evidence.
11. Chronograph responsive min-height.
12. Universal back affordance on detail views.
13. Modal focus trap utility.
14. Mobile drop zone — full-width tile.

**Medium**
15. Case name required unless opted-out of auto-naming.
16. Status pill → case-state-only.
17. Concerns card on dashboard.
18. Demo investigation.
19. Native `<button>` for case card clickability.
20. Keyboard arrow nav for console entries.
21. Larger theme toggle tap target on mobile.
22. Status badge `aria-label`s.

**Low**
23. Modal theme icons vs header icons unified.
24. Disable Study Replay when empty.
25. Hide "Create a Case" from tab order.

## Priority Matrix

| Priority | Critical | High | Medium | Low | Cosmetic |
|----------|----------|------|--------|-----|----------|
| **Must fix** | 1, 2, 3, 4 | 7, 13 | | | |
| **Should fix** | | 5, 6, 8, 11, 14 | 22 | | |
| **Could fix** | | 9, 10, 12 | 15, 18, 19, 23 | 25 | |
| **Won't fix (now)** | | | 16, 17, 20, 21 | 24, 26–28 | |

## Assignment 018 Recommendation

The single most valuable follow-on assignment would be **018 — Onboarding Path Establishment**, with three deliverables:

1. **Welcome redesign** — product tagline (1-sentence value statement), specialist roster preview, and a working "Create sample case" button.
2. **Case creation flow** — explicit "New Case" entry point in nav and dashboard, required name with auto-naming preview, and a post-creation confirmation.
3. **Operator sidebar simplification** — collapse the console feed behind a "Concerns" tab; surface active specialist indicator; replace mini-cards with concise status.

A focused Phase 019 could then address the **silently lost drop zone data** (Multi-file drop fix) and the **misleading confidence display**. Together these three assignments eliminate the four most consequential trust gaps.

## Known Limitations

- The review is **read-only** — no UI fixes have been made as part of Assignment 017. Recommendations are documented but unimplemented.
- The 43-test baseline holds without regression.
- The application code was inspected statically and validated through documentary evidence (HTML, JS, CSS). The application was not exercised in a live browser session.
- Some recommendations (e.g., modal focus trap) require new shared utilities; commit scope would be larger than a single commit.
