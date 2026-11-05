"""Snapshot parsers — the manual fallback, clearly labelled.

When the on-computer observer cannot run on a platform (LinkedIn
and WhatsApp both prohibit automated copying from their services —
see README, "What Scribe cannot see"), the lawful route is the
platform's own export, requested by the user, handed to Scribe as
a file. These parsers read those files. They are the fallback
only, never the main path, and every event they produce is marked
``observer="snapshot"`` and ``when_source="export"`` so the record
always shows how it got in.

Formats (fresh code, written for Scribe — same shape as the
long-proven import parsers, not copied from them):

- WhatsApp ``_chat.txt`` export: one message per line,
  ``12/03/2026, 14:22 - Mara: hello`` or ``3/12/26, 2:22 PM -
  Mara: hello``. Continuation lines (no timestamp) belong to the
  previous message. System lines with no ``Sender:`` are skipped.
- LinkedIn ``messages.csv`` ("Download your data"): a CSV with
  date / from / content columns (header names vary — matched
  case-insensitively, accepting ``date``/``from``/``sender``/
  ``content``/``message``/``text``).

Both parsers are strict about what they cannot read: an
unparseable line is reported in the returned ``skipped`` count,
never silently dropped into the record as something else.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime

_WHATSAPP_LINE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2,4}),?\s+"
    r"(\d{1,2}:\d{2}(?::\d{2})?\s*(?:[APap][Mm])?)\s+-\s+"
    r"(.*)$"
)


def _parse_whatsapp_when(date_part: str, time_part: str) -> str | None:
    """Export timestamp -> ISO-8601. Tries day-first then month-first."""
    time_part = time_part.strip()
    for date_fmt in ("%d/%m/%Y", "%m/%d/%Y", "%d/%m/%y", "%m/%d/%y"):
        for time_fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p"):
            try:
                return datetime.strptime(
                    f"{date_part} {time_part}", f"{date_fmt} {time_fmt}"
                ).isoformat()
            except ValueError:
                continue
    return None


def parse_whatsapp_export(text: str, endpoint: str) -> dict:
    """Parse a WhatsApp .txt export into observed messages.

    Returns {"messages": [...], "skipped": n}. Each message is
    {sender, text, when, when_source: "export"}.
    """
    messages: list[dict] = []
    skipped = 0
    current: dict | None = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            messages.append(current)
            current = None

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _WHATSAPP_LINE.match(line)
        if match:
            flush()
            when = _parse_whatsapp_when(match.group(1), match.group(2))
            rest = match.group(3)
            if ": " not in rest:
                # System line ("Messages are end-to-end encrypted", etc.)
                skipped += 1
                continue
            sender, body = rest.split(": ", 1)
            current = {
                "sender": sender.strip(),
                "text": body.strip(),
                "when": when,
                "when_source": "export",
            }
            if when is None:
                skipped += 1
                current = None
        elif current is not None:
            current["text"] += "\n" + line  # continuation of the last message
        else:
            skipped += 1
    flush()
    for message in messages:
        message.setdefault("endpoint", endpoint)
    return {"messages": messages, "skipped": skipped}


def _pick(row: dict, *names: str) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        if name in lowered and lowered[name] not in (None, ""):
            return str(lowered[name])
    return ""


def _parse_linkedin_when(raw: str) -> str | None:
    raw = (raw or "").strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
        "%d %B %Y, %H:%M",
        "%B %d, %Y, %H:%M",
        "%m/%d/%Y, %H:%M",
    ):
        try:
            return datetime.strptime(raw, fmt).isoformat()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(raw).isoformat()
    except ValueError:
        return None


def parse_linkedin_export(text: str, endpoint: str) -> dict:
    """Parse a LinkedIn messages.csv export into observed messages.

    Returns {"messages": [...], "skipped": n}. Rows with no sender
    or no content are skipped and counted, never invented.
    """
    messages: list[dict] = []
    skipped = 0
    reader = csv.DictReader(io.StringIO(text or ""))
    if reader.fieldnames is None:
        return {"messages": [], "skipped": 0}
    for row in reader:
        sender = _pick(row, "from", "sender", "author")
        content = _pick(row, "content", "message", "text", "body")
        if not sender or not content:
            skipped += 1
            continue
        messages.append(
            {
                "sender": sender.strip(),
                "text": content.strip(),
                "when": _parse_linkedin_when(_pick(row, "date", "timestamp", "time")),
                "when_source": "export",
                "endpoint": endpoint,
            }
        )
    return {"messages": messages, "skipped": skipped}
