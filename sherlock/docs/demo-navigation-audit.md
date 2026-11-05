# SHERLOCK — Demo Navigation & Page Exposure Audit

**Assignment:** 036  
**Date:** 2026-07-24  
**Repository:** `D:\Sherlock_Copy`  
**Base commits:** `ee6a580` (Decision Ledger integration)

---

## 1. Complete Surface Inventory

### 1.1 View Panes (sidebar-navigable)

| # | Pane ID | Nav Label | Source File | Purpose |
|---|---------|-----------|-------------|---------|
| 1 | `view-dashboard` | My Cases | `dashboardSync.js`, `dashboardEnhancer.js` | Main case dashboard, operational summary, drop zone, console |
| 2 | `view-vaults` | Evidence | `ui/chambers.js`, `dashboardSync.js` | Evidence browser with artifact list and preview |
| 3 | `view-chronos` | Chronograph | `dashboardSync.js` | Recovered chronology timeline |
| 4 | `view-tempus` | TEMPUS | `tempusExplorer.js` | Temporal summary explorer (tree + calendar) |
| 5 | `view-reports` | Reports | `investigationNotifications.js` | Completed investigation report dossiers |
| 6 | `view-observatory` | Observatory | `investigationObservatory.js` | Execution chronology, provenance, performance |
| 7 | `view-study` | Study | `study.js` | Operational investigation activity stream |
| 8 | `view-artifact-inventory` | Archive | `artifactInventory.js` | Recovery inventory, export, Stripe checkout |
| 9 | `view-decision-ledger` | Ledger | `decisionLedger.js` | Agent decisions, actions, escalations |

### 1.2 Hidden View Panes (not in sidebar)

| # | Pane ID | Source File | Purpose |
|---|---------|-------------|---------|
| 10 | `view-terminal` | `terminal.js` | Per-specialist investigation record (opened from Study) |
| 11 | `view-chronos-recovery` | `dashboardSync.js` | Legacy Chronos Recovery Console |
| 12 | `view-config` | `dashboardSync.js` | Admin diagnostics (empty shell) |

### 1.3 Modals & Overlays

| # | Element | Source File | Purpose |
|---|---------|-------------|---------|
| 13 | `#welcome-modal` | `index.html`, `app.js` | First-time welcome / auth gate |
| 14 | `case-prompt-overlay` | `ui/dialogs.js` | New case name dialog |
| 15 | `#console-detail-overlay` | `ui.js` | Console event detail modal |
| 16 | `#notification-viewport` | `notifications.js` | Toast notifications |
| 17 | `#chronos-import-overlay` | `chronosImportOverlay.js` | Ingestion progress overlay |
| 18 | `#chronos-operation-overlay` | `chronosOperationOverlay.js` | Workspace reset overlay |
| 19 | `#profile-dropdown` | `index.html` | Profile / settings menu |

### 1.4 Special Frames & Panels

| # | Element | Source File | Purpose |
|---|---------|-------------|---------|
| 20 | `#tempus-frame` | `app.js` | Persistent temporal overview strip |
| 21 | `.investigation-drawer` | `investigationDrawer.js` | Investigation plan slide-out |
| 22 | `.live-investigation-feed` | `liveInvestigationFeed.js` | Dashboard activity feed |
| 23 | `.inventory-preview` | `artifactInventory.js` | Artifact preview slide-in |
| 24 | `.chronos-console` | `dashboardSync.js` | Legacy Chronos Recovery Console (inside `view-chronos-recovery`) |

### 1.5 URL Route Parameters

| Parameter | Target | Description |
|-----------|--------|-------------|
| `?view=archive` | Archive | Deep link to recovery inventory |
| `?view=reports` | Reports | Deep link to reports |
| `?view=observatory` | Observatory | Deep link to observatory |
| `?view=study` | Study | Deep link to study |
| `?view=ledger` | Ledger | Deep link to decision ledger |
| `?investigation=<id>` | Study / Observatory | Selects a specific investigation |
| `?report=<id>` | Reports | Opens a specific report dossier |
| `?object=<id>` | Observatory | Scrolls to a specific observable object |
| `?checkout=success` | Archive | Stripe checkout return |
| `?checkout=cancelled` | Archive | Stripe checkout return |

---

## 2. Classification Table

### PRIMARY — Directly demonstrates AI agent activity and customer value

