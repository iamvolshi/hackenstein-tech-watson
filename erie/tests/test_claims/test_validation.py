"""Tests for claim & relationship validation (claimEngine.js:49-61,74,199-200)."""

from __future__ import annotations

import pytest

from erie.claims.identity import claim_id as _claim_id
from erie.claims.models import (
    Claim,
    ClaimStatus,
    RelationshipType,
)
from erie.claims.validation import (
    MIN_STATEMENT_LENGTH,
    validate_claim,
    validate_relationship_type,
    validate_status_transition,
)

STATEMENT = "A validated claim statement."


def _claim(
    *,
    statement: str = STATEMENT,
    claim_id: str | None = None,
    confidence: float = 0.7,
    status: ClaimStatus = ClaimStatus.SUPPORTED,
    revision_count: int = 1,
) -> Claim:
    return Claim(
        claim_id=claim_id if claim_id is not None else _claim_id(statement),
        statement=statement,
        confidence=confidence,
        status=status,
        revision_count=revision_count,
    )


class TestValidateClaim:
    def test_valid_claim(self) -> None:
        result = validate_claim(_claim())
        assert result.valid is True
        assert result.issues == ()

    def test_none_claim(self) -> None:
        result = validate_claim(None)
        assert result.valid is False
        assert any(i.code == "missing_claim" for i in result.issues)

    def test_short_statement(self) -> None:
        short = "short"
        result = validate_claim(
            _claim(statement=short, claim_id=_claim_id(short))
        )
        assert result.valid is False
        assert any(i.code == "statement_too_short" for i in result.issues)

    def test_min_statement_length_constant(self) -> None:
        assert MIN_STATEMENT_LENGTH == 10

    def test_statement_at_boundary_is_valid(self) -> None:
        boundary = "0" * MIN_STATEMENT_LENGTH
        result = validate_claim(_claim(statement=boundary, claim_id=_claim_id(boundary)))
        assert result.valid is True

    def test_identity_mismatch(self) -> None:
        result = validate_claim(_claim(claim_id="claim_deadbeefdeadbeef"))
        assert result.valid is False
        assert any(i.code == "identity_mismatch" for i in result.issues)

    def test_confidence_out_of_range(self) -> None:
        result = validate_claim(_claim(confidence=1.5, status=ClaimStatus.CONFIRMED))
        assert result.valid is False
        assert any(i.code == "confidence_out_of_range" for i in result.issues)

    def test_status_mismatch(self) -> None:
        result = validate_claim(
            _claim(confidence=0.2, status=ClaimStatus.CONFIRMED)
        )
        assert result.valid is False
        assert any(i.code == "status_mismatch" for i in result.issues)

    def test_lifecycle_terminal_states_validate(self) -> None:
        """DISPUTED/CONTRADICTED are lifecycle-derived; they must validate."""
        for status in (ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED):
            result = validate_claim(
                _claim(confidence=0.9, status=status)
            )
            assert result.valid is True
            assert result.issues == ()

    def test_transitioned_claim_validates(self) -> None:
        from erie.claims.lifecycle import (
            make_claim,
            transition_claim_status,
        )

        claim, _ = make_claim(STATEMENT, confidence=0.9)
        for target in (ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED):
            transitioned = transition_claim_status(claim, target)
            assert validate_claim(transitioned).valid is True

    def test_invalid_revision_count(self) -> None:
        result = validate_claim(_claim(revision_count=0))
        assert result.valid is False
        assert any(i.code == "invalid_revision_count" for i in result.issues)

    def test_validation_result_is_frozen_dataclass(self) -> None:
        result = validate_claim(_claim())
        assert result.valid is True
        with pytest.raises(AttributeError):
            result.valid = False  # type: ignore[misc]


class TestValidateRelationshipType:
    @pytest.mark.parametrize(
        "value",
        [
            "supports",
            "contradicts",
            "depends_on",
            "derived_from",
            "duplicates",
            "refines",
            "supersedes",
            RelationshipType.SUPPORTS,
        ],
    )
    def test_known_relationships(self, value: str | RelationshipType) -> None:
        assert validate_relationship_type(value) is True

    @pytest.mark.parametrize("value", ["supports ", "supersedes_all", "unknown", ""])
    def test_unknown_relationships(self, value: str) -> None:
        assert validate_relationship_type(value) is False


class TestValidateStatusTransition:
    def test_valid_forward(self) -> None:
        ok, why = validate_status_transition(
            ClaimStatus.POSSIBLE, ClaimStatus.SUPPORTED
        )
        assert ok is True
        assert "possible -> supported" in why

    def test_invalid_regression(self) -> None:
        ok, why = validate_status_transition(
            ClaimStatus.CONFIRMED, ClaimStatus.POSSIBLE
        )
        assert ok is False
        assert "possible" in why.lower()


def test_nan_confidence_is_invalid() -> None:
    result = validate_claim(
        _claim(confidence=float("nan"), status=ClaimStatus.UNKNOWN)
    )

    assert not result.valid
    assert any(issue.code == "confidence_out_of_range" for issue in result.issues)


def test_raw_status_string_is_invalid() -> None:
    result = validate_claim(
        _claim(status="supported")  # type: ignore[arg-type]
    )

    assert not result.valid
    assert any(issue.code == "invalid_status" for issue in result.issues)


def test_raw_status_strings_are_not_validated_as_transitions() -> None:
    ok, reason = validate_status_transition(
        "possible", "supported"  # type: ignore[arg-type]
    )

    assert not ok
    assert "Invalid claim status" in reason
