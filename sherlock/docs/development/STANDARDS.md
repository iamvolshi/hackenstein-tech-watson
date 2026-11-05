# SHERLOCK Engineering Standard

Every meaningful milestone must be recoverable.
Every code change must be verifiable.
Every deployment must be deliberate.

---

## Repository Structure

```
SHERLOCK/
    ./STANDARDS.md            ← Canonical engineering standard
    ./MILESTONES.md           ← Engineering history
    ../architecture/ARCHITECTURE.md         ← System architecture
    README.md
    .opencode/
        ./STANDARDS.md        ← AI operating instructions
    public/
        app.html            ← Mission Control (main application)
        about.html          ← Public about page
        index.html          ← Landing page
        styles.css          ← Mission Control visual system
        src/
            app.js          ← Main application logic
            theme.js        ← Theme manager module
            styles.css      ← Source styles (synced to public/)
            ...
        images/
            ...
    src/                    ← Server-side / build sources
        ...
    archive/                ← Historical snapshots
        about-history/
```

---

## Git Workflow

### Commits

- Every commit should be atomic and focused
- Commit messages should be concise and descriptive
- Never commit secrets, keys, or credentials
- Stage only files related to the change

### Branches

- `main` is the production branch
- All work happens on `main` unless a feature branch is explicitly needed

### "Never Leave Green"

Before stopping for the day:

1. `git status` → clean
2. Every milestone committed
3. GitHub synchronized
4. `./MILESTONES.md` updated if applicable
5. Tag created if milestone
6. Deployment complete (if applicable)

---

## Milestones & Releases

### Milestone Tag Format

```
<area>-YYYY-MM-DD-HHMM
```

Examples:
- `about-page-2026-07-16-0652`
- `theme-system-2026-07-16-0706`

### Release Tag Format

```
release-<description>-YYYY-MM-DD-HHMM
```

Examples:
- `release-theme-verified-2026-07-16-0724`

### Rules

- 24-hour local time (`HHMM`)
- ISO date (`YYYY-MM-DD`)
- Lowercase
- Hyphen-separated
- One annotated tag per milestone/release
- Every tag gets a meaningful annotation
- No generic `v1`, `v2`, or `release` tags

### When to Tag

- **Milestone:** When a meaningful unit of work is complete and verified
- **Release:** When a milestone has passed formal smoke testing

---

## Deployment

### Standard Deployment

```bash
firebase deploy --only hosting
```

### Verification After Deployment

- Confirm the live site loads
- Confirm the changed feature works
- Confirm no console errors
- Confirm no regressions in adjacent features

### Deployment Checklist

1. All changes committed
2. `./MILESTONES.md` updated (if applicable)
3. Tag created (if milestone)
4. Firebase deploy successful
5. Live site verified

---

## Verification

### Smoke Test Requirements

Every significant feature should be verified against:

1. **First interaction** — Does it work on first visit?
2. **Persistence** — Does it survive refresh/reopen?
3. **Cross-page** — Does it work across all relevant views?
4. **Responsive** — Desktop, tablet, mobile?
5. **Accessibility** — Keyboard navigation, focus indicators, contrast?
6. **Performance** — No FOUC, no flash, no console errors, no layout shifts?
7. **Regression** — Does existing functionality still work?

### Verified Release

A feature is "verified" only after passing a formal smoke test.
Tag as `release-<description>-YYYY-MM-DD-HHMM`.

---

## Coding Standards

### General Principles

- Preserve existing behavior unless explicitly changing it
- Preserve responsive layout
- Preserve accessibility
- Preserve readability
- Preserve maintainability
- The preferred solution is the one requiring the fewest corrections

### CSS

- Use CSS custom properties for themeable values
- Never hardcode colors in selectors — use variables
- Follow existing naming conventions
- Keep selectors specific enough to avoid collisions but generic enough to be reusable

### JavaScript

- Follow existing code patterns
- Wrap localStorage access in try/catch
- Use feature detection over browser detection
- Keep functions focused and small
- Document non-obvious behavior with comments

### HTML

- Semantic elements over divs
- ARIA attributes for accessibility
- Meaningful alt text for images
- Logical heading hierarchy

---

## Code Review Responsibilities

### Standard Changes

Standard changes (HTML, CSS, JS, UI, bug fixes, refactoring, documentation, deployment, git, cleanup) may proceed with normal review.

### Changes Requiring Extra Review

Before accepting changes involving:

- Authentication
- Data deletion
- Security rules
- Billing
- Encryption
- Migrations
- Architecture

perform a manual review before committing.

### Architectural Changes

All architectural changes must remain consistent with `../architecture/ARCHITECTURE.md`. If a change affects the system's fundamental design, data flow, agent behavior, or invariants, update `../architecture/ARCHITECTURE.md` to reflect the new reality.

---

## Model Evaluation

### Operating Principle

Do not judge a model by its benchmark.
Do not judge a model by its name.
Judge it by the quality of the work it produces on SHERLOCK.

If it consistently produces correct, maintainable code with minimal supervision, it is the correct tool.

### Evaluation Categories

Periodically evaluate coding assistants using real SHERLOCK work:

| Category | Question |
|----------|----------|
| **Correctness** | Did it solve the problem? |
| **Instruction Following** | Did it implement exactly what was requested? |
| **Regression Rate** | Did it break unrelated functionality? |
| **Architecture Awareness** | Did it preserve existing structure? Did it fit SHERLOCK? |
| **Code Quality** | Is it readable, consistent, maintainable? |
| **Hallucination Rate** | Did it invent APIs, files, or guess? |
| **Productivity** | How many manual corrections were required? |

### Trust Model

- Trust is earned
- A model begins with low trust
- Each successful task increases confidence
- Repeated regressions reduce confidence
- No model receives permanent trust

### SHERLOCK Principle

The best coding model is not the one with the highest benchmark.
The best coding model is the one that consistently helps SHERLOCK move forward with the least friction.

Performance outweighs reputation.
Results outweigh marketing.
Evidence outweighs assumptions.

---

## Success Criteria

A successful coding assistant:

- Understands context
- Follows instructions
- Minimizes regressions
- Avoids unnecessary rewrites
- Preserves working code
- Produces small, reviewable commits
- Explains changes when requested
