"""Observer capture (Phase 7) — PEEP looks into the browser.

Two places, not one: what is typed into the boxes (capture
"typed", the primary capture for outbound messages) and the reply
coming back on the event bus (capture "bus", via the MAIN-world
hook). The DOM message-list scan stays as the fallback (capture
"dom"), and a reply seen by both bus and DOM files once.

The JS half is proven under a node DOM-stub harness
(tests/node_observer_harness.js — same pattern as
test_devsnitcher_wiring.py: node subprocess, no real browser).
The Python half proves the capture field rides the whole
pipeline: ChatEvent -> PEEP payload -> RATTER -> Curator fact.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scribe.curator_file import CuratorFile, file_ratter_log
from scribe.peep_adapter import CAPTURES, ChatEvent, from_peep_event, to_peep_event
from scribe.pipeline import ScribePipeline

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "tests" / "node_observer_harness.js"
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_node_harness_typed_bus_dom_and_dedupe():
    """Typed capture, bus capture (fetch/XHR/WebSocket), redaction
    before send, bus+DOM dedupe — under the DOM stub."""
    result = subprocess.run(
        [NODE, str(HARNESS), str(ROOT)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    assert "observer capture OK: 7 posts" in result.stdout
    assert "2 dom, 2 typed, 3 bus" in result.stdout
    assert "redaction held on 2 fake tokens" in result.stdout


def test_page_bus_is_main_world_and_read_only():
    """The bus hook lives in the MAIN world, wraps fetch/XHR/WS,
    reads response clones only, and never touches the page."""
    src = (ROOT / "extension" / "content" / "page-bus.js").read_text(encoding="utf-8")
    assert 'window.__scribeBusHooked' in src
    assert "resp.clone()" in src
    assert 'window.postMessage({ __scribe_bus: true' in src
    # The world is chosen by background.js (executeScript), not here:
    # no injection call in the hook's own code.
    code = "\n".join(
        line for line in src.splitlines()
        if not line.strip().startswith("//")
    )
    assert "executeScript" not in code
    for forbidden in ("localStorage", "document.cookie", ".click(",
                      "XMLHttpRequest.prototype.open", "sendMessage"):
        assert forbidden not in code, f"page-bus must not contain {forbidden}"


def test_background_injects_bus_hook_in_main_world_first():
    src = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
    assert 'world: "MAIN"' in src
    assert src.index("page-bus.js") < src.index("observe.js")
    assert "KNOWN_HOSTS" in src
    assert "GATED_HOSTS" not in src


def test_demo_page_has_composer_and_simulated_bus():
    demo = (ROOT / "demo" / "chat.html").read_text(encoding="utf-8")
    assert "data-scribe-input" in demo
    assert "data-scribe-send" in demo
    assert 'fetch("replies.json")' in demo
    assert "fictional" in demo
    replies = json.loads((ROOT / "demo" / "replies.json").read_text(encoding="utf-8"))
    assert replies["replies"], "replies.json must carry fictional replies"
    assert all(
        r.get("sender") and r.get("text") for r in replies["replies"]
    )


# --- the capture field, end to end --------------------------------------

def _event(**over):
    data = {
        "source": "demo",
        "endpoint": "Harbour Café",
        "sender": "Mara",
        "text": "Meet Tuesday at 3?",
        "when": "2026-11-05T14:03:00Z",
        "kind": "message",
        "observer": "extension",
    }
    data.update(over)
    return ChatEvent.from_dict(data)


def test_capture_defaults_to_dom_and_validates():
    assert _event().capture == "dom"
    assert _event(capture="typed").capture == "typed"
    assert _event(capture="bus").capture == "bus"
    assert set(CAPTURES) == {"typed", "bus", "dom"}
    with pytest.raises(ValueError, match="capture must be one of"):
        _event(capture="scraped")
    with pytest.raises(ValueError, match="unknown observation fields"):
        _event(score=0.9)


def test_capture_round_trips_through_peep_payload(tmp_path):
    event = _event(capture="typed")
    assert event.to_dict()["capture"] == "typed"
    peep_event = to_peep_event(event, sequence=0)
    assert peep_event.payload["capture"] == "typed"
    assert from_peep_event(peep_event).to_dict() == event.to_dict()
    # Events stored before capture existed carry no capture;
    # they read back as "dom" — the scan was the only capture.
    from dataclasses import replace

    old_payload = dict(peep_event.payload)
    del old_payload["capture"]
    old_event = replace(peep_event, payload=old_payload)
    assert from_peep_event(old_event).capture == "dom"


def test_pipeline_files_capture_into_curator_fact(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    pipe.observe(_event(capture="typed", text="Typed from the box."))
    pipe.observe(_event(capture="bus", sender="Theo", text="Reply off the bus.", kind="reply"))
    pipe.observe(_event(capture="dom", sender="Theo", text="Seen on screen."))
    facts = [
        e for e in pipe.curator.read_all()
        if e["label"] == "fact"
    ]
    assert [f["what"]["capture"] for f in facts] == ["typed", "bus", "dom"]
    pipe.shutdown()


def test_snapshot_keeps_dom_capture(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    export = tmp_path / "chat.txt"
    export.write_text(
        "12/03/2026, 14:22 - Mara: hello from the export\n",
        encoding="utf-8",
    )
    pipe.file_snapshot(export, source="whatsapp")
    facts = [
        e for e in pipe.curator.read_all()
        if e["label"] == "fact"
    ]
    assert len(facts) == 1
    assert facts[0]["what"]["capture"] == "dom"
    pipe.shutdown()


def test_refile_from_ratter_keeps_capture(tmp_path):
    entries = [
        {"seq": 1, "when": "2026-11-05T14:03:00Z", "event_id": "e1",
         "source": "demo", "endpoint": "Harbour Café", "sender": "Mara",
         "text": "Typed from the box.", "kind": "message",
         "observer": "extension", "capture": "typed"},
        {"seq": 2, "when": "2026-11-05T14:04:00Z", "event_id": "e2",
         "source": "demo", "endpoint": "Harbour Café", "sender": "Theo",
         "text": "Reply off the bus.", "kind": "reply",
         "observer": "extension", "capture": "bus"},
    ]
    path = tmp_path / "k-record.jsonl"
    result = file_ratter_log(entries, path)
    assert result["appended"] == 2
    facts = [
        e for e in CuratorFile(path).read_all()
        if e["label"] == "fact"
    ]
    assert [f["what"]["capture"] for f in facts] == ["typed", "bus"]
