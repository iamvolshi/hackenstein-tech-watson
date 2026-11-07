"""Phase 8 — One interface, the page.

HTTP end-to-end tests for ``scribe/interface_page.html`` served
by the loopback interface server. No browser, no Chrome — a
literal Chrome run is NOT a gate and cannot happen here.
Fictional content only; every server gets a fresh tmp data dir.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

import pytest

from scribe.interface import ENDPOINT, ScribeInterface
from scribe.peep_adapter import ChatEvent


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


class _Server:
    """A loopback interface server on a free port, with helpers."""

    def __init__(self, tmp_path):
        self.iface = ScribeInterface(tmp_path / "data",
                                     queue_dir=tmp_path / "queue")
        self.server = self.iface.serve(0)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as resp:
            return resp.status, resp.read()

    def get_json(self, path):
        code, raw = self.get(path)
        return code, json.loads(raw)

    def post(self, path, payload):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())


@pytest.fixture
def server(tmp_path, monkeypatch):
    # Hermetic on the model sockets: whatever OPENROUTER_*
    # vars the shell happens to carry must not leak into the
    # status the page tests read — the sockets are empty here.
    for name in (
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_MODEL_TALK",
        "OPENROUTER_MODEL_ELLE",
        "OPENROUTER_MODEL_WATSON",
    ):
        monkeypatch.delenv(name, raising=False)
    srv = _Server(tmp_path)
    yield srv
    srv.close()


# ------------------------------------------------------------------
# GET / serves the one page, with every section, no popups
# ------------------------------------------------------------------

def test_get_root_serves_page_as_html_not_plain_text(server):
    # Darren's Chrome showed the raw page source as text: the
    # server was sending the page as text/plain. It must be
    # text/html or a browser shows source instead of the page.
    with urllib.request.urlopen(server.base + "/") as resp:
        assert resp.status == 200
        assert resp.headers.get_content_type() == "text/html"
        assert resp.read().decode("utf-8").lstrip().startswith("<!DOCTYPE html>")


def test_get_root_serves_page_with_all_sections(server):
    code, raw = server.get("/")
    assert code == 200
    page = raw.decode("utf-8")
    for marker in ("conversation", "Persona plate", "observing", "Curator",
                   "Sherlock", "ROSIE", "close-day"):
        assert marker in page, f"page is missing its {marker} section"
    # The page talks only to the loopback /api routes (relative fetches,
    # so no host is ever named in a URL) and says so in its status line.
    assert "/api/" in page
    assert "loopback" in page
    assert "http://" not in page.replace("http://127.0.0.1", ""), \
        "the page must not fetch from anywhere but loopback"


def test_page_gives_erie_no_voice(server):
    # Darren's ruling: ERIE has no voice like that. Her
    # cannot-answer is record status, never a spoken line in the
    # conversation — the page must not render it under a reply.
    _, raw = server.get("/")
    page = raw.decode("utf-8")
    assert "ERIE found nothing in the record" not in page
    assert 'className = "cannot"' not in page
    # The record link stays: the status is one click away, in the
    # record, where it belongs.
    assert "record" in page


def test_page_has_no_popups_anywhere(server):
    _, raw = server.get("/")
    page = raw.decode("utf-8")
    assert "window.open" not in page
    assert "alert(" not in page
    assert "confirm(" not in page


def test_page_is_plain_html_no_external_assets(server):
    _, raw = server.get("/")
    page = raw.decode("utf-8")
    assert "<!DOCTYPE html>" in page
    assert "<script" in page and "</script>" in page
    assert "cdn" not in page.lower()
    assert "https://" not in page
    assert "@import" not in page
    assert "fonts.googleapis" not in page
    # Parked for later: no Big Wheel, no folder animation.
    assert "Big Wheel" not in page
    assert "animation" not in page.lower()


# ------------------------------------------------------------------
# Talk, then the record link resolves
# ------------------------------------------------------------------

def test_talk_then_record_resolves_over_http(server):
    code, body = server.post(
        "/api/talk", {"text": "the amber lighthouse rota is pinned for Friday"})
    assert code == 200
    assert body["persona"] == "scribe"
    assert body["cartridge"] == "brunel"
    assert body["katie_event_id"]
    assert body["curator_seq"] is not None
    code, found = server.get_json(
        "/api/record?event_id=" + body["katie_event_id"])
    assert code == 200
    assert found["kid"] == body["kid"]
    assert found["event_id"] == body["katie_event_id"]
    assert found["day"] == body["day"]
    assert found["tick"] == body["tick"]
    assert found["trust"] is not None
    assert found["curator_seq"] == body["curator_seq"]
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.get("/api/record?event_id=no-such-event")
    assert exc.value.code == 404


def test_talk_cannot_answer_flag_over_http(server):
    _, body = server.post(
        "/api/talk", {"text": "what did Zorp Blindle say about the quorum?"})
    assert body["cannot_answer"] is True
    assert body["erie_found"] is False
    assert "cannot-answer" in body["note"]


# ------------------------------------------------------------------
# Days / day / search over filed facts
# ------------------------------------------------------------------

def test_days_day_search_over_http(server):
    server.post("/api/talk",
                {"text": "the amber lighthouse rota is pinned for Friday"})
    server.post("/api/talk", {"text": "bring the spare torch to the lighthouse"})
    today = _today()
    code, body = server.get_json("/api/days")
    assert code == 200
    assert body["days"] == [today]
    code, one = server.get_json("/api/day?date=" + today)
    assert code == 200
    assert one["date"] == today
    assert one["chapters"] == [ENDPOINT]
    assert len(one["facts"]) == 2
    assert all(f["label"] == "fact" for f in one["facts"])
    code, hits = server.get_json("/api/search?q=lighthouse")
    assert code == 200
    assert len(hits["results"]) == 2
    assert all(h["label"] == "fact" for h in hits["results"])
    _, empty = server.get_json("/api/search?q=nothing+matches+this+phrase")
    assert empty["results"] == []
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.get("/api/day?date=not-a-date")
    assert exc.value.code == 400


# ------------------------------------------------------------------
# Sherlock: requisition returns at once, deliver tells via Watson
# ------------------------------------------------------------------

def _observe_for_sherlock(server):
    return server.iface.pipeline.observe(ChatEvent(
        source="demo",
        endpoint=ENDPOINT,
        sender="Mara",
        text="Meet Tuesday at 3 at the Harbour Café?",
        when="2026-11-05T14:03:00Z",
        kind="message",
        observer="extension",
    ))


def test_sherlock_requisition_and_deliver_over_http(server):
    _observe_for_sherlock(server)
    code, task = server.post(
        "/api/sherlock/requisition",
        {"query": "what did we agree on Tuesday?"})
    assert code == 200
    assert task["status"] == "requisitioned"
    assert task["task_id"]
    assert task["bounds"]["endpoint"] == ENDPOINT
    assert task["bounds"]["kid"] == server.iface.pipeline.resume.kid
    # Talk keeps working while the task sits requisitioned.
    _, reply = server.post("/api/talk", {"text": "noted, carrying on"})
    assert reply["reply"]
    code, listed = server.get_json("/api/sherlock/tasks")
    assert code == 200
    current = {t["task_id"]: t for t in listed["tasks"]}
    assert current[task["task_id"]]["status"] == "requisitioned"
    # Deliver: Watson's telling, clinical bundle separate.
    code, done = server.post(
        "/api/sherlock/deliver", {"task_id": task["task_id"]})
    assert code == 200
    assert done["status"] == "delivered"
    assert "meet tuesday at 3" in done["telling"].lower()
    assert done["citations"]
    assert len(done["clinical_bundle"]) == 1
    item = done["clinical_bundle"][0]
    assert item["kid"] == server.iface.pipeline.resume.kid
    assert item["katie_event_id"]
    assert item["text"] == "Meet Tuesday at 3 at the Harbour Café?"
    _, listed = server.get_json("/api/sherlock/tasks")
    current = {t["task_id"]: t for t in listed["tasks"]}
    assert current[task["task_id"]]["status"] == "delivered"
    # Delivering again is refused.
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.post("/api/sherlock/deliver", {"task_id": task["task_id"]})
    assert exc.value.code == 400


# ------------------------------------------------------------------
# ROSIE: environment + request + approve through the API
# ------------------------------------------------------------------

def test_rosie_environment_request_approve_over_http(server, tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    code, env = server.post(
        "/api/rosie/environment", {"workspace": str(workspace)})
    assert code == 200
    assert env == {"workspace": str(workspace), "policy": "ask",
                   "shell": "powershell"}
    inner = workspace / "notes"
    inner.mkdir()
    code, record = server.post(
        "/api/rosie/request",
        {"cmd": "echo alive", "cwd": str(inner), "timeout": 30})
    assert code == 200
    assert record["status"] == "awaiting_approval"
    assert record["cmd"] == "echo alive"
    assert record["cwd"] == str(inner.resolve())
    assert record["timeout"] == 30
    # Nothing issued yet: no result.
    _, body = server.get_json(
        "/api/rosie/result?uuid=" + record["uuid"])
    assert body["result"] is None
    # Approve: into the queue, and only there — no result appears
    # without a poller, so nothing ran inline.
    code, approved = server.post(
        "/api/rosie/approve", {"uuid": record["uuid"]})
    assert code == 200
    assert approved == {"uuid": record["uuid"], "status": "approved_issued"}
    assert record["uuid"] in server.iface.queue.pending()
    _, body = server.get_json(
        "/api/rosie/result?uuid=" + record["uuid"])
    assert body["result"] is None
    # Outside the workspace is refused.
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.post("/api/rosie/request",
                    {"cmd": "echo hello", "cwd": str(tmp_path)})
    assert exc.value.code == 400


def test_rosie_request_without_environment_refuses_over_http(server):
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.post("/api/rosie/request", {"cmd": "echo hello"})
    assert exc.value.code == 400


# ------------------------------------------------------------------
# Status: sockets empty, plate from the cartridges folder
# ------------------------------------------------------------------

def test_status_sockets_empty_and_plate_from_folder(server):
    code, state = server.get_json("/api/status")
    assert code == 200
    assert state["bridge"] == "loopback only"
    assert state["sockets"]["sockets"] == "empty"
    assert state["sockets"]["elle_provider"] is None
    assert state["sockets"]["watson_provider"] is None
    rows = {row["id"]: row for row in state["personas"]}
    # Only what the cartridges folder offers: scribe through
    # brunel, brunel itself, and the build-your-own socket.
    assert set(rows) == {"scribe", "brunel", "build_your_own"}
    assert rows["build_your_own"]["status"] == "coming_later"
    assert rows["scribe"]["status"] == "available"
    # No cartridge file, no row — caveman and psyrene are
    # not on the plate at all.
    assert "caveman" not in rows
    assert "psyrene" not in rows


# ------------------------------------------------------------------
# Close the day: button AND typed command, same close
# ------------------------------------------------------------------

def test_close_day_button_and_command_over_http(server):
    server.post("/api/talk",
                {"text": "the amber lighthouse rota is pinned for Friday"})
    code, first = server.post("/api/close-day", {})
    assert code == 200
    assert first["date"] == _today()
    assert first["facts"] == 1
    assert first["appended"] > 0
    _, second = server.post("/api/talk", {"text": "/close-day"})
    assert second["closed_day"]["appended"] == 0
    assert second["closed_day"]["date"] == _today()
    _, third = server.post("/api/talk", {"text": "close the day"})
    assert third["closed_day"]["appended"] == 0


# ------------------------------------------------------------------
# Observing switch, in-page, through the API
# ------------------------------------------------------------------

def test_observing_toggle_over_http(server):
    code, state = server.post(
        "/api/observing", {"on": True, "hosts": ["web.whatsapp.com"]})
    assert code == 200
    assert state == {"observing": True, "hosts": ["web.whatsapp.com"]}
    _, status = server.get_json("/api/status")
    assert status["observing"] is True
    code, state = server.post("/api/observing", {"on": False})
    assert code == 200
    assert state["observing"] is False
    with pytest.raises(urllib.error.HTTPError) as exc:
        server.post("/api/observing",
                    {"on": True, "hosts": ["evil.example.com"]})
    assert exc.value.code == 400
