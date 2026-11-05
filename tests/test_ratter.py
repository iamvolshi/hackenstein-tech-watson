"""RATTER is independent and tamper-evident.

- Independent: the log is a file of its own, readable without
  PEEP's database and without any other part of Scribe.
- Tamper-evident: change a line, delete a line, reorder lines —
  verification fails and says where.
- Durable: restart (a new RatterLog on the same file) and the
  record is still there, chain intact, appending continues.
"""
import json

from ratter import RatterLog, verify_file


def _obs(n=1, text="Meet Tuesday at 3?"):
    return {
        "event_id": f"evt-{n}",
        "source": "demo",
        "endpoint": "Harbour Café",
        "sender": "Mara",
        "text": text,
        "when": "2026-11-05T14:03:00Z",
        "kind": "message",
        "observer": "extension",
    }


def test_append_and_verify(tmp_path):
    log = RatterLog(tmp_path / "ratter.jsonl")
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    ok, detail = log.verify()
    assert ok, detail
    assert "2 entries" in detail


def test_record_is_independent_of_peep(tmp_path):
    """The RATTER file stands alone: plain JSONL, no database, no PEEP."""
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    lines = path.read_text().strip().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["text"] == "Meet Tuesday at 3?"
    assert entry["prev_hash"] == "GENESIS"
    assert entry["hash"] and entry["hash"] != entry["prev_hash"]


def test_tamper_a_record_verification_fails(tmp_path):
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    # Tamper: rewrite the first line's text, keep everything else.
    lines = path.read_text().splitlines()
    first = json.loads(lines[0])
    first["text"] = "Meet Tuesday at 3? (edited after the fact)"
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n")
    ok, detail = verify_file(path)
    assert not ok
    assert "hash mismatch" in detail


def test_delete_a_line_verification_fails(tmp_path):
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    log.append(_obs(3, "Bring the slides."))
    lines = path.read_text().splitlines()
    path.write_text("\n".join([lines[0], lines[2]]) + "\n")
    ok, detail = verify_file(path)
    assert not ok
    assert "seq break" in detail or "prev_hash" in detail


def test_restart_record_survives(tmp_path):
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    # Restart: a new handle on the same file.
    log2 = RatterLog(path)
    assert len(log2.read_all()) == 2
    ok, _ = log2.verify()
    assert ok
    entry = log2.append(_obs(3, "Bring the slides."))
    assert entry.seq == 3
    assert entry.prev_hash == log2.read_all()[1].hash
    ok, detail = log2.verify()
    assert ok, detail
