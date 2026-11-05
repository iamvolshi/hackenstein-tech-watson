// Bundle entry point for the Scribe observer's redaction bundle.
//
// Imports DEVSnitcher's real redaction code (../devsnitcher/redaction/,
// vendored verbatim) and exposes it as a global for the content
// script, which runs in the same isolated world as the bundle.
// Built by extension/build-redaction.sh — do not hand-edit the
// bundle at extension/content/devsnitcher-redaction.js.
import * as Redaction from "../devsnitcher/redaction/index";

(globalThis as unknown as { DevsnitcherRedaction: typeof Redaction }).DevsnitcherRedaction = Redaction;
