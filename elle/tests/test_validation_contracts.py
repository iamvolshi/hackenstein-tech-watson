"""Pin the validation contracts introduced by the _internal helper consolidation.

Each test locks an explicit decision so future refactors cannot silently
shift exception types, messages, or edge-case acceptance.
"""

from __future__ import annotations

import pytest

from elle._internal import _require_unit_interval
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.concern import Concern
from elle.domain.observation import ObservationLog
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope


@pytest.fixture()
def scope() -> RuleScope:
    return RuleScope.project("project-test")


def test_unit_interval_standalone_rejects_non_finite_and_non_numbers() -> None:
    for bad in (float("nan"), float("inf"), "0.5", True, None, 2.0, -0.1):
        with pytest.raises(ValueError, match="must be"):
            _require_unit_interval(bad, "must be in interval")
    _require_unit_interval(0.0, "must be in interval")
    _require_unit_interval(0.5, "must be in interval")
    _require_unit_interval(1, "must be in interval")


def test_rule_confidence_rejects_bool_nan_and_out_of_range(scope: RuleScope) -> None:
    for bad in (True, float("nan"), 2.0, -0.5, "high"):
        with pytest.raises(ValueError):
            Rule(rule_id="r", directive="d", confidence=bad, scope=scope)  # type: ignore[arg-type]


def test_observation_log_rejects_bare_string_loudly() -> None:
    # Explicit decision: a bare string must fail with the sequence message,
    # never explode into characters via tuple("abc").
    with pytest.raises(TypeError, match="not a single string"):
        ObservationLog(entries="abc")  # type: ignore[arg-type]


def test_assessment_metadata_mapping_is_enforced() -> None:
    with pytest.raises(TypeError, match="metadata must be a mapping"):
        Assessment(
            assessment_id="a",
            concern_id="c",
            procedure_id="p",
            verdict=AssessmentVerdict.SATISFIED,
            rationale="r",
            confidence=0.5,
            metadata="nope",  # type: ignore[arg-type]
        )


def test_factory_ids_reject_empty_and_non_string_but_accept_whitespace() -> None:
    # Explicit decision, preserved from the pre-helper behavior: empty and
    # non-string IDs fail at the factory with the factory message, while
    # whitespace-only IDs pass the factory and are left to the caller.
    # If this should tighten to non-blank, change this test first.
    with pytest.raises(ValueError, match="non-empty when provided"):
        Bill.create(title="t", proposition="p", scope=RuleScope.project("s"), bill_id="")
    with pytest.raises(ValueError, match="non-empty when provided"):
        Bill.create(title="t", proposition="p", scope=RuleScope.project("s"), bill_id=123)  # type: ignore[arg-type]
    bill = Bill.create(title="t", proposition="p", scope=RuleScope.project("s"), bill_id="   ")
    assert bill.bill_id == "   "

    with pytest.raises(ValueError, match="non-empty when provided"):
        Rule.create(directive="d", scope=RuleScope.project("s"), rule_id="")
    with pytest.raises(ValueError, match="non-empty when provided"):
        Concern.create(name="n", dimension="d", description="desc", concern_id=123)  # type: ignore[arg-type]
