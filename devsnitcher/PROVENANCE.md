# DEVSnitcher — provenance

This directory is a **verbatim vendored copy** of the real DEVSnitcher —
not a rewrite, not a reimplementation.

- **Source repo:** https://github.com/ArchePersona/devsnitcher (public)
- **Commit copied:** `9b12f5719b97e2a30c3e12b3b97b95b35a025cc4`
  (`test(harness): only log bursts that actually fired`, 2026-09-18)
- **Date copied into Scribe:** 2026-11-05 (first as `vendor/devsnitcher/`
  in v0.1; moved to this top-level home in v0.4)
- **Copied by:** tarball of the exact commit via the GitHub API in v0.1;
  verified byte-identical with `diff -r` before the v0.4 move
  (`git mv vendor/devsnitcher devsnitcher/`). Note:
  `CenturionOversight/devsnitcher` is byte-identical at the same SHA —
  same content; the ArchePersona copy is used because that is what
  Scribe's copy came from.

## What is excluded

- Nothing. `.git` only (never copied). Everything else is present:
  `extension/` (the MV3 extension), `collectors/`, `devpeeper/`,
  `redaction/`, `report/`, `shared/`, `tests/`, `scripts/`,
  `package.json`, `README.md`, `LICENSE` (MIT).

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

DEVSnitcher — "Press SNITCH. Paste into AI." A browser extension for
developers: one action captures console errors, failed requests,
browser details, stack traces, and page context into a clean Markdown
report. No account, no cloud service, no AI provider built in. See
`README.md`.

## How Scribe uses it — live in v0.4, not reference-only

In v0.1–v0.3 this directory was reference only: Scribe's own extension
followed DEVSnitcher's *pattern* but ran none of its code. In v0.4 it
is live: Scribe's observer extension runs DEVSnitcher's real
`redaction/` code (token / URL / header / cookie redaction, bundled
from this tree by `extension/build-redaction.sh`) over observed chat
text before the text leaves the page for the Scribe bridge.

Why redaction is the seam: Scribe observes chats, and chats contain
pasted secrets — API keys, tokens, URLs carrying credentials. Those
must not land verbatim in an append-only record. DEVSnitcher is the
family's redaction machinery, and it is the only part of it that fits
the observer: DEVSnitcher itself is a *debugging* tool (console
errors, failed requests, page context for a bug report), not a chat
observer — Scribe does not run its collectors, its popup, or its
report flow. Only the redaction bundle is wired in, and the bundle
is built from this tree, never hand-copied.

Documented trade-off: redaction changes the observed text — the
record holds the message with secrets redacted, not the literal
keystrokes. That is deliberate: an append-only record must never
become a secret store. The redaction is mechanical (same patterns,
same replacements, every time) and is applied before the bridge, so
what RATTER records is what the bridge received.
