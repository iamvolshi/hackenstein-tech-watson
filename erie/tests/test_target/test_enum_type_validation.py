"""Constructor regressions for strict StrEnum field types on Python 3.12."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from erie.target.models import (
    ActiveTarget,
    CriterionEvaluation,
    Intent,
    PiggybackSeed,
    SatisfactionCriterion,
    ScratchEntryKind,
    ScratchPadEntry,
)


def _intent() -> Intent:
    return Intent("intent_test", "test intent")


def _criterion(**overrides: object) -> SatisfactionCriterion:
    values: dict[str, object] = {
        "criterion_id": "criterion_test",
        "target_id": "target_test",
        "description": "test criterion",
    }
    values.update(overrides)
    return SatisfactionCriterion(**values)  # type: ignore[arg-type]


def _active_target(**overrides: object) -> ActiveTarget:
    values: dict[str, object] = {
        "target_id": "target_test",
        "intent": _intent(),
        "criteria": (_criterion(),),
    }
    values.update(overrides)
    return ActiveTarget(**values)  # type: ignore[arg-type]


def _piggyback_seed(**overrides: object) -> PiggybackSeed:
    values: dict[str, object] = {
        "seed_id": "seed_test",
        "target_id": "target_test",
        "intent": _intent(),
        "criteria": (_criterion(),),
    }
    values.update(overrides)
    return PiggybackSeed(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "construct",
    [
        pytest.param(
            lambda: Intent("i", "intent", kind="investigate"),
            id="intent-kind",
        ),
        pytest.param(lambda: _criterion(kind="evidence"), id="criterion-kind"),
        pytest.param(
            lambda: _criterion(evaluation_method="evidence"),
            id="evaluation-method",
        ),
        pytest.param(lambda: _criterion(provenance="user"), id="provenance"),
        pytest.param(
            lambda: CriterionEvaluation("criterion_test", "satisfied"),
            id="criterion-status",
        ),
        pytest.param(
            lambda: ScratchPadEntry("entry", "target", "observation", "note"),
            id="scratch-kind",
        ),
        pytest.param(
            lambda: ScratchPadEntry(
                "entry",
                "target",
                kind=ScratchEntryKind.OBSERVATION,
                content="note",
                status="current",
            ),
            id="scratch-status",
        ),
        pytest.param(lambda: _active_target(state="unknown"), id="target-state"),
        pytest.param(
            lambda: _active_target(lifecycle="active"),
            id="target-lifecycle",
        ),
        pytest.param(
            lambda: _active_target(next_action="wait"),
            id="target-next-action",
        ),
        pytest.param(lambda: _piggyback_seed(state="unknown"), id="seed-state"),
        pytest.param(
            lambda: _piggyback_seed(requested_operation="wait"),
            id="seed-operation",
        ),
    ],
)
def test_model_fields_require_enum_instances(
    construct: Callable[[], object],
) -> None:
    with pytest.raises(ValueError):
        construct()
