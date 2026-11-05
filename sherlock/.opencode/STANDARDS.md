# OpenCode — SHERLOCK Operating Instructions

You are working on SHERLOCK.
These are your rules.

---

## First Principle

Preserve what works.
Change only what is requested.
Explain what you changed and why.

---

## Before Making Changes

1. Read the file you are about to change
2. Understand its existing conventions
3. Understand how it connects to adjacent files
4. Make the smallest change that solves the problem

---

## What Not To Do

- Do not rewrite files that work
- Do not rename things for style preferences
- Do not add comments unless asked
- Do not add features not requested
- Do not refactor while fixing bugs
- Do not assume — read the code first

---

## Git Rules

### Every Significant Task Ends With

```bash
git status
git add <files>
git commit -m "<message>"
git push origin main
firebase deploy --only hosting
```

### Milestones

```bash
git tag -a <area>-YYYY-MM-DD-HHMM -m "<description>"
git push origin <tag>
```

### Tag Format

```
<area>-YYYY-MM-DD-HHMM        (milestone)
release-<desc>-YYYY-MM-DD-HHMM (verified release)
```

### Update ../docs/development/MILESTONES.md

When a milestone is created, add an entry to `../docs/development/MILESTONES.md` with:
- Date
- Commit hash
- Tag name
- Purpose
- Verification results
- Notes

---

## Verification

Before declaring a feature complete, verify:

1. **First visit** — works without stored state
2. **Persistence** — survives refresh/reopen
3. **Cross-page** — works in all relevant views
4. **Responsive** — desktop, tablet, mobile
5. **Accessibility** — keyboard, focus, contrast
6. **Performance** — no FOUC, no flash, no console errors
7. **Regression** — existing features still work

Tag as `release-<desc>-YYYY-MM-DD-HHMM` after formal smoke test.

---

## SHERLOCK Architecture

**Read `../docs/architecture/ARCHITECTURE.md` before proposing or implementing architectural changes.**

### Key Files

- `public/app.html` — Mission Control (main application)
- `public/styles.css` — Visual system (CSS variables)
- `public/src/app.js` — Application logic
- `public/src/theme.js` — Theme manager
- `public/about.html` — Public about page
- `public/index.html` — Landing page

### Architectural Invariants (do not violate)

- Evidence is immutable
- Answers are grounded — every claim traces to a specific artifact
- AI never fabricates citations
- Import is append-oriented — uploads never overwrite
- Agents request capabilities, never model names
- All data is scoped to the user — no cross-user access
- Specialist agents are deterministic — they do not call LLMs
- THECO orchestrates, it does not interpret

### CSS Variables

All colors use CSS custom properties defined in `:root`, `[data-theme="light"]`, and `[data-theme="dark"]` blocks.
Never hardcode colors in selectors.

### Themes

Three modes: System (default), Light, Dark.
Theme stored in `localStorage` key `sherlock-theme`.
Flash prevention via synchronous `<head>` script.

### Firebase

Hosting only. Deploy with `firebase deploy --only hosting`.

---

## Code Style

- Follow existing patterns in the file
- Use existing libraries and utilities
- Prefer editing over rewriting
- Small, focused commits
- Readable over clever

---

## When Stopping

Before ending a session:

1. `git status` — clean or only intentional changes
2. Everything committed and pushed
3. `../docs/development/MILESTONES.md` updated if applicable
4. Tag created if milestone
5. Deployment complete if applicable

Never leave green.
