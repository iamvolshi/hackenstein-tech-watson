"""Phase 8 — One interface, backend.

The interface backend only: personas, empty model sockets,
talk + record link, cannot-answer, close-day both ways,
days / day / search, Sherlock requisition + deliver,
ROSIE hands, observing, and the loopback HTTP server.
Fictional content only; every interface gets a fresh
tmp data dir. No literal Chrome run — not a gate, and not
possible here.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

import pytest

from scribe.interface import ENDPOINT, ScribeInterface
from scribe.model_sockets import elle_socket, status as sockets_status, watson_socket
from scribe.peep_adapter import ChatEvent
from scribe.personas import plate, resolve_persona


class _StubEngine:
    """A stand-in engine with a chosen cartridge list, for the plate."""

    def __init__(self, cartridges):
        self._cartridges = tuple(cartridges)

    def cartridges(self):
        return self._cartridges


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


# ------------------------------------------------------------------
# Personas: the plate, honest availability, no faked try-outs
# ------------------------------------------------------------------

def test_persona_plate_live_engine(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    rows = {row["id"]: row for row in iface.plate()}
    assert [row["id"] for row in iface.plate()] == [
        "scribe", "brunel", "build_your_own"]
    assert rows["scribe"]["status"] == "available"
    assert rows["scribe"]["cartridge"] == "brunel"
    assert rows["brunel"]["status"] == "available"
    assert rows["brunel"]["cartridge"] == "brunel"
    assert rows["brunel"]["name"] == "Brunel"
    # No cartridge file, no row at all — caveman and psyrene
    # are not on the plate, not even as "not available" seats.
    assert "caveman" not in rows
    assert "psyrene" not in rows
    assert rows["build_your_own"]["status"] == "coming_later"
    assert rows["build_your_own"]["cartridge"] is None


def test_persona_plate_reads_availability_at_runtime():
    # Brunel registered -> scribe + brunel available.
    available = {r["id"]: r for r in plate(_StubEngine(("brunel",)))}
    assert available["scribe"]["status"] == "available"
    assert available["brunel"]["status"] == "available"
    # Nothing registered -> only the build-your-own socket.
    # Scribe goes with brunel: no cartridge, no default voice.
    bare = {r["id"]: r for r in plate(_StubEngine(()))}
    assert set(bare) == {"build_your_own"}
    # A cartridge nobody hard-coded shows up by name from the
    # registry, and scribe stays off the plate without brunel.
    other = {r["id"]: r for r in plate(_StubEngine(("testy",)))}
    assert set(other) == {"testy", "build_your_own"}
    assert other["testy"]["status"] == "available"
    assert other["testy"]["cartridge"] == "testy"


def test_resolve_persona_refusals_are_plain():
    engine = _StubEngine(("brunel",))
    assert resolve_persona(engine, "scribe") == "brunel"
    assert resolve_persona(engine, "brunel") == "brunel"
    # No cartridge file -> unknown persona, plainly.
    with pytest.raises(ValueError, match="unknown persona|no cartridge file"):
        resolve_persona(engine, "caveman")
    with pytest.raises(ValueError, match="unknown persona|no cartridge file"):
        resolve_persona(engine, "psyrene")
    with pytest.raises(ValueError, match="cannot answer|coming_later|later"):
        resolve_persona(engine, "build_your_own")
    with pytest.raises(ValueError, match="unknown persona"):
        resolve_persona(engine, "nope")
    with pytest.raises(ValueError, match="not registered"):
        resolve_persona(_StubEngine(()), "scribe")


def test_talk_with_unavailable_persona_raises(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    with pytest.raises(ValueError, match="unknown persona|no cartridge file"):
        iface.talk("hello", persona="caveman")


# ------------------------------------------------------------------
# Model sockets: wired in, left empty
# ------------------------------------------------------------------

def test_model_sockets_empty(monkeypatch):
    # No key in the environment: every socket is empty, and the
    # reason says the key is missing — never a live claim.
    for name in (
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_MODEL_TALK",
        "OPENROUTER_MODEL_ELLE",
        "OPENROUTER_MODEL_WATSON",
    ):
        monkeypatch.delenv(name, raising=False)
    from scribe.model_sockets import talk_socket

    assert talk_socket() is None
    assert elle_socket() is None
    assert watson_socket() is None
    state = sockets_status()
    assert state["talk_provider"] is None
    assert state["elle_provider"] is None
    assert state["watson_provider"] is None
    assert state["sockets"] == "empty"
    assert "OPENROUTER_API_KEY" in state["reason"]


# ------------------------------------------------------------------
# Talk: a turn filed in the K-record, one click away
# ------------------------------------------------------------------

def test_talk_files_turn_and_record_link_resolves(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    result = iface.talk("the amber lighthouse rota is pinned for Friday")
    assert result["persona"] == "scribe"
    assert result["cartridge"] == "brunel"
    assert result["provider"] == "mock — no model wired"
    assert result["reply"]
    assert result["kid"]
    assert result["katie_event_id"]
    assert result["capture"] == "typed"
    assert result["curator_seq"] is not None
    found = iface.record_for(result["katie_event_id"])
    assert found is not None
    assert found["kid"] == result["kid"]
    assert found["event_id"] == result["katie_event_id"]
    assert found["content"] == "the amber lighthouse rota is pinned for Friday"
    assert found["day"] == result["day"]
    assert found["tick"] == result["tick"]
    assert found["curator_seq"] == result["curator_seq"]
    assert iface.record_for("no-such-event") is None
    check = iface.verify()
    assert check["katie_ok"] is True
    assert check["ratter_ok"] is True


def test_talk_cannot_answer_is_shown_not_hidden(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    # A made-up name with nothing in the record behind it.
    result = iface.talk("what did Zorp Blindle say about the quorum?")
    assert result["erie_found"] is False
    assert result["cannot_answer"] is True
    assert result["erie_cannot_answer"] is True
    assert "cannot-answer, not a guess" in result["note"]
    assert result["katie_event_id"]  # the turn is still filed


# ------------------------------------------------------------------
# Close the day: button AND typed command, idempotent
# ------------------------------------------------------------------

def test_close_day_button_and_command_idempotent(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    iface.talk("the amber lighthouse rota is pinned for Friday")
    first = iface.close_day_button()
    assert first["date"] == _today()
    assert first["facts"] == 1
    assert first["appended"] > 0
    # Typed command, second close of the same day: nothing appended.
    second = iface.talk("/close-day")
    assert second["closed_day"]["appended"] == 0
    assert second["closed_day"]["date"] == _today()
    assert second["closed_day"]["skipped"] > 0
    assert second["persona"] == "scribe"
    third = iface.talk("close the day")
    assert third["closed_day"]["appended"] == 0
    assert iface.talk("CLOSE_DAY")["closed_day"]["appended"] == 0


# ------------------------------------------------------------------
# Days / day / search over the filed record
# ------------------------------------------------------------------

def test_days_day_search(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    iface.talk("the amber lighthouse rota is pinned for Friday")
    iface.talk("bring the spare torch to the lighthouse")
    today = _today()
    assert iface.days() == [today]
    one = iface.day(today)
    assert one["date"] == today
    assert one["chapters"] == [ENDPOINT]
    assert len(one["facts"]) == 2
    assert all(f["label"] == "fact" for f in one["facts"])
    hits = iface.search("lighthouse")
    assert len(hits) == 2
    assert all(h["label"] == "fact" for h in hits)
    assert all("seq" in h and "when" in h for h in hits)
    assert iface.search("LIGHTHOUSE") == hits  # case-insensitive
    assert iface.search("nothing matches this phrase") == []
    assert iface.search("") == []
    with pytest.raises(ValueError):
        iface.day("not-a-date")


# ------------------------------------------------------------------
# Sherlock: requisition returns at once; deliver tells via Watson
# ------------------------------------------------------------------

def _observe_for_sherlock(iface):
    return iface.pipeline.observe(ChatEvent(
        source="demo",
        endpoint=ENDPOINT,
        sender="Mara",
        text="Meet Tuesday at 3 at the Harbour Café?",
        when="2026-11-05T14:03:00Z",
        kind="message",
        observer="extension",
    ))


def test_sherlock_requisition_returns_at_once_and_talk_keeps_working(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    task = iface.requisition("what did we agree on Tuesday?")
    assert task["status"] == "requisitioned"
    assert task["task_id"]
    assert task["bounds"]["kid"] == iface.pipeline.resume.kid
    assert task["bounds"]["endpoint"] == ENDPOINT
    # Talk still works while the task sits requisitioned.
    reply = iface.talk("noted, carrying on")
    assert reply["reply"]
    current = {t["task_id"]: t for t in iface.tasks()}
    assert current[task["task_id"]]["status"] == "requisitioned"


def test_sherlock_deliver_tells_with_kid_bound_evidence(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    _observe_for_sherlock(iface)
    chapters_before = iface.day("2026-11-05")["facts"]
    task = iface.requisition("what did we agree on Tuesday?")
    done = iface.deliver(task["task_id"])
    assert done["status"] == "delivered"
    assert done["task_id"] == task["task_id"]
    assert "meet tuesday at 3" in done["telling"].lower()
    assert len(done["clinical_bundle"]) == 1
    item = done["clinical_bundle"][0]
    assert item["kid"] == iface.pipeline.resume.kid
    assert item["katie_event_id"]
    assert item["text"] == "Meet Tuesday at 3 at the Harbour Café?"
    assert done["skipped_unbound"] == 0
    assert done["citations"]
    # The telling is filed as a derived judgment, never as a fact,
    # and the Curator chapters are untouched by the delivery.
    assert iface.day("2026-11-05")["facts"] == chapters_before
    judgments = iface.day("2026-11-05")["summaries"]
    tellings = [j for j in judgments
                if (j.get("what") or {}).get("kind") == "scribe-watson-telling"]
    assert tellings, "Watson telling must be filed as a judgment"
    assert all(j["label"] == "judgment" for j in tellings)
    assert {t["task_id"]: t for t in iface.tasks()}[
        task["task_id"]]["status"] == "delivered"
    # Delivering again is refused — the task is done.
    with pytest.raises(ValueError, match="not requisitioned"):
        iface.deliver(task["task_id"])
    with pytest.raises(ValueError, match="unknown Sherlock task"):
        iface.deliver("no-such-task")


def test_sherlock_tasks_append_only(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    _observe_for_sherlock(iface)
    task = iface.requisition("what did we agree on Tuesday?")
    iface.deliver(task["task_id"])
    lines = (tmp_path / "data" / "sherlock-tasks.jsonl").read_text(
        encoding="utf-8").splitlines()
    assert len(lines) == 2  # requisitioned, then delivered — never rewritten
    assert json.loads(lines[0])["status"] == "requisitioned"
    assert json.loads(lines[1])["status"] == "delivered"


# ------------------------------------------------------------------
# ROSIE: fenced, approval default ask, nothing runs inline
# ------------------------------------------------------------------

def test_rosie_request_without_environment_refuses(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    with pytest.raises(ValueError, match="no ROSIE environment"):
        iface.request_hand("echo hello")


def test_rosie_environment_request_approve_queue(tmp_path):
    iface = ScribeInterface(tmp_path / "data", queue_dir=tmp_path / "queue")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    env = iface.set_environment(workspace)
    assert env == {"workspace": str(workspace), "policy": "ask",
                   "shell": "powershell"}
    assert (tmp_path / "data" / "rosie-environment.json").is_file()
    # Outside the workspace is refused — never the whole computer.
    with pytest.raises(ValueError, match="outside the ROSIE workspace"):
        iface.request_hand("echo hello", cwd=str(tmp_path))
    with pytest.raises(ValueError, match="existing directory"):
        iface.set_environment(tmp_path / "no-such-folder")
    # A subfolder inside the workspace is fine.
    inner = workspace / "notes"
    inner.mkdir()
    record = iface.request_hand("echo alive", cwd=str(inner), timeout=30)
    assert record["status"] == "awaiting_approval"
    assert record["cmd"] == "echo alive"
    assert record["cwd"] == str(inner.resolve())
    assert record["timeout"] == 30
    # Nothing issued yet: not in the queue, no result.
    assert record["uuid"] not in iface.queue.pending()
    assert iface.hand_result(record["uuid"]) is None
    # Approve: into the queue, and only there — no done file appears
    # without a poller, so nothing ran inline.
    approved = iface.approve_hand(record["uuid"])
    assert approved == {"uuid": record["uuid"], "status": "approved_issued"}
    assert record["uuid"] in iface.queue.pending()
    pending = json.loads((tmp_path / "queue" / "pending"
                          / f"{record['uuid']}.json").read_text(encoding="utf-8"))
    assert pending == {"cmd": "echo alive", "cwd": str(inner.resolve()),
                       "timeout": 30}
    assert iface.hand_result(record["uuid"]) is None  # no poller ran
    assert not (tmp_path / "queue" / "done").is_dir() or \
        record["uuid"] not in iface.queue.done()
    # Approving again is refused.
    with pytest.raises(ValueError, match="not awaiting approval"):
        iface.approve_hand(record["uuid"])
    with pytest.raises(ValueError, match="unknown ROSIE approval"):
        iface.approve_hand("no-such-uuid")


# ------------------------------------------------------------------
# Observing: in-page, demure, off until switched on
# ------------------------------------------------------------------

def test_observing_toggle_and_hosts(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    assert iface.observing is False
    assert iface.set_observing(True, ["web.whatsapp.com"]) == {
        "observing": True, "hosts": ["web.whatsapp.com"]}
    assert iface.observing is True
    assert iface.set_observing(False) == {
        "observing": False, "hosts": ["web.whatsapp.com"]}
    with pytest.raises(ValueError, match="unknown observing host"):
        iface.set_observing(True, ["evil.example.com"])
    assert iface.observing is False  # the refusal changed nothing


# ------------------------------------------------------------------
# Status + loopback HTTP server
# ------------------------------------------------------------------

def test_status_shape(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    state = iface.status()
    assert state["kid"] == iface.pipeline.resume.kid
    assert state["bridge"] == "loopback only"
    assert state["observing"] is False
    assert state["persona"] == "scribe"
    assert len(state["personas"]) == 3
    assert state["sockets"]["sockets"] == "empty"
    assert state["sherlock_tasks"] == {"total": 0, "requisitioned": 0,
                                       "delivered": 0}
    assert state["rosie"] is None


def test_http_server_loopback_only(tmp_path):
    iface = ScribeInterface(tmp_path / "data")
    server = iface.serve(0)
    assert server.server_address[0] == "127.0.0.1"
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        def get(path):
            with urllib.request.urlopen(base + path) as resp:
                return resp.status, json.loads(resp.read())

        def post(path, payload):
            req = urllib.request.Request(
                base + path,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())

        code, body = get("/api/status")
        assert code == 200
        assert body["kid"] == iface.pipeline.resume.kid
        code, body = post("/api/talk", {"text": "the amber lighthouse rota"})
        assert code == 200
        assert body["persona"] == "scribe"
        assert body["katie_event_id"]
        code, body = get("/api/days")
        assert code == 200
        assert body["days"] == [_today()]
        # The page now exists: GET / serves it (it used to 404 with
        # "no page yet" before the page builder delivered it).
        with urllib.request.urlopen(base + "/") as resp:
            assert resp.status == 200
            page = resp.read().decode("utf-8")
        assert "Scribe" in page
        assert "Sherlock" in page
        # Unknown route: 404. Bad input: 400.
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(base + "/api/nope")
        assert exc.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as exc:
            post("/api/talk", {})
        assert exc.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
