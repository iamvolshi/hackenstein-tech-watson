"""Extension gates — the terms are enforced by default, in the code.

- The manifest requests no chat-host permissions: no content
  script runs on LinkedIn or WhatsApp unless the user enables it.
- gates.js names web.whatsapp.com and linkedin.com as GATED, with
  the platform's own words quoted.
- The background worker only injects into enabled hosts.
- The popup cannot enable a gated host without the user's explicit
  acknowledgment checkbox.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"


def test_manifest_has_no_chat_host_permissions():
    manifest = json.loads((EXT / "manifest.json").read_text())
    host_perms = manifest.get("host_permissions", [])
    assert host_perms == ["http://127.0.0.1:8765/*"]
    assert "content_scripts" not in manifest
    for perm in manifest.get("permissions", []):
        assert perm not in ("webRequest", "cookies", "history", "debugger")


def test_gates_name_whatsapp_and_linkedin_gated():
    gates = (EXT / "gates.js").read_text()
    assert '"web.whatsapp.com"' in gates
    assert '"www.linkedin.com"' in gates
    assert "GATED_HOSTS" in gates
    # The platform's own words, quoted in the gate file.
    assert "browser plugins" in gates and "scrape or copy the" in gates
    assert "automated or other means" in gates
    assert "restricted or shut down" in gates
    # The WhatsApp quote spans two concatenated string literals.
    assert "may cause" in gates and "your account to be banned" in gates


def test_background_only_injects_enabled_hosts():
    bg = (EXT / "background.js").read_text()
    assert "isEnabled(host)" in bg
    assert "if (!(await isEnabled(host))) return false;" in bg


def test_content_script_is_read_only():
    content = (EXT / "content" / "observe.js").read_text()
    assert "fetch(BRIDGE_URL" in content  # talks to the local bridge only
    # Scan code, not comments: the header comment itself names the
    # things the script must not touch.
    code = "\n".join(
        line for line in content.splitlines()
        if not line.strip().startswith("//")
    )
    for forbidden in ("click()", ".submit(", "sendMessage", "localStorage",
                      "document.cookie", "chrome.tabs.create"):
        assert forbidden not in code, f"content script must not contain {forbidden}"


def test_popup_requires_explicit_acknowledgment():
    popup = (EXT / "popup" / "popup.js").read_text()
    assert "I have read the terms above and I accept the risk" in popup
    assert "btn.disabled = true" in popup
    assert "scribe-enable-host" in popup


def test_demo_page_is_fictional():
    demo = (ROOT / "demo" / "chat.html").read_text()
    assert "fictional" in demo
    assert "data-scribe-message" in demo
