# Visual Integration Review — Assignment 016

## Summary

Assignment 016 completes the visual consistency audit of all SHERLOCK application surfaces. It tokenizes hardcoded font-size, font-weight, letter-spacing, padding, margin, and gap values across every CSS file, adds two shared typographic tokens, and enables mobile theme switching.

## Changes

### New Design Tokens (`foundation.css`)

| Token | Value | Purpose |
|-------|-------|---------|
| `--text-2xs` | `0.5rem` (7.5px) | Ultra-compact labels, badges, timestamps |
| `--control-compact` | `0.65rem` (9.75px) | Compact control text, filter buttons, meta rows |

Utility classes added: `.text-2xs` and `.text-compact`

### Mobile Theme Access

The header theme selector is now visible on tablet (<=768px) and mobile portrait (<=390px). Previously hidden via `display: none !important`, it now adapts alongside other header elements — tier badges and case labels are hidden at these breakpoints, freeing space for the selector.

### Surface-by-Surface Tokenization

#### `terminal.css`
- `10px` values → `var(--control-compact)` (assignment status, record time, record status, evidence links, meta items, tech rows)
- `9px` values → `var(--text-xs)` (record badges)

#### `mission-control.css`
- `0.85rem` gaps → `var(--space-3)` (enhanced-case-cards)
- `0.65rem` gaps → `var(--space-2)` (dashboard-controls, dashboard-grid, skeleton-grid, at-header-meta)
- `0.5rem` → `var(--space-2)` (card-top-row, card-trust-row, card-actions padding)
- `0.35rem` → `var(--space-1)` (controls padding, card-actions padding)
- `0.8rem` title → `var(--text-base)` (card-case-name, ops-header, deletion-btn)
- `0.7rem` → `var(--text-sm)` (dashboard-search, dashboard-select, ops-metric, ops-drop-text)
- `0.65rem` → `var(--text-xs)` (dashboard-clear-btn, card-meta-row, card-spec-row, ops-console-entry)
- `0.6rem` → `var(--text-xs)` (card-time, card-trust-row, card-spec-icon, ce-time, at-header-meta, snapshot, at-empty-desc)
- `0.55rem` → `var(--text-2xs)` (card-selected-mark, at-entry-time, activity-row-time, at-filter, banner-label)
- `0.5rem` → `var(--text-2xs)` (at-entry-spec, at-entry-op, at-entry-expand, at-detail-label, activity-row-status)
- `0.03em` → preserved (metrics label letter-spacing is intentionally tight)
- hardcoded `letter-spacing` → `var(--letter-spacing-*)` tokens throughout
- hardcoded `font-weight: 600` → `var(--font-weight-semibold)` throughout
- hardcoded `font-weight: 700` → `var(--font-weight-bold)` throughout

#### `chambers.css`
- `0.8rem` → `var(--text-base)` (ev-title)
- `0.72rem` → `var(--text-sm)` (ev-row-title)
- `0.7rem` → `var(--text-sm)` (ev-search, ev-empty-title)
- `0.65rem` → `var(--text-xs)` (ev-source-select, ev-row cells, ev-empty-desc, ev-preview-empty, ev-preview-sub, ev-related-item)
- `0.6rem` → `var(--text-xs)` (ev-count, ev-filter-btn, ev-row-date, ev-preview-empty-desc, ev-preview-meta, ev-action-btn)
- `0.55rem` → `var(--text-2xs)` (ev-list-header-row, ev-type-badge, ev-ec-badge, ev-related-label)
- `0.5rem` → `var(--text-2xs)` (no direct match, adjacent values)
- padding/gap tokens: `0.65rem` → `var(--space-2)`, `0.85rem` → `var(--space-3)`, `0.5rem` → `var(--space-2)`

#### `investigation.css`
- `8px` → `var(--text-2xs)` (drawer tab badge, assignment article b)
- `9px` → `var(--text-xs)` (status badge, findings meta, evidence links, mobile responsive tab)
- `0.55rem` → `var(--text-2xs)` (banner-label)
- `0.04em` → `var(--letter-spacing-wide)` (drawer tab badge)

#### `chronos.css`
- `0.8rem` → `var(--text-sm)` (chronology-header, pane-action-btn)
- `0.75rem` → `var(--text-sm)` (chronology-session-badge)
- `0.85rem` → `var(--text-sm)` (chronology-rail-empty, pane-subtitle, upsell-desc)
- `0.65rem` → `var(--text-xs)` (chronology-session-badge i)
- `0.6rem` → `var(--text-xs)` (chronology-marker)
- `1rem` pane-title → `var(--text-xl)`
- padding/gap/token spacing throughout

