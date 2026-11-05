"""End to end: one observation through the whole loop, locally.

PEEP sees -> RATTER records -> engines run -> SHERLOCK investigates
-> WATSON tells it -> Curator files.
Then: restart the pipeline on the same data dir and the record is
still there; re-file from RATTER and nothing is appended twice.
"""
from scribe.peep_adapter import ChatEvent
from scribe.pipeline import ScribePipeline


def _observe(pipe):
    return pipe.observe(ChatEvent(
        source="demo",
        endpoint="Harbour Café — chat with Theo",
        sender="Mara",
        text="Meet Tuesday at 3 at the Harbour Café?",
        when="2026-11-05T14:03:00Z",
        kind="message",
        observer="extension",
    ))


def test_full_loop(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    assert pipe.resume.kid, "ARCHE boot must mint a KID"
    assert pipe.resume.chain_ok
    result = _observe(pipe)
    assert result["ratter_seq"] == 1
    assert result["filed"] is True
    assert result["judgments"] == 1  # the appointment reading
    assert result["sherlock_evidence"] == 1  # the case bundle grew
    assert result["watson_telling"] is not None
    assert "meet tuesday at 3" in result["watson_telling"].lower()
    assert result["watson_confidence"] == 0.6  # one claim -> 0.6
    check = pipe.verify_all()
    assert check["peep_events"] == 1
    assert check["ratter_ok"] is True
    assert check["katie_ok"] is True
    assert check["sherlock_evidence"] == 1
    assert check["watson_ok"] is True
    # 1 fact + 1 derive judgment + 1 Watson telling (derived)
    assert check["curator_entries"] == 3
    pipe.shutdown()


def test_restart_resumes_and_refile_is_idempotent(tmp_path):
    data = tmp_path / "data"
    pipe = ScribePipeline(data)
    _observe(pipe)
    kid_first = pipe.resume.kid
    pipe.shutdown()

    pipe2 = ScribePipeline(data)
    assert pipe2.resume.kid == kid_first, "same KID after restart"
    assert pipe2.resume.turns_total == 1
    check = pipe2.verify_all()
    assert check["ratter_ok"] is True
    assert check["katie_ok"] is True
    before = (data / "k-record.jsonl").read_bytes()
    result = pipe2.refile_from_ratter()
    assert result["appended"] == 0
    assert (data / "k-record.jsonl").read_bytes() == before
    pipe2.shutdown()


def test_snapshot_goes_through_the_same_loop(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    result = pipe.file_snapshot("fixtures/sample-whatsapp.txt", "whatsapp")
    assert result["parsed"] == 5
    assert result["filed"] == 5
    check = pipe.verify_all()
    assert check["peep_events"] == 5
    assert check["ratter_ok"] is True
    assert check["curator_entries"] >= 5
    pipe.shutdown()


def test_bridge_round_trip(tmp_path):
    """The extension's door: POST an observation, it lands in all three records."""
    import json
    import threading
    import urllib.request

    pipe = ScribePipeline(tmp_path / "data")
    server = pipe.bridge.serve(port=18765)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:18765/observe",
            data=json.dumps({
                "source": "demo", "endpoint": "Harbour Café",
                "sender": "Theo", "text": "See you Tuesday.",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 202
            body = json.loads(resp.read())
        assert body["accepted"] is True
        assert pipe.peep.count() == 1
        assert len(pipe.ratter.read_all()) == 1
        # 1 fact + 1 Watson telling (derived); no derive kinds here
        assert len(pipe.curator.read_all()) == 2
        kinds = [e["what"]["kind"] for e in pipe.curator.read_all()]
        assert "scribe-watson-telling" in kinds
    finally:
        server.shutdown()
        pipe.shutdown()
