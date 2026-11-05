"""Focused regression for the real-provider boundary (OCME 003).

Proves ERIE's verified cognition path over one real external retrieval
provider (``examples/wikipedia_provider.py``, Wikipedia's public MediaWiki
API) with the provider's HTTP transport stubbed, so the suite never needs
network access or credentials:

A. external source contains sufficient evidence -> supported answer with
   real provider provenance
B. external source has no relevant evidence -> cannot-answer preserving
   the unresolved gap
C. provider fails -> ERIE records FAILED retrieval steps, never
   manufactures support, and the failure stays distinguishable from
   honest "evidence says no"

One live end-to-end execution is available behind ``ERIE_LIVE_PROVIDERS``
(not part of the ordinary suite run).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from erie.adapters import MemoryEvidenceStore
from erie.target.retrieval import RetrievalError
from examples.erie_consumer import ERIEAnswerEngine
from examples.wikipedia_provider import (
    WikipediaRetrievalAdapter,
    build_query,
)

PROVIDER = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "wikipedia_provider.py"
)
FIXED_CLOCK = datetime(2026, 9, 22, 12, 0, 0, tzinfo=UTC)


def _wiki_response(pages: list[tuple[str, str]]) -> dict[str, Any]:
    """A canned MediaWiki generator=search + prop=extracts response."""
    return {
        "batchcomplete": "",
        "query": {
            "pages": {
                str(position): {
                    "pageid": position,
                    "ns": 0,
                    "title": title,
                    "index": position,
                    "extract": extract,
                }
                for position, (title, extract) in enumerate(pages, start=1)
            }
        },
    }


def _provider_engine(
    transport: Any,
) -> ERIEAnswerEngine:
    adapter = WikipediaRetrievalAdapter(
        transport=transport,
        clock=lambda: FIXED_CLOCK,
    )
    return ERIEAnswerEngine(
        store=MemoryEvidenceStore(),
        retrieval_adapter=adapter,
    )


# --- A: sufficient evidence from the external source -----------------------


def test_provider_sufficient_evidence_yields_supported_answer() -> None:
    engine = _provider_engine(
        lambda url: _wiki_response(
            [
                (
                    "Moby-Dick",
                    "Herman Melville wrote Moby-Dick, published in 1851.",
                )
            ]
        )
    )

    answer = engine.ask("Who wrote the novel Moby-Dick?")

    assert answer.state == "answered"
    assert answer.readiness == "ready"
    assert answer.source_references == ("wikipedia",)
    assert answer.evidence_ids == (
        "wikipedia|wiki/Moby-Dick|2026-09-22T12:00:00+00:00",
    )
    assert answer.docket_id.startswith("docket_")
    assert answer.answer_id.startswith("rans_")
    assert answer.trace_id.startswith("atexp_")
    assert answer.unresolved_gaps == ()
    assert answer.provider_failures == ()
    assert "Melville" in answer.text or "Sufficient" in answer.text


# --- B: external source has no relevant evidence ---------------------------


def test_provider_no_results_preserves_the_gap() -> None:
    engine = _provider_engine(lambda url: {"query": {"pages": []}})

    answer = engine.ask("What was the outcome of the 2097 Mars sovereignty referendum?")

    assert answer.state == "cannot_answer"
    assert answer.readiness == "blocked_insufficient_evidence"
    assert answer.evidence_ids == ()
    assert answer.source_references == ()
    assert answer.unresolved_gaps, "gap must be preserved, not dropped"
    assert all(gap.startswith("criterion_") for gap in answer.unresolved_gaps)
    # No provider trouble — the source simply knows nothing.
    assert answer.provider_failures == ()


# --- C: provider failure is not "evidence says no" -------------------------


def test_provider_failure_is_distinguishable_from_no_evidence() -> None:
    def broken_transport(url: str) -> dict[str, Any]:
        raise urllib.error.URLError("connection refused")

    engine = _provider_engine(broken_transport)

    answer = engine.ask("Who wrote the novel Moby-Dick?")

    # ERIE's semantics: no candidates -> cannot-answer. No manufactured support.
    assert answer.state == "cannot_answer"
    assert answer.evidence_ids == ()
    assert answer.unresolved_gaps, "gap must be preserved, not dropped"
    # ...but the failure is visible and distinct from outcome B.
    assert answer.provider_failures, "FAILED steps must surface"
    assert all("wikipedia" in failure for failure in answer.provider_failures)


def test_provider_api_error_is_a_failure_not_empty_evidence() -> None:
    def error_transport(url: str) -> dict[str, Any]:
        return {"error": {"code": "gsrsearch", "info": "bad search term"}}

    engine = _provider_engine(error_transport)

    answer = engine.ask("Who wrote the novel Moby-Dick?")

    assert answer.state == "cannot_answer"
    assert answer.evidence_ids == ()
    assert answer.provider_failures, "API errors must not masquerade as no hits"
    assert all("API error" in failure for failure in answer.provider_failures)


# --- Adapter units ---------------------------------------------------------


def test_adapter_builds_ranked_candidates_and_carries_evidence() -> None:
    captured: dict[str, str] = {}

    def transport(url: str) -> dict[str, Any]:
        captured["url"] = url
        return _wiki_response(
            [
                (
                    "Moby-Dick",
                    "Herman Melville wrote Moby-Dick, published in 1851.",
                ),
                (
                    "Herman Melville",
                    "Herman Melville wrote Moby-Dick; he was an American writer.",
                ),
            ]
        )

    adapter = WikipediaRetrievalAdapter(
        transport=transport,
        clock=lambda: FIXED_CLOCK,
    )

    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(create_intent("Who wrote Moby-Dick?"), ("Who wrote Moby-Dick?",))
    plan = plan_retrieval(target)
    candidates = adapter.retrieve(plan.steps[0])

    assert "gsrsearch=" in captured["url"]
    assert "en.wikipedia.org" in captured["url"]
    assert [c.content_reference for c in candidates] == [
        "wikipedia|wiki/Moby-Dick|2026-09-22T12:00:00+00:00",
        "wikipedia|wiki/Herman Melville|2026-09-22T12:00:00+00:00",
    ]
    assert all(c.source_reference == "wikipedia" for c in candidates)
    assert all(c.provenance == "wikipedia_api" for c in candidates)
    assert candidates[0].metadata["evidence"].content == (
        "Herman Melville wrote Moby-Dick, published in 1851."
    )
    # Candidates are distinct: ids and references match 1:1.
    ids = [c.candidate_id for c in candidates]
    assert len(set(ids)) == len(ids)
    assert all(cid.startswith("rcand_") for cid in ids)


def test_adapter_skips_pages_without_extract() -> None:
    def transport(url: str) -> dict[str, Any]:
        return {
            "query": {
                "pages": {
                    "1": {"title": "Empty", "index": 1, "extract": ""},
                    "2": {
                        "title": "Full",
                        "index": 2,
                        "extract": "Herman Melville wrote Moby-Dick; he wrote it in 1851.",
                    },
                }
            }
        }

    adapter = WikipediaRetrievalAdapter(
        transport=transport,
        clock=lambda: FIXED_CLOCK,
    )

    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(create_intent("Who wrote Moby-Dick?"), ("Who wrote Moby-Dick?",))
    plan = plan_retrieval(target)
    candidates = adapter.retrieve(plan.steps[0])

    assert [c.content_reference.split("|")[1] for c in candidates] == ["wiki/Full"]


def test_adapter_malformed_payload_raises_retrieval_error() -> None:
    def transport(url: str) -> Any:
        return ["not", "an", "object"]

    adapter = WikipediaRetrievalAdapter(transport=transport, clock=lambda: FIXED_CLOCK)

    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(create_intent("Who wrote Moby-Dick?"), ("Who wrote Moby-Dick?",))
    plan = plan_retrieval(target)

    with pytest.raises(RetrievalError):
        adapter.retrieve(plan.steps[0])


def test_build_query_drops_generic_terms() -> None:
    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(
        create_intent("Who was the president of France in 1958?"),
        ("Who was the president of France in 1958?",),
    )
    plan = plan_retrieval(target)

    query = build_query(plan.steps[0])
    lowered = query.lower()
    assert "the" not in lowered.split()
    assert "who" not in lowered.split()
    assert "president" in lowered and "france" in lowered


# --- CLI: provider failure through the real process boundary (offline) -----


def test_cli_provider_failure_reports_failures_without_network() -> None:
    # Port 1 on localhost refuses connections immediately — no network needed.
    result = subprocess.run(
        [
            sys.executable,
            str(PROVIDER),
            "ask",
            "--api-url",
            "https://127.0.0.1:1/w/api.php",
            "Who wrote the novel Moby-Dick?",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    answer = json.loads(result.stdout)
    assert answer["state"] == "cannot_answer"
    assert answer["evidence_ids"] == []
    assert answer["provider_failures"], (
        "CLI must surface provider failure, not 'no evidence'"
    )


def test_adapter_rejects_irrelevant_search_hits() -> None:
    """Live-run lesson: MediaWiki search matches ANY term.

    Unrelated articles returned by a loose search must never become ERIE
    evidence — the provider filters them out and ERIE honestly cannot-answer
    with the gap preserved and no provider failure claimed.
    """

    def transport(url: str) -> dict[str, Any]:
        return _wiki_response(
            [
                (
                    "Democracy",
                    "Democracy is a system of government in which the people hold power.",
                ),
                ("Mars", "Mars is the fourth planet from the Sun."),
                (
                    "Sovereignty",
                    "Sovereignty is the full right and power of a governing body over itself.",
                ),
            ]
        )

    engine = _provider_engine(transport)

    answer = engine.ask(
        "What was the final score of the 2097 Mars sovereignty referendum?"
    )

    assert answer.state == "cannot_answer"
    assert answer.evidence_ids == ()
    # The provider worked — the source simply has nothing relevant to offer.
    assert answer.provider_failures == ()
    assert answer.unresolved_gaps, "gap must be preserved, not dropped"


# --- Live acceptance (not part of the ordinary suite) ----------------------


@pytest.mark.skipif(
    not os.environ.get("ERIE_LIVE_PROVIDERS"),
    reason="live Wikipedia execution gated behind ERIE_LIVE_PROVIDERS",
)
def test_live_wikipedia_end_to_end() -> None:
    """Acceptance evidence: the real public API, the real cognition path."""
    engine = ERIEAnswerEngine(retrieval_adapter=WikipediaRetrievalAdapter())

    answer = engine.ask("Who wrote the novel Moby-Dick?")

    # Either outcome is a truthful ERIE result; neither may be a failure mask.
    assert answer.state in {"answered", "cannot_answer"}
    if answer.state == "answered":
        assert answer.source_references == ("wikipedia",)
        assert answer.docket_id.startswith("docket_")
        assert answer.provider_failures == ()


def test_adapter_rejects_malformed_page_records() -> None:
    adapter = WikipediaRetrievalAdapter(
        transport=lambda url: {"query": {"pages": [None]}},
        clock=lambda: FIXED_CLOCK,
    )

    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(
        create_intent("Who wrote Moby-Dick?"),
        ("Who wrote Moby-Dick?",),
    )
    plan = plan_retrieval(target)

    with pytest.raises(RetrievalError, match="malformed page"):
        adapter.retrieve(plan.steps[0])


def test_adapter_preserves_existing_api_url_query_parameters() -> None:
    captured: dict[str, str] = {}

    def transport(url: str) -> dict[str, Any]:
        captured["url"] = url
        return {"query": {"pages": []}}

    adapter = WikipediaRetrievalAdapter(
        transport=transport,
        clock=lambda: FIXED_CLOCK,
        api_url="https://example.test/w/api.php?origin=*",
    )

    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(
        create_intent("Who wrote Moby-Dick?"),
        ("Who wrote Moby-Dick?",),
    )
    plan = plan_retrieval(target)
    adapter.retrieve(plan.steps[0])

    from urllib.parse import parse_qs, urlsplit

    query = parse_qs(urlsplit(captured["url"]).query)
    assert query["origin"] == ["*"]
    assert query["action"] == ["query"]
    assert query["format"] == ["json"]


def test_relevance_filter_requires_whole_terms() -> None:
    from examples.wikipedia_provider import _filter_relevant

    assert _filter_relevant(
        [("Unrelated", "Warning: this article discusses unrelated material.")],
        ("art", "war"),
    ) == []
    assert _filter_relevant(
        [("Relevant", "The art of war shaped the field.")],
        ("art", "war"),
    ) == [("Relevant", "The art of war shaped the field.")]