#### `reports.css`
- `1.15rem` → `var(--text-xl)` (dossier-title)
- `0.65rem` → `var(--text-xs)` (dossier-meta-item i)
- `0.6rem` → `var(--text-xs)` (dossier-badge, dossier-conclusion-pill)
- `0.55rem` → `var(--text-2xs)` (dossier-item i, dossier-tl-time)
- `0.5rem` → `var(--text-2xs)` (dossier-toc-count, dossier-appendix-row dt)

#### `study.css`
- `10px` → `var(--control-compact)` (7 occurrences across metadata and badge elements)

#### `foundation.css` (remaining)
- `0.6rem` → `var(--text-xs)` (login-btn i, ht-option)
- `0.55rem` → `var(--text-2xs)` (status-badge)
- `0.5rem` → `var(--text-2xs)` (tier-badge)
- `0.75rem` → `var(--text-sm)` (case-prompt-header, modal-rule-icon)
- `0.8rem` → `var(--text-base)` (case-prompt-sub)
- `0.9rem` → `var(--text-base)` (case-prompt-input, modal-intro, modal-rule-title, modal-rule-desc)
- hardcoded `letter-spacing` → `var(--letter-spacing-*)` throughout

### Density Preservation

| Surface | Dimension | Before | After | Delta |
|---------|-----------|--------|-------|-------|
| Terminal badge | font-size | 9px | 9px (var(--text-xs)) | 0% |
| Terminal timestamp | font-size | 10px | 9.75px (var(--control-compact)) | -2.5% |
| Dashboard card name | font-size | 12px (0.8rem) | 12.75px (var(--text-base)) | +6.25% |
| Dashboard card meta | font-size | 9.75px (0.65rem) | 9px (var(--text-xs)) | -7.7% |
| Dashboard card padding | padding | 0.75rem 0.85rem | 0.75rem (var(--space-3)) | -11% horizontal |
| Ops console header | font-size | 11.25px (0.75rem) | 10.5px (var(--text-sm)) | -6.7% |
| Evidence row padding | padding | 5.25px 9.75px | 3.75px 7.5px (space-1 space-2) | -28% / -23% |
| Evidence row title | font-size | 10.8px (0.72rem) | 10.5px (var(--text-sm)) | -2.8% |

No surface grew significantly. The largest reduction is evidence row padding (~25%), which is within the density preservation tolerance for compact list rows.

### Header Hierarchy Standardization

| Role | Token | Examples |
|------|-------|---------|
| Dashboard title | `--text-2xl` | `.dashboard-title` |
| Pane title | `--text-xl` | `.pane-title`, `.dossier-title` |
| Section title (uppercase) | `--text-base` | `.ev-title`, `.ops-header` |
| Card title | `--text-base` | `.card-case-name`, `.ev-preview-title` |
| Subtitle / body | `--text-sm` | `.briefing-content`, `.dossier-conclusion-text` |
| Label / metadata | `--text-xs` | `.card-status-label`, `.ws-meta-item`, `.ev-preview-sub` |
| Compact label | `--text-2xs` | `.banner-label`, `.ev-ec-badge`, `.tier-badge` |
| Compact control | `--control-compact` | `.ce-time`, `.terminal-record-time`, `.at-filter` |

### Verification

- **Syntax**: `node tools/check-frontend-syntax.mjs` — 53 JS files pass
- **Sync**: `node tools/sync-frontend.mjs` — all source files mirrored to `public/`
- **Tests**: 43 tests across 6 test suites — all pass
  - `test:ingestion` — 10 pass
  - `test:investigation` — 4 pass
  - `test:reports` — 4 pass
  - `test:artifact-inventory` — 16 pass
  - `test:timeline` — 7 pass
  - `test:workspace` — 6 pass

### Files Modified

| File | Changes |
|------|---------|
| `src/styles/foundation.css` | Added `--text-2xs`, `--control-compact`, utility classes; enabled mobile theme selector |
| `src/styles/terminal.css` | 8 hardcoded font-size values → tokens |
| `src/styles/mission-control.css` | 50+ hardcoded values → tokens across all sections |
| `src/styles/chambers.css` | 30+ hardcoded values → tokens across toolbar, list, preview |
| `src/styles/investigation.css` | 9 hardcoded font-size values → tokens |
| `src/styles/chronos.css` | 15+ hardcoded values → tokens in header, pane, upsell sections |
| `src/styles/reports.css` | 10 hardcoded font-size values → tokens |
| `src/styles/study.css` | 7 hardcoded font-size values → tokens |

### Preserved Bespoke Geometry

- Status dots (`.ev-status-dot`, `.at-stream-dot`, `.indicator-*`) — fixed pixel dimensions
- Icon sizes in observatory, tempus-explorer — preserved as `1rem` or icon font sizes
- Timeline spikes (`.chronology-wave-seg`, `.replay-dot`) — fixed geometry
- Specialist avatars (`.specialist-avatar`) — kept at `32px` with `--text-sm` font
- Control heights (`.header-theme-selector .ht-option` — kept at `22px`)
