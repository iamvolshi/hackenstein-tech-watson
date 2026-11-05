"""Focused regression for the external engine boundary (OCME 001).

Proves the reference external consumer (``examples/erie_consumer.py``) drives
ERIE's complete public path as a genuinely external process — submitted via
CLI, answered via JSON — for both required cases:

1. sufficient evidence   -> supported result with provenance identity
2. insufficient evidence -> explicit cannot-answer preserving the gap

And that the consumer's presentation comes from the application result surface
(OCME 005): the evidence it prints is the candidate the engine returned, excerpt
and provenance included, with no retrieval step or candidate list walked.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "erie_consumer.py"


def _run(*args: str) -> dict[str, object]:
    result = subprocess.run(
        [sys.executable, str(EXAMPLE), *args],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


EVIDENCE = [
    {
        "source_id": "acme-interview",
        "location": "transcript/42",
        "content": "Acme signed the contract on June 4.",
        "acquired_at": "2026-01-01T12:00:00",
        "asserts": "Acme signed the contract on June 4.",
    },
    {
        "source_id": "news-archive",
        "location": "clipping/17",
        "content": "Unrelated note about weather patterns.",
        "acquired_at": "2026-01-03T09:00:00",
    },
]


def test_sufficient_evidence_yields_supported_result(tmp_path) -> None:
    store = tmp_path / "store.json"
    store.write_text(json.dumps(EVIDENCE), encoding="utf-8")

    answer = _run("ask", "--store", str(store), "Who signed the contract")

    assert answer["state"] == "answered"
    assert answer["readiness"] == "ready"
    assert answer["source_references"] == ["acme-interview"]
    assert answer["evidence_ids"] == [
        "acme-interview|transcript/42|2026-01-01T12:00:00",
    ]
    assert answer["docket_id"].startswith("docket_")
    assert answer["answer_id"].startswith("rans_")
    assert answer["trace_id"].startswith("atexp_")
    assert answer["unresolved_gaps"] == []


def test_insufficient_evidence_preserves_the_gap(tmp_path) -> None:
    store = tmp_path / "store.json"
    store.write_text(json.dumps(EVIDENCE), encoding="utf-8")

    answer = _run("ask", "--store", str(store), "Who authored the memo")

    assert answer["state"] == "cannot_answer"
    assert answer["readiness"] == "blocked_insufficient_evidence"
    assert answer["evidence_ids"] == []
    assert answer["source_references"] == []
    assert answer["docket_id"].startswith("docket_")
    assert answer["unresolved_gaps"], "gap must be preserved, not dropped"
    assert all(gap.startswith("criterion_") for gap in answer["unresolved_gaps"])
    # A refusal reports no support — the CLI simply has nothing to show.
    assert answer["evidence"] == []
    assert answer["retrieved_evidence"] == []


def test_result_presentation_comes_from_the_result_surface(tmp_path) -> None:
    """The consumer prints evidence only the result surface can hand it.

    The excerpt and provenance below live on the retrieved candidate; the
    consumer walks no retrieval step, candidate list, or provider metadata
    convention to obtain them.
    """
    store = tmp_path / "store.json"
    store.write_text(json.dumps(EVIDENCE), encoding="utf-8")

    answer = _run("ask", "--store", str(store), "Who signed the contract")

    (evidence,) = answer["evidence"]
    assert evidence["source_reference"] == "acme-interview"
    assert evidence["content_reference"] == "acme-interview|transcript/42|2026-01-01T12:00:00"
    assert evidence["excerpt"] == "Acme signed the contract on June 4."
    assert evidence["provenance"] == "evidence_store"
    # The supported answer's evidence is exactly what retrieval returned here.
    assert answer["retrieved_evidence"] == answer["evidence"]