| Surface | Classification | Reason |
|---------|---------------|--------|
| **Mission Control** (`view-dashboard`) | PRIMARY | Entry point. Shows active case, operational status, evidence drop zone, agent activity. |
| **Ingestion Chamber** (drop zone + `chronosImportOverlay`) | PRIMARY | Shows 6-stage evidence processing pipeline with real progress, agent telemetry. |
| **Agent Decision Ledger** (`view-decision-ledger`) | PRIMARY | Core proof surface. Shows persisted specialist decisions, actions, escalations. |
| **Observatory** (`view-observatory`) | PRIMARY (promoted) | Deepest proof of agent operations: per-specialist performance, LLM costs, claims, challenges, trust metrics. |
| **Evidence** (`view-vaults`) | PRIMARY | Source material browser. Proves real evidence is being analyzed. |
| **Chronograph** (`view-chronos`) | PRIMARY | Timeline reconstruction. Proves temporal reasoning occurred. |
| **Reports** (`view-reports`) | PRIMARY | Completed investigation deliverables. Proves customer value delivery. |
| **Recovery Inventory** (`view-artifact-inventory` — browsing) | PRIMARY | Shows recovered artifacts with categories, confidence, deduplication. |

### SECONDARY — Useful but not emphasized in demo

| Surface | Classification | Reason |
|---------|---------------|--------|
| **Archive — Recovery Export** (export/Stripe in `view-artifact-inventory`) | SECONDARY | Revenue surface. Important but not a proof of agent capability. |
| **TEMPUS Explorer** (`view-tempus`) | SECONDARY | Temporal summaries. Useful but duplicates Chronograph for demo purposes. |
| **Study** (`view-study`) | SECONDARY | Rich activity stream. Useful for developer audience, less for 3-minute demo. |
| **Terminal** (`view-terminal`) | SECONDARY | Per-specialist drill-down. Strong proof but deep; better as a follow-up. |
| **Investigation Drawer** (`.investigation-drawer`) | SECONDARY | Plan management. Internal workflow, not demo-facing. |

### INTERNAL — Engineering, diagnostics, administration

| Surface | Classification | Reason |
|---------|---------------|--------|
| **Config** (`view-config`) | INTERNAL | Admin diagnostics shell. Empty. |
| **Console Detail** (`#console-detail-overlay`) | INTERNAL | Developer telemetry inspection. |
| **Workspace Reset Overlay** (`#chronos-operation-overlay`) | INTERNAL | Admin destructive operation. |
| **Profile Admin Section** | INTERNAL | Admin tier management. |

### HIDE FOR DEMO — Experimental, redundant, or distracting

| Surface | Classification | Reason |
|---------|---------------|--------|
| **Chronos Recovery Console** (`view-chronos-recovery`) | HIDE FOR DEMO | Legacy surface. Superseded by Chronograph + TEMPUS. |
| **Tempus Frame** (`#tempus-frame`) | HIDE FOR DEMO | Placeholder strip. No real content. |
| **Raw Agent Terminal** (inside `view-chronos-recovery`) | HIDE FOR DEMO | Legacy agent terminal. Superseded by Study + Terminal. |

---

## 3. Observatory Audit

### 3.1 What Observatory Currently Shows

The Observatory is the deepest diagnostic surface in SHERLOCK. It loads ~25 Firestore documents simultaneously and displays:

- **Investigation Metrics:** Duration, LLM latency, token usage, estimated cost, finding/evidence counts
- **Progressive Status:** Phase pipeline (queued → running → synthesizing → completed)
- **Investigation Graph:** Node counts for evidence/questions/specialists/findings/report
- **Knowledge Graph:** Node and edge counts for evidence, questions, findings, claims
- **Challenge Queue:** Pending/challenging/passed/failed challenges with priority scores
- **Claims:** Status distribution, confidence scores, domains, revision counts
- **Alternative Hypotheses:** Confidence, source, linked claims
- **Hidden Assumptions:** Confidence, text, linked claims
- **Reasoning Sessions:** Claim, recommendation, confidence impact
- **Stress Tests:** Pass/attention status, hypothesis/assumption counts
- **Domain Confidence:** Per-domain scores and levels
- **Priority Queue:** High/low priority questions with scores
- **Information Gaps:** Severity-ranked descriptions
- **Evidence Weighting:** Average weight, strong/moderate/weak counts
- **Session Metrics:** Total findings, claims, challenges, cost, specialist calls
- **Trust Metrics:** Overall score + 7 component dimensions
- **Specialist Performance:** Per-specialist assignments, findings, success rate, tokens, cost
- **Learning Recommendations:** Type, status, description
- **LLM Calls:** Per-call provider, model, tokens, latency, cost, specialist
- **Specialist Activity:** Per-assignment specialist, purpose, runtime, evidence consumed
- **Evidence Lineage:** Per-finding/decision artifact trail
- **Timeline:** Chronological event list with inspector panel

