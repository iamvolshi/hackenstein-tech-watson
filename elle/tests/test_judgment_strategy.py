"""Regression guards for the extracted judgment-ladder policy.

These tests pin the keyword ladder that governs cognitive judgment:
REJECTED discards and is checked first (an ambivalent response quoting both
keywords can never form a Rule), CONCLUDED resolves + authorizes rule
formation, anything else maintains GRAY observation.
"""

from __future__ import annotations

import pytest

from elle.domain.gossip import GossipState
from elle.interfaces.cognitive import CognitiveResponse
from elle.learning.judgment_strategy import JudgmentAction, JudgmentStrategy


def _response(content: str) -> CognitiveResponse:
    return CognitiveResponse(content=content, finish_reason="stop")


@pytest.mark.parametrize(
    ("content", "state", "action", "form_rule"),
    [
        ("CONCLUDED: verified", GossipState.RESOLVED, "CONCLUDED", True),
        ("concluded later", GossipState.RESOLVED, "CONCLUDED", True),
        ("REJECTED: thesis dismissed", GossipState.DISCARDED, "REJECTED", False),
        ("maybe REJECTED or not", GossipState.DISCARDED, "REJECTED", False),
        (
            "CONCLUDED but explicitly REJECTED",
            GossipState.DISCARDED,
            "REJECTED",
            False,
        ),
        ("GRAY: remain under observation", GossipState.GRAY, "GRAY_MAINTAINED", False),
        (
            "UNCERTAIN: Insufficient evidence to transition.",
            GossipState.GRAY,
            "GRAY_MAINTAINED",
            False,
        ),
        ("", GossipState.GRAY, "GRAY_MAINTAINED", False),
    ],
)
def test_strategy_keyword_mappings(
    content: str, state: GossipState, action: str, form_rule: bool
) -> None:
    judgment = JudgmentStrategy().judge(_response(content))
    assert (judgment.state, judgment.action, judgment.form_rule) == (state, action, form_rule)


def test_strategy_substring_and_case_insensitivity_match_history() -> None:
    """The historical ladder uppercases and substring-matches; neither beyond."""
    strategy = JudgmentStrategy()
    assert strategy.judge(_response("  concluded carefully  ")).state is GossipState.RESOLVED
    assert strategy.judge(_response("Rejected outright")).state is GossipState.DISCARDED
    # Rejection must win when a response both quotes a conclusion and rejects it.
    both = strategy.judge(_response("REJECTED then CONCLUDED"))
    assert both.state is GossipState.DISCARDED
    assert both.form_rule is False


def test_judgment_action_defaults_rule_formation_off() -> None:
    judgment = JudgmentAction(state=GossipState.GRAY, action="GRAY_MAINTAINED")
    assert judgment.form_rule is False
    assert "form_rule=False" in repr(judgment)


def test_strategy_vocabulary_matches_rendered_prompt_contract() -> None:
    """The vocabulary string is the byte-identical historical prompt fragment."""
    expected = (
        "CONCLUDED (form definitive rule), REJECTED (thesis dismissed), "
        "or GRAY (remain under developmental observation)."
    )
    assert JudgmentStrategy().judgment_vocabulary() == expected
