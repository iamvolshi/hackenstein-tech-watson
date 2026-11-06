"""DEVSnitcher wiring — the observer runs the real redaction code.

The bundle at extension/content/devsnitcher-redaction.js is built
from devsnitcher/redaction/ (vendored verbatim) by
extension/build-redaction.sh. These tests pin the wiring: the bundle
exists and redacts, observe.js calls it before text leaves the page,
and the background worker injects it before observe.js.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"
BUNDLE = EXT / "content" / "devsnitcher-redaction.js"

NODE = shutil.which("node")


def test_redaction_bundle_exists_and_exposes_redact_text():
    assert BUNDLE.is_file(), "run extension/build-redaction.sh"
    src = BUNDLE.read_text(encoding="utf-8")
    assert "DevsnitcherRedaction" in src
    assert "redactText" in src
    assert "do not hand-edit" in src


def test_redaction_entry_imports_vendored_tree():
    entry = (EXT / "redaction-entry.ts").read_text(encoding="utf-8")
    assert '../devsnitcher/redaction/index' in entry


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_redaction_bundle_redacts_secrets(tmp_path):
    check = tmp_path / "check.js"
    check.write_text(
        "const fs = require('fs');\n"
        f"eval(fs.readFileSync({str(BUNDLE)!r}, 'utf8'));\n"
        "const r = DevsnitcherRedaction.redactText;\n"
        "const cases = [\n"
        "  ['api_key: sk-live-12345', '[REDACTED]'],\n"
        "  ['Bearer abc.def.ghi', '[REDACTED]'],\n"
        "  ['https://example.com/cb?token=abc123&x=1', 'token=[REDACTED]&x=1'],\n"
        "  ['Meet Tuesday at 3?', 'Meet Tuesday at 3?'],\n"
        "];\n"
        "for (const [input, want] of cases) {\n"
        "  const out = r(input);\n"
        "  if (!out.includes(want)) {\n"
        "    console.error('FAIL', JSON.stringify(input), '->', JSON.stringify(out));\n"
        "    process.exit(1);\n"
        "  }\n"
        "  if (input.includes('sk-live') && out.includes('sk-live')) process.exit(1);\n"
        "  if (input.includes('abc123') && out.includes('abc123')) process.exit(1);\n"
        "}\n"
        "console.log('redaction OK');\n",
        encoding="utf-8",
    )
    result = subprocess.run([NODE, str(check)], capture_output=True,
                            text=True, timeout=30)
    assert result.returncode == 0, result.stderr or result.stdout


def test_observe_calls_redaction_before_send():
    src = (EXT / "content" / "observe.js").read_text(encoding="utf-8")
    assert "redactObserved(obs.text)" in src
    assert "DevsnitcherRedaction.redactText" in src
    # The redacted text — not the raw read — is what gets sent.
    assert re.search(r"text:\s*text,", src)


def test_background_injects_redaction_bundle_first():
    src = (EXT / "background.js").read_text(encoding="utf-8")
    # Two injections now: page-bus.js (MAIN world) first, then the
    # isolated-world pair. Find the injection holding observe.js.
    matches = re.findall(r'files:\s*\[(.*?)\]', src, re.DOTALL)
    assert matches, "background.js must list injected files"
    files = next(m for m in matches if "observe.js" in m)
    assert files.index("devsnitcher-redaction.js") < files.index("observe.js")