### 3.2 Data Sources

All reads are **one-time** (`getDoc`/`getDocs`), NOT real-time (`onSnapshot`). ~25 simultaneous Firestore reads per investigation load.

Firestore paths:
```
investigations/{id}                                          (1 root doc)
investigations/{id}/synthesis/latest                         (1 doc)
investigations/{id}/telemetry, /assignments, /tasks, ...    (10 collections)
investigations/{id}/intelligence/domainConfidence, ...       (4 docs)
investigations/{id}/intelligence/challengeQueue, ...         (6 collections)
investigations/{id}/intelligence/investigationSession, ...   (3 reads)
investigations (query: userId == current)                    (1 query)
```

### 3.3 What Observatory Proves

1. **Multi-specialist coordination:** Each specialist's assignments, runtime, evidence consumed, and findings produced are tracked.
2. **LLM cost accountability:** Per-call and per-specialist token usage and USD cost estimates.
3. **Reasoning process:** Challenge queue, alternative hypotheses, hidden assumptions, stress tests, and reasoning sessions are all persisted.
4. **Claim evolution:** Claims are tracked with revision counts, confidence scores, and status transitions.
5. **Trust scoring:** 7-dimension trust assessment of the entire investigation.
6. **Production readiness:** Phase pipeline, specialist performance, and cost tracking prove this is a real operating system.

### 3.4 Does It Duplicate Mission Control?

**No.** Mission Control shows case management, evidence upload, and operational status. Observatory shows deep investigation diagnostics, agent performance, and reasoning traces. They answer different questions.

### 3.5 Does It Duplicate the Decision Ledger?

**No.** The Decision Ledger shows individual decision/action/escalation entries with provenance. Observatory shows aggregate metrics, specialist performance, LLM costs, and reasoning graphs. They complement each other.

### 3.6 Issues to Address Before Full Promotion

1. **Static data:** No real-time updates. Must manually re-select to refresh. Consider adding `onSnapshot` for at least the summary metrics.
2. **Missing CSS:** 20+ dynamically-generated class names have no CSS definitions.
3. **No loading spinner:** Just muted text.
4. **Jargon:** Exposes `challengeStatus: "challenging"`, `progressivePhase: "generating_questions"`, raw agent IDs in filters.
5. **Inspector dumps raw JSON** in `<pre>` tags.
6. **Learning Recommendations never load** (bug — collection not fetched).
7. **No icons** despite `specialistIdentity.js` providing them.

### 3.7 Recommended Promotion Actions

1. Promote to visible navigation (already visible — confirm positioning).
2. Simplify the most visible labels (phase names, agent IDs in filters).
3. Add a loading spinner.
4. Fix the Learning Recommendations bug.
5. Resolve CSS for dynamically-generated elements.
6. Leave the deeper diagnostic sections as-is (they serve the developer/judge audience).

---

## 4. Recommended Navigation Hierarchy

```
CASE
  My Cases          (Mission Control + Ingestion)
  Evidence          (Evidence browser)

INVESTIGATION
  Decision Ledger   (Agent decisions, actions, escalations)
  Observatory       (Operational state, performance, reasoning)
  Chronograph       (Timeline reconstruction)

DELIVERY
  Reports           (Investigation results)
  Archive           (Recovered artifacts)

TOOLS
  TEMPUS            (Temporal summaries)
  Study             (Activity stream — also accessible via Terminal)
```

### What Changed

| Before | After | Reason |
|--------|-------|--------|
| My Cases | CASE > My Cases | Group label added |
| Evidence | CASE > Evidence | Group label added |
| Chronograph | INVESTIGATION > Chronograph | Moved under Investigation |
| TEMPUS | TOOLS > TEMPUS | Demoted to Tools |
| Reports | DELIVERY > Reports | Moved under Delivery |
| Observatory | INVESTIGATION > Observatory | Moved under Investigation |
| Study | TOOLS > Study | Demoted to Tools |
| Archive | DELIVERY > Archive | Moved under Delivery |
| Ledger | INVESTIGATION > Decision Ledger | Promoted to top of Investigation, label expanded |

