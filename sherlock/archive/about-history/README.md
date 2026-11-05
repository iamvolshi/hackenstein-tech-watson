# About Page Restoration History

This archive preserves every surviving snapshot of `public/about.html` from its creation through the museum-style restoration. It exists to prevent permanent loss of development provenance during iterative local editing.

## Purpose

- Preserve complete edit history of the About page outside production assets
- Document the restoration process for future reference
- Provide recoverable fallbacks if the working tree is accidentally reverted

## Timeline

| Commit | Date | Description |
|---|---|---|
| `d4a6d94` | Jul 15 2026 | Original committed marketing page — 7 text-based sections (hero, problem, how-it-works, trust, use-cases, business-model, final-cta) |
| *(local edits)* | Jul 15 2026 | Iterative local modifications backed up as `.pre-*` files — CSS refinements, copy updates, transition from text to image-based museum layout |
| `445d027` | Jul 16 2026 | Emergency restoration from committed `d4a6d94` — accidentally overwrote uncommitted museum-style work |
| `a5236f1` | Jul 16 2026 | Recovered final museum-style About page from archived development snapshot (`about.pre-archepersona-links.html`) — 3 visual sections (hero image, investigation flow, CTA) |

## Backup File Evolution

The `.pre-*` files document the edit sequence. Largest to smallest does not imply chronological order; content deltas determine the progression.

### Phase A — Text-based original (7 sections)
| File | Eyebrow | Notes |
|---|---|---|
| `about.backup.html` | "Your AI history is evidence." | Direct copy of `d4a6d94` |
| `about.pre-emblem-fix.html` | same | Emblem CSS refinements |
| `about.pre-eyebrow.html` | same | Eyebrow CSS |
| `about.pre-visual-fix.html` | same | Visual CSS fixes |
| `about.pre-full-logo.html` | same | Logo placement |

### Phase B — Content revision
| File | Eyebrow | Sections | Notes |
|---|---|---|---|
| `about.pre-reduction.html` | "He finds what matters." | 7 | CSS + content rewrite, new eyebrow |
| `about.pre-hero-grid.html` | same | 7 | Hero grid layout |
| `about.pre-eyebrow-font.html` | same | 7 | Font refinement |
| `about.pre-investigation.html` | same | 4 | Introduces "recovery" section, drops problem/trust/use-cases |
| `about.pre-hero-image.html` | same | 3 | First image added (Agents.png investigation flow) |

### Phase C — Image-based museum version (final)
| File | CTA | Notes |
|---|---|---|
| `about.pre-header-removal.html` | "Your history should remain useful." | Hero.png replaces text hero, header removed |
| `about.pre-hero-spacing.html` | "Your past work should still work for you." | Spacing, new CTA copy |
| `about.pre-final-logo.html` | same | Logo refinements |
| `about.pre-footer-logo.html` | same | Footer refinements |
| `about.pre-cta-heading.html` | "Your history should remain useful." | CTA heading edit |
| `about.pre-archepersona-links.html` | "Your past work should still work for you." | Final approved museum version |

## Restoration Process

1. **Forensic investigation**: `git log --all --follow -- public/about.html` revealed only one commit (`d4a6d94`) had ever touched the file. The museum-style version existed only as uncommitted local modifications.

2. **Backup recovery**: 16 `.pre-*` and `.backup*` files were found in `public/`. These were created during iterative editing and preserved the full edit chain.

3. **Archival**: Backup files were moved from `public/` to `archive/about-history/` to keep production assets clean while preserving history (commit `97cd93f`).

4. **Restoration**: `about.pre-archepersona-links.html` — the latest surviving museum version — was copied to `public/about.html`, with `Hero.png` and `Agents.png` committed as production assets (commit `a5236f1`).

## Restoration Commits

```
97cd93f  Archive About page restoration history outside production assets
445d027  Restore about.html to full marketing page; add app.html and update emblem
a5236f1  Restore final museum-style About page from archived development snapshot
```

## Assets

| File | Role |
|---|---|
| `public/about.html` | Production About page (museum-style) |
| `public/images/Hero.png` | Hero section screenshot (Chronos timeline + grounded answer) |
| `public/images/Agents.png` | Investigation flow screenshot (Agent Smith, Agent 47, Dr. Watson) |

## Future Safety — Recommended Workflow

1. **Commit at every approved milestone** — before making further changes to an approved page, commit the current state. A lightweight message like `git commit -m "checkpoint: about page v2"` costs seconds.

2. **Never overwrite an uncommitted working tree** — `git checkout <commit> -- <file>` discards local changes without warning. Always run `git status` first. If uncommitted changes exist, `git stash` before restoring and `git stash pop` after.

3. **Archive experimental snapshots outside `public/`** — if iterating locally and want to save a state, copy the file to `archive/` rather than cluttering `public/`. This is already enforced for this project.

4. **Verify with `git status` before destructive commands** — a two-second habit that would have prevented this entire incident.

5. **Tag significant marketing milestones** — `git tag about-v1-d4a6d94` and `git tag about-museum-v1-a5236f1` provide unambiguous reference points that survive rebase and are pushable with `git push --tags`.
