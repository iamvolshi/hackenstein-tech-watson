# SHERLOCK UI Debt

This document tracks observations, future improvements, and consolidation opportunities for the SHERLOCK user interface. No items here are scheduled for immediate implementation. This is an informational reference.

---

## Navigation & Screen Purpose Audit

### My Cases (Dashboard)
- **Purpose**: Case selection, recent activity overview, quick actions
- **Observation**: The "OPERATIONAL SUMMARY" panel and "CONSOLE" section overlap with the workspace briefing. Could be consolidated.
- **Future**: Consider merging the ops-panel console into a dedicated developer mode, leaving the dashboard for case-level decisions only.

### Evidence
- **Purpose**: Browse and inspect uploaded evidence artifacts
- **Observation**: Clean, well-organized. Filter by source and evidence class works well.
- **Future**: Add drag-to-select for bulk operations.

### Chronograph
- **Purpose**: Temporal event timeline with chronology buckets
- **Observation**: "Timeline Rail" and "Recovered Artifacts" sections are useful but visually dense.
- **Future**: Simplify the hour/day/week hierarchy for casual browsing; keep full detail for deep inspection.

### TEMPUS Explorer
- **Purpose**: Read-only inspection of existing CHRONOS temporal summaries
- **Observation**: Currently a placeholder with "Temporal Overview". No actual TEMPUS data is rendered.
- **Future**: Wire to live CHRONOS summary data or remove the tab until the feature is ready.

### Reports
- **Purpose**: View completed investigation reports
- **Observation**: Dossier rendering works well. Reasoning trace sections are implemented.
- **Future**: Consider inline evidence preview within report sections.

### Observatory
- **Purpose**: Read-only execution chronology, provenance, and performance metrics
- **Observation**: Dense data view. Useful for debugging but overwhelming for standard investigation review.
- **Future**: Split into "Investigation Audit" (simplified) and "Performance Debug" (developer mode).

### Study
- **Purpose**: Operational investigation activity and specialist output timeline
- **Observation**: The timeline provides good chronological visibility. Grouped events work well.
- **Future**: Add filter presets ("Show only findings", "Show only errors").

### Archive (Artifact Inventory)
- **Purpose**: Recovery artifact inventory with export functionality
- **Observation**: Well-organized. Recovery Ticket integration is clean.
- **Future**: Add batch selection for export without needing to purchase tickets for every small export.

### Specialist Terminal
- **Purpose**: Raw agent terminal showing specialist thought process
- **Observation**: Developer-facing tool. Useful for debugging investigations.
- **Future**: Gate behind developer mode toggle.

---

## Header & Shell

### Profile Dropdown
- Just implemented. The dropdown contains Theme, Admin info, and Sign In/Out. Currently the simplest viable version.
- **Future**: Add account settings link, notification preferences, keyboard shortcut hints.

### Tempus Strip
- Currently a placeholder bar that says "Temporal Overview" and is hidden until a case is active.
- **Future**: Show real temporal summary data when a case has processed evidence.

### Search
- No global search exists yet.
- **Future**: Add a command palette (Cmd+K) for navigating between cases, evidence, and investigations.

---

## Investigation Workspace

### Operational Summary
- The "OPERATIONAL SUMMARY" panel on the dashboard shows case data counts and a drop zone.
- **Future**: Reduce to essential metrics only. Move detailed job telemetry to the console tab.

### Console
- The live console feed is developer-focused. It shows raw log entries with tags and timestamps.
- **Future**: Gate behind developer mode. Replace with a simplified "activity feed" for standard users.

### Mission Status
- The IDLE/RUNNING/COMPLETE status badge in the header is useful but small.
- **Future**: Consider surfacing investigation status more prominently in the workspace, not just the header.

---

## Visual Polish

### Light Mode
- The light theme works but some surfaces (dropdown, modal) could use warmer backgrounds to match the "parchment" workstation aesthetic.
- **Future**: Review light-mode palette for consistency.

### Sidebar
- Now at 190px with refined spacing. Icons are 20px with 0.85rem font.
- **Future**: Consider adding section headers or separators between navigation groups.

### Logo
- Replaced with magnifying glass icon + "SHERLOCK" text + "Find Your Work" tagline.
- **Future**: If the full PNG logo is restored, ensure it has a light-mode CSS filter treatment.

---

## Performance

### Firestore Subscriptions
- Study subscribes to 11 subcollections. Dashboard subscribes to 6+. Every snapshot triggers a re-render.
- **Future**: Batch subscription updates or use a diff-based render to reduce DOM churn.

### Module Loading
- The app loads 30+ ES modules from Firebase Hosting. No bundling or code splitting.
- **Future**: Consider a build step with tree-shaking and code splitting for production.

---

## Accessibility

### Profile Dropdown
- Just implemented. Uses `role="menu"` and `aria-expanded` on the trigger button.
- **Future**: Add keyboard navigation (arrow keys, Escape to close), focus trapping when open.

### Theme Toggle
- Three buttons in the profile dropdown with icon-only labels.
- **Future**: Ensure `aria-label` on each theme button is descriptive enough for screen readers.

---

## Known Inconsistencies

1. **Tier badge** is hidden from the header but still used programmatically for admin checks and is accessible via the profile dropdown admin section.
2. **`#google-login-btn`** still exists in the welcome modal for first-time auth but the header login button has been replaced by the profile dropdown.
3. **`#header-theme-selector`** CSS classes (`.ht-option`) have been removed from the HTML but CSS cleanup is complete.
4. **`.header-logo`** CSS has been removed along with the image-based logo. Only the magnifying glass icon remains.
