#!/usr/bin/env bash
# Rebuild extension/content/devsnitcher-redaction.js from the vendored
# DEVSnitcher redaction sources (devsnitcher/redaction/).
#
# DEVSnitcher's own build uses esbuild (its scripts/build.js). That is
# the preferred tool — but in this environment esbuild does not run:
# its native binary segfaults and its WASM build arrives truncated,
# because npm downloads through the egress proxy come back empty or
# cut short (verified 2026-11-05: three installs, three corrupt
# results). The working build here is bun, already on the machine.
# Same input, same output contract: the vendored redaction modules
# bundled as one IIFE exposing DevsnitcherRedaction on globalThis,
# which the observer content script calls before text leaves the page.
set -euo pipefail
cd "$(dirname "$0")/.."

BUN="${BUN:-/opt/hatch-image/bin/bun}"
if ! command -v "$BUN" >/dev/null 2>&1; then
  echo "bun not found at $BUN (override with \$BUN)" >&2
  exit 1
fi

OUT="extension/content/devsnitcher-redaction.js"
TMP="$(mktemp)"
"$BUN" build extension/redaction-entry.ts --target=browser --format=iife \
  --outfile="$TMP"
{
  echo "// Built file — do not hand-edit."
  echo "// Source: devsnitcher/redaction/ (ArchePersona/devsnitcher @"
  echo "// 9b12f5719b97e2a30c3e12b3b97b95b35a025cc4, vendored verbatim in"
  echo "// this repo). Built by extension/build-redaction.sh from"
  echo "// extension/redaction-entry.ts. Rebuild after any change to"
  echo "// devsnitcher/redaction/; this bundle is what the observer"
  echo "// actually runs."
  cat "$TMP"
} > "$OUT"
rm -f "$TMP"
echo "wrote $OUT"
