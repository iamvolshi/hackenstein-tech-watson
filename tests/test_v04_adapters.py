"""v0.4 adapters — ROSIE queue + runtime reporting, ARCHEE boot, ELLE recurrence.

The queue half is pure JSON and always runnable; the ROSIE runtime
half needs pydantic (and more, for Strands) so this environment
reports it unavailable — the test asserts the report is honest,
not that the runtime runs here. ARCHEE boots headless on the
MockProvider. ELLE's repetition lesson must form on the third
distinct turn, when the coordinator measures recurrence 2.
"""
import json
from pathlib import Path

from scribe.archee_adapter import ArcheeEngine
from scribe.engines.elle import ElleEngine
from scribe.rosie_adapter import RosieQueue, RosieRuntime

ROOT = Path(__file__).resolve().parent.parent


def test_rosie_queue_round_trip(tmp_path):
    queue = RosieQueue(tmp_path)
    cmd_id = queue.issue("Write-Output alive")
    assert cmd_id in queue.pending()
    assert queue.read_result(cmd_id) is None
    (tmp_path / "done").mkdir(exist_ok=True)
    (tmp_path / "done" / f"{cmd_id}.json").write_text(json.dumps({
        "exit": 0, "stdout": "alive", "stderr": "",
        "finished_at": "2026-11-05T00:00:00Z",
        "cmd": "Write-Output alive", "uuid": cmd_id,
    }))
    result = queue.poll(cmd_id, timeout=2)
    assert result is not None and result["stdout"] == "alive"
    assert cmd_id in queue.done()


def test_rosie_queue_sample_pair_is_the_protocol():
    pending = json.loads(
        (ROOT / "rosie-queue" / "commands" / "pending" / "SAMPLE-alive.json")
        .read_text()
    )
    done = json.loads(
        (ROOT / "rosie-queue" / "commands" / "done" / "SAMPLE-alive.json")
        .read_text()
    )
    assert set(pending) == {"cmd", "cwd", "timeout"}
    assert pending["cmd"] == "Write-Output 'alive'"
    assert set(done) == {"exit", "stdout", "stderr", "finished_at", "cmd", "uuid"}
    assert done["exit"] == 0 and done["stdout"].strip() == "alive"


def test_rosie_runtime_reports_availability_honestly(tmp_path):
    try:
        import pydantic  # noqa: F401
    except ImportError:
        pydantic_missing = True
    else:
        pydantic_missing = False
    runtime = RosieRuntime(tmp_path, policy="ask")
    if pydantic_missing:
        assert runtime.available is False
        assert "pydantic" in runtime.unavailable_reason
    else:
        assert runtime.available is True


def test_archee_boots_and_runs_a_mock_turn():
    engine = ArcheeEngine()
    assert engine.booted is True
    assert engine.cartridges() == ("brunel",)
    session_id = engine.new_session()
    reply = engine.turn(session_id, "Hello, ARCHE.")
    assert reply == "Hello! I am Brunel. How can I help you today?"
    assert engine.session_turns(session_id) == [
        ("Hello, ARCHE.", "Hello! I am Brunel. How can I help you today?")
    ]


def _history(texts):
    return [
        {"role": "user", "content": text, "author_name": "Mara",
         "day": 20762, "tick": i + 1}
        for i, text in enumerate(texts)
    ]


def test_elle_preference_forms_on_first_sight():
    engine = ElleEngine()
    lessons = engine.derive(
        history=_history(["I love harbour coffee"]),
        day=20762, tick=1,
    )
    assert lessons == ["Mara loves harbour coffee"]


def test_elle_repetition_needs_three_distinct_turns():
    two = _history([
        "the harbour coffee was good",
        "met at the harbour again",
    ])
    assert ElleEngine().derive(history=two, day=20762, tick=2) == []
    three = _history([
        "the harbour coffee was good",
        "met at the harbour again",
        "harbour mornings are the best",
    ])
    lessons = ElleEngine().derive(history=three, day=20762, tick=3)
    assert lessons == ["'harbour' comes up often — a recurring topic"]
