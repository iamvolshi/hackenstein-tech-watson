# ARCHE Private Junk Drawer

This folder is intentionally messy.

Junk does not mean worthless.

Junk means not yet sorted.

This is the unresolved utility drawer: the place for things that do not obviously belong together yet, but may become important later.

It exists so raw notes, pasted chat fragments, half-formed architecture thoughts, temporary handoff material, old fragments, odd terms, and loose ideas can land somewhere without pretending to be canonical.

## Status

```text
PRIVATE
NON-CANONICAL
RAW / UNVERIFIED
UNSORTED UTILITY
NOT PUBLIC COPY
NOT IMPLEMENTATION AUTHORITY
```

## What Belongs Here

```text
raw notes
conversation fragments
rough handoffs
scratch architecture ideas
temporary plans
unresolved terminology
old names / abandoned names
possible future modules
things worth keeping before they make sense
material that may become useful later
```

## What Does Not Belong Here

```text
production secrets
API keys
tokens
passwords
customer data
private user data
legal documents
anything that should never touch Git
```

## Rules

1. Nothing in this folder is canonical until promoted.
2. Do not build directly from junk drawer notes.
3. Do not delete old material merely because it looks messy, superseded, or strange.
4. Promote cleaned material into `docs/INTERNAL/` before treating it as architecture.
5. Public-safe material must be rewritten separately before going anywhere public.
6. When in doubt, mark the file as rough, stale, unresolved, or superseded.

## Promotion Path

```text
JUNK_DRAWER/raw_note.md
        ↓ preserve / sort / verify / compress
INTERNAL/topic_name.md
        ↓ sanitize / remove private mechanics
PUBLIC_SAFE/topic_name.md
```

The junk drawer is useful because the engine is big.

It is not garbage.

It is not the law.

It is where future circuitry may be hiding in a pile of weird little brackets.