---

## 5. Primary Demo Path

```
Step 1: My Cases         → What customer matter is SHERLOCK handling?
Step 2: Evidence         → What source material supports the investigation?
Step 3: Decision Ledger  → What actions, decisions, and escalations have the agents recorded?
Step 4: Observatory      → What is the overall operational state of the investigation?
Step 5: Chronograph      → How has SHERLOCK reconstructed the sequence of events?
Step 6: Reports          → What conclusions were reached?
Step 7: Archive          → What product value does the customer receive?
```

Each step answers a distinct question. No two pages answer the same question.

---

## 6. Label Changes

| Current Label | New Label | Reason |
|---------------|-----------|--------|
| Ledger | Decision Ledger | More descriptive for demo audience |
| TEMPUS | TEMPUS Explorer | Clarifies it's a browsing tool |
| Archive | Archive | Retained — already clear |
| Study | Study | Retained — accessible via Terminal |
| Chronograph | Chronograph | Retained — established product term |

No internal jargon labels are exposed in the sidebar. All navigation labels use customer-facing terms.

---

## 7. Internal Surfaces

| Surface | Location | Access |
|---------|----------|--------|
| Terminal | `view-terminal` | Opened from Study via "Open Terminal" |
| Config | `view-config` | Not in navigation (hidden) |
| Console Detail | Overlay | Click any console entry |
| Profile Admin | Profile dropdown | Visible only to admin emails |
| Workspace Reset | Overlay | Triggered from admin context |

---

## 8. Hidden-for-Demo Surfaces

| Surface | Action |
|---------|--------|
| Chronos Recovery Console (`view-chronos-recovery`) | Not in navigation. Legacy surface. |
| Tempus Frame (`#tempus-frame`) | Not in navigation. Placeholder. |
| Raw Agent Terminal (inside `view-chronos-recovery`) | Not in navigation. Legacy. |

None of these require deletion. They remain accessible programmatically but are not in the sidebar.

---

## 9. Destructive & Distracting Actions

| Action | Current Location | Recommendation |
|--------|-----------------|----------------|
| Workspace Reset | Admin / programmatic | Place behind confirmation (already has overlay) |
| Delete Case | Not visible in UI | No change needed |
| Delete Evidence | Not visible in UI | No change needed |
| Retry destructive recovery | Archive | Keep behind confirmation |
| Raw provider controls | Not visible | No change needed |
| Manual state repair | Config (hidden) | No change needed |
| Stripe checkout | Archive | Unchanged — revenue surface |

---

## 10. Demo Mode Recommendation

**OPTIONAL — not required for Assignment 036.**

Demo Mode would:
- Highlight primary pages in the sidebar
- Hide internal pages (Terminal, Config)
- Preserve the selected case
- Add "Next" arrows between proof surfaces

This is recommended as a separate follow-up assignment (Assignment 038). The current navigation restructuring already achieves most of the demo-path goals without a dedicated mode.

---

## 11. Implementation Changes

### Navigation HTML (`src/index.html`)
- Added group labels: CASE, INVESTIGATION, DELIVERY, TOOLS
- Reordered nav items to match demo narrative
- Expanded "Ledger" to "Decision Ledger"
- Expanded "TEMPUS" to "TEMPUS Explorer"

### Navigation CSS (`src/styles.css`)
- Added `.nav-group-label` styles for section headers
- Non-interactive, visual-only separation

### Navigation Tests (`tests/navigation.test.mjs`)
- New test file covering nav item presence, order, group labels, pane IDs, no duplicates

---

## 12. Remaining Page-Specific Assignments

| Assignment | Page | Focus |
|------------|------|-------|
| 037 | Observatory | Production readiness: real-time updates, CSS fixes, loading states, jargon cleanup |
| 038 | All primary pages | Guided three-minute demo path with "Next" navigation |
| 039 | Reports | Investigation Result surface refinement |
| 040 | All primary pages | Terminology cleanup for customer-facing labels |
| 041 | Archive | Demo-safe destructive controls |

---

## 13. Files Modified in This Assignment

| File | Changes |
|------|---------|
| `src/index.html` | Nav group labels, reordered items, expanded labels |
| `src/styles.css` | Nav group label styles |
| `tests/navigation.test.mjs` | New: navigation structure tests |
| `docs/demo-navigation-audit.md` | This document |

---

## 14. Commit

```
feat: expose primary demo surfaces
```
