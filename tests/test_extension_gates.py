"""Extension gates — the CORRECTED framing (Darren, 2026-11-05).

PEEP looks into the browser: it reads what is already there —
what the user typed into the boxes, and the replies arriving on
the event bus. Nothing leaves the machine; read-only; not
scraping, not copying from servers.

The old tests pinning the per-site "observation acknowledgment"
— the LinkedIn/WhatsApp ToS quotes and the popup checkbox
blessing a ban risk — were the wrong framing and are REPLACED
here, not kept. What the gates pin now:

- The manifest requests no chat-host permissions: no content
  script runs on LinkedIn or WhatsApp unless the user enables it.
- gates.js names web.whatsapp.com and linkedin.com as KNOWN hosts
  with a plain per-host on/off toggle — no ToS quotes, no risk
  blessing, no GATED_HOSTS, no acknowledgment.
- The background worker only injects into enabled hosts, and
  injects the MAIN-world bus hook before the observer.
- The popup offers a plain enable/disable switch per host —
  no checkbox, no terms quote.
- Both content scripts stay read-only.
"""
import json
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


def test_gates_name_whatsapp_and_linkedin_as_plain_toggles():
    gates = (EXT / "gates.js").read_text()
    assert '"web.whatsapp.com"' in gates
    assert '"www.linkedin.com"' in gates
    assert "KNOWN_HOSTS" in gates
    # The corrected framing, stated in the file.
    assert "PEEP looks into the browser" in gates
    assert "not scraping" in gates
    # The struck framing must not come back: no ToS quotes, no
    # risk blessing, no gated-hosts acknowledgment flow.
    assert "GATED_HOSTS" not in gates
    assert "scrape or copy the" not in gates
    assert "restricted or shut down" not in gates
    assert "your account to be banned" not in gates
    assert "accept the risk" not in gates
    assert "User Agreement" not in gates


def test_background_only_injects_enabled_hosts():
    bg = (EXT / "background.js").read_text()
    assert "isEnabled(host)" in bg
    assert "if (!(await isEnabled(host))) return false;" in bg
    assert "GATED_HOSTS" not in bg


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
    # The two places are named as captures, with the DOM as fallback.
    assert '"typed"' in code and '"bus"' in code and '"dom"' in code


def test_popup_is_a_plain_toggle_no_acknowledgment():
    popup = (EXT / "popup" / "popup.js").read_text()
    html = (EXT / "popup" / "popup.html").read_text()
    assert "I have read the terms above and I accept the risk" not in popup
    assert "I have read the terms above and I accept the risk" not in html
    assert "btn.disabled" not in popup
    assert "gates.known" in popup
    assert "scribe-enable-host" in popup
    assert "scribe-disable-host" in popup
    # The corrected framing is what the popup tells the user.
    assert "event bus" in html


def test_demo_page_is_fictional():
    demo = (ROOT / "demo" / "chat.html").read_text()
    assert "fictional" in demo
    assert "data-scribe-message" in demo
    assert "data-scribe-input" in demo
