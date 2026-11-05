"""RATTER is independent and tamper-evident.

The real RATTER (CenturionOversight/ratter, vendored verbatim at
``ratter/``) records each observation as a v1.0.0 telemetry envelope
(``docs/event-contract.md``), hash-chained through
``integrity.payload_hash`` / ``previous_chain_hash`` / ``chain_hash``,
with the hashes computed by RATTER's own TypeScript code via the
bridge in ``scribe/ratter_adapter.py``. These tests exercise the
adapter (``scribe.ratter_adapter.RatterLog``) — the interface the
pipeline uses.

- Independent: the log is a file of its own, readable without
  PEEP's database and without any other part of Scribe.
- Tamper-evident: change a line, delete a line, reorder lines —
  verification fails and says where.
- Durable: restart (a new RatterLog on the same file) and the
  record is still there, chain intact, appending continues.
- Idempotent: the same event_id with the same content appends
  nothing (RATTER idempotency); with different content it conflicts.
"""
import json

import pytest

from scribe.ratter_adapter import GENESIS, RatterLog, verify_file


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
    envelope = json.loads(lines[0])
    assert envelope["schema_version"] == "1.0.0"
    assert envelope["event_id"] == "evt-1"
    assert envelope["event_type"] == "scribe.chat.observed"
    assert envelope["context"]["sequence_number"] == 1
    assert envelope["payload"]["text"] == "Meet Tuesday at 3?"
    assert envelope["integrity"]["previous_chain_hash"] == GENESIS
    assert envelope["integrity"]["chain_hash"]
    assert (
        envelope["integrity"]["chain_hash"]
        != envelope["integrity"]["previous_chain_hash"]
    )


def test_tamper_a_record_verification_fails(tmp_path):
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    # Tamper: rewrite the first line's payload text, keep everything else.
    lines = path.read_text().splitlines()
    first = json.loads(lines[0])
    first["payload"]["text"] = "Meet Tuesday at 3? (edited after the fact)"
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


def test_duplicate_event_id_appends_nothing(tmp_path):
    """RATTER idempotency: same event_id + same content is a duplicate."""
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    first = log.append(_obs(1))
    again = log.append(_obs(1))
    assert again.seq == first.seq
    assert again.hash == first.hash
    assert len(path.read_text().strip().splitlines()) == 1
    ok, _ = log.verify()
    assert ok


def test_conflicting_event_id_raises(tmp_path):
    """Same event_id with different content is a RATTER conflict."""
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    with pytest.raises(ValueError, match="conflict"):
        log.append(_obs(1, "Different text, same event_id."))
    assert len(path.read_text().strip().splitlines()) == 1


def test_read_all_returns_recorded_events(tmp_path):
    path = tmp_path / "ratter.jsonl"
    log = RatterLog(path)
    log.append(_obs(1))
    log.append(_obs(2, "Yes — see you there."))
    entries = log.read_all()
    assert [e.seq for e in entries] == [1, 2]
    assert [e.text for e in entries] == [
        "Meet Tuesday at 3?",
        "Yes — see you there.",
    ]
    # Flat dicts, for the Curator consumer path.
    assert entries[0].to_dict()["event_id"] == "evt-1"
    assert entries[1].to_dict()["seq"] == 2
