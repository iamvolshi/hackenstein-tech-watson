"""Snapshot parsers — the manual fallback, on fictional exports."""
from pathlib import Path

from scribe.snapshot import parse_linkedin_export, parse_whatsapp_export

ROOT = Path(__file__).resolve().parent.parent


def test_whatsapp_fixture_parses():
    text = (ROOT / "fixtures" / "sample-whatsapp.txt").read_text()
    result = parse_whatsapp_export(text, "sample-whatsapp")
    assert len(result["messages"]) == 5
    assert result["skipped"] == 0
    first = result["messages"][0]
    assert first["sender"] == "Mara"
    assert first["text"] == "Hi Theo — are we still on for coffee tomorrow?"
    assert first["when"].startswith("2026-11-05T14:02")
    # The continuation line belongs to the previous message.
    continued = result["messages"][2]
    assert continued["text"].startswith("Perfect. I'll bring the slides")
    assert "no timestamp of its own" in continued["text"]


def test_whatsapp_system_lines_are_skipped_not_invented():
    text = "05/11/2026, 14:00 - Messages are end-to-end encrypted.\n05/11/2026, 14:01 - Mara: Hello\n"
    result = parse_whatsapp_export(text, "x")
    assert len(result["messages"]) == 1
    assert result["skipped"] == 1


def test_linkedin_fixture_parses():
    text = (ROOT / "fixtures" / "sample-linkedin.csv").read_text()
    result = parse_linkedin_export(text, "sample-linkedin")
    assert len(result["messages"]) == 4
    assert result["skipped"] == 0
    assert result["messages"][1]["sender"] == "Theo"
    assert result["messages"][1]["text"] == "Yes! Meet Tuesday at 3 at the Harbour Café?"
    assert result["messages"][1]["when"].startswith("2026-11-05T14:03")


def test_linkedin_rows_without_content_are_skipped():
    text = "Date,From,To,Content\n2026-11-05 14:02:00,Mara,Theo,\n2026-11-05 14:03:00,Theo,Mara,Hello\n"
    result = parse_linkedin_export(text, "x")
    assert len(result["messages"]) == 1
    assert result["skipped"] == 1
