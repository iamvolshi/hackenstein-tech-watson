"""Tests for claim status transition rules (OCME-008 §State Transitions)."""

from __future__ import annotations

import pytest

from erie.claims.models import ClaimStatus
from erie.claims.transitions import (
    VALID_TRANSITIONS,
    TransitionError,
    can_transition,
    check_transition,
)

ALL_STATUSES: tuple[ClaimStatus, ...] = tuple(ClaimStatus)


class TestValidTransitions:
    def test_unknown_can_become_anything(self) -> None:
        for s in ALL_STATUSES:
            assert can_transition(ClaimStatus.UNKNOWN, s) is True

    def test_positive_states_strengthen_forward(self) -> None:
        order = [
            ClaimStatus.POSSIBLE,
            ClaimStatus.LIKELY,
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
        ]
        for i, current in enumerate(order):
            for stronger in order[i + 1 :]:
                assert can_transition(current, stronger) is True

    def test_positive_states_can_become_negative(self) -> None:
        for s in (
            ClaimStatus.POSSIBLE,
            ClaimStatus.LIKELY,
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
        ):
            assert can_transition(s, ClaimStatus.DISPUTED) is True
            assert can_transition(s, ClaimStatus.CONTRADICTED) is True

    @pytest.mark.parametrize("status", ALL_STATUSES)
    def test_self_transition_allowed(self, status: ClaimStatus) -> None:
        assert can_transition(status, status) is True


class TestIllegalTransitions:
    @pytest.mark.parametrize(
        "current,forbidden",
        [
            (ClaimStatus.SUPPORTED, ClaimStatus.POSSIBLE),
            (ClaimStatus.LIKELY, ClaimStatus.POSSIBLE),
            (ClaimStatus.CONFIRMED, ClaimStatus.SUPPORTED),
            (ClaimStatus.CONFIRMED, ClaimStatus.LIKELY),
            (ClaimStatus.CONFIRMED, ClaimStatus.POSSIBLE),
            (ClaimStatus.SUPPORTED, ClaimStatus.LIKELY),
            (ClaimStatus.LIKELY, ClaimStatus.POSSIBLE),
            (ClaimStatus.DISPUTED, ClaimStatus.POSSIBLE),
            (ClaimStatus.DISPUTED, ClaimStatus.CONFIRMED),
            (ClaimStatus.DISPUTED, ClaimStatus.SUPPORTED),
            (ClaimStatus.CONTRADICTED, ClaimStatus.POSSIBLE),
            (ClaimStatus.CONTRADICTED, ClaimStatus.CONFIRMED),
            (ClaimStatus.CONTRADICTED, ClaimStatus.DISPUTED),
        ],
    )
    def test_regression_blocked(
        self, current: ClaimStatus, forbidden: ClaimStatus
    ) -> None:
        assert can_transition(current, forbidden) is False

    def test_no_backward_regression_to_positive(self) -> None:
        for neg in (ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED):
            for pos in (
                ClaimStatus.POSSIBLE,
                ClaimStatus.LIKELY,
                ClaimStatus.SUPPORTED,
                ClaimStatus.CONFIRMED,
            ):
                assert can_transition(neg, pos) is False


class TestCheckTransition:
    def test_allowed_returns_result(self) -> None:
        result = check_transition(ClaimStatus.POSSIBLE, ClaimStatus.SUPPORTED)
        assert result.allowed is True

    def test_disallowed_raises(self) -> None:
        with pytest.raises(TransitionError):
            check_transition(ClaimStatus.SUPPORTED, ClaimStatus.POSSIBLE)


class TestTransitionMatrixCompleteness:
    def test_every_status_has_an_entry(self) -> None:
        assert set(VALID_TRANSITIONS) == set(ClaimStatus)

    @pytest.mark.parametrize("status", ALL_STATUSES)
    def test_self_always_reachable(self, status: ClaimStatus) -> None:
        assert status in VALID_TRANSITIONS[status]


def test_raw_status_strings_are_not_valid_transitions() -> None:
    assert can_transition("possible", "supported") is False  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="ClaimStatus"):
        check_transition("possible", "supported")  # type: ignore[arg-type]
