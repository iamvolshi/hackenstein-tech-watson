"""Curator import from RATTER: dedupes, and never rewrites.

The contract with the Curator copy (curator/record/entry.js,
curator/record/store.js): append-only JSONL, {seq, when, label,
what}, labels fact|judgment|question|delivery. Filing the same
RATTER log twice appends nothing the second time, and the lines
already on disk are byte-identical afterwards.
"""
from scribe.curator_file import CuratorFile, file_ratter_log, hash_text
from scribe.derive import derive


def _ratter_entries():
    return [
        {"seq": 1, "when": "2026-11-05T14:03:00Z", "event_id": "e1",
         "source": "demo", "endpoint": "Harbour Café", "sender": "Mara",
         "text": "Meet Tuesday at 3 at the Harbour Café?",
         "kind": "message", "observer": "extension"},
        {"seq": 2, "when": "2026-11-05T14:04:00Z", "event_id": "e2",
         "source": "demo", "endpoint": "Harbour Café", "sender": "Mara",
         "text": "I'll bring the slides for the reading group.",
         "kind": "message", "observer": "extension"},
    ]


def test_filing_writes_curator_format(tmp_path):
    path = tmp_path / "k-record.jsonl"
    result = file_ratter_log(_ratter_entries(), path, derive_fn=derive)
    assert result["appended"] == 2
    assert result["skipped"] == 0
    entries = CuratorFile(path).read_all()
    facts = [e for e in entries if e["label"] == "fact"]
    assert len(facts) == 2
    assert facts[0]["seq"] == 1
    assert facts[0]["what"]["kind"] == "scribe-observation"
    assert facts[0]["what"]["text"] == "Meet Tuesday at 3 at the Harbour Café?"
    assert facts[0]["what"]["hash"] == hash_text(facts[0]["what"]["text"])
    assert facts[0]["what"]["ratter_seq"] == 1
    assert facts[0]["what"]["prompt"] == facts[0]["what"]["text"]
    # Derived readings are judgments, never facts.
    judgments = [e for e in entries if e["label"] == "judgment"]
    assert judgments, "expected derived judgments for appointment + commitment"
    assert all(j["what"]["kind"] == "scribe-derived" for j in judgments)
    assert result["judgments"] == len(judgments)


def test_refiling_dedupes_and_never_rewrites(tmp_path):
    path = tmp_path / "k-record.jsonl"
    file_ratter_log(_ratter_entries(), path, derive_fn=derive)
    before = path.read_bytes()
    result = file_ratter_log(_ratter_entries(), path, derive_fn=derive)
    assert result["appended"] == 0
    assert result["skipped"] == 2
    assert path.read_bytes() == before, "re-filing must not touch existing lines"


def test_malformed_entry_is_refused(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    import pytest
    with pytest.raises(ValueError, match="malformed entry"):
        store.append("not-a-date", "fact", {"text": "x"})
    with pytest.raises(ValueError, match="malformed entry"):
        store.append("2026-11-05T14:03:00Z", "guess", {"text": "x"})
    assert store.read_all() == []
