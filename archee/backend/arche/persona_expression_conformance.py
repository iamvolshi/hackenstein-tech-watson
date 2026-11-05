'''Persona expression conformance models and deterministic evaluator.'''
from __future__ import annotations
import hashlib
from dataclasses import dataclass, asdict
from typing import Any, Tuple, List

@dataclass(frozen=True, slots=True)
class PersonaModulationFieldEvidence:
    field_name: str
    expected_value: Any
    status: str
    observed_evidence: Tuple[str, ...] = ()
    explanation: str = ""
    confidence: str = "not_applicable"
    detector: str = "not_applicable"

    def as_dict(self) -> dict[str, Any]:
        return {
            "field_name": self.field_name,
            "expected_value": self.expected_value,
            "status": self.status,
            "observed_evidence": list(self.observed_evidence),
            "explanation": self.explanation,
            "confidence": self.confidence,
            "detector": self.detector,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PersonaModulationFieldEvidence":
        return cls(
            field_name=d.get("field_name", ""),
            expected_value=d.get("expected_value"),
            status=d.get("status", ""),
            observed_evidence=tuple(d.get("observed_evidence", [])),
            explanation=d.get("explanation", ""),
            confidence=d.get("confidence", "not_applicable"),
            detector=d.get("detector", "not_applicable"),
        )

@dataclass(frozen=True, slots=True)
class PersonaExpressionConformance:
    cartridge_id: str = ""
    cartridge_version: str = ""
    selected_state_id: str = ""
    has_modulation: bool = False
    response_digest: str = ""
    overall_status: str = "indeterminate"
    field_results: Tuple[PersonaModulationFieldEvidence, ...] = ()
    evidence: Tuple[str, ...] = ()
    unresolved_items: Tuple[str, ...] = ()
    explicit_contradictions: Tuple[str, ...] = ()
    auditor_version: str = "persona-expression-auditor/1.0"

    def as_dict(self) -> dict[str, Any]:
        return {
            "cartridge_id": self.cartridge_id,
            "cartridge_version": self.cartridge_version,
            "selected_state_id": self.selected_state_id,
            "has_modulation": self.has_modulation,
            "response_digest": self.response_digest,
            "overall_status": self.overall_status,
            "field_results": [fr.as_dict() for fr in self.field_results],
            "evidence": list(self.evidence),
            "unresolved_items": list(self.unresolved_items),
            "explicit_contradictions": list(self.explicit_contradictions),
            "auditor_version": self.auditor_version,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PersonaExpressionConformance":
        return cls(
            cartridge_id=d.get("cartridge_id", ""),
            cartridge_version=d.get("cartridge_version", ""),
            selected_state_id=d.get("selected_state_id", ""),
            has_modulation=bool(d.get("has_modulation", False)),
            response_digest=d.get("response_digest", ""),
            overall_status=d.get("overall_status", "indeterminate"),
            field_results=tuple(
                PersonaModulationFieldEvidence.from_dict(fr) for fr in d.get("field_results", [])
            ),
            evidence=tuple(d.get("evidence", [])),
            unresolved_items=tuple(d.get("unresolved_items", [])),
            explicit_contradictions=tuple(d.get("explicit_contradictions", [])),
            auditor_version=d.get("auditor_version", "persona-expression-auditor/1.0"),
        )

def compute_response_digest(content: str) -> str:
    """Deterministic SHA-256 fingerprint of the assistant response content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()

def _detect_phrase_presence(phrase: str, text: str) -> bool:
    return phrase.lower() in text.lower()

def _detect_exact_presence(phrase: str, text: str) -> bool:
    return phrase in text

def evaluate_conformance(modulation_snapshot: Any, response_text: str) -> PersonaExpressionConformance:
    """Deterministic evaluation of response against effective persona modulation."""
    from .cognitive_snapshot import PersonaModulationSnapshot
    # Resolve snapshot if raw dict passed
    if not isinstance(modulation_snapshot, PersonaModulationSnapshot):
        from .cognitive_snapshot import _build_persona_modulation_snapshot
        modulation_snapshot = _build_persona_modulation_snapshot(modulation_snapshot)
    cartridge_id = getattr(modulation_snapshot, "cartridge_id", "")
    cartridge_version = getattr(modulation_snapshot, "cartridge_version", "")
    selected_state_id = getattr(modulation_snapshot, "selected_state_id", "")
    has_modulation = bool(modulation_snapshot and getattr(modulation_snapshot, "has_modulation", False))
    response_digest = compute_response_digest(response_text)

    field_results: List[PersonaModulationFieldEvidence] = []
    explicit_contradictions: List[str] = []
    evidence: List[str] = []
    unresolved_items: List[str] = []

    def add_result(name: str, expected: Any, status: str, observed: Tuple[str, ...] = (),
                   explanation: str = "", confidence: str = "not_applicable", detector: str = "not_applicable"):
        field_results.append(
            PersonaModulationFieldEvidence(
                field_name=name,
                expected_value=expected,
                status=status,
                observed_evidence=observed,
                explanation=explanation,
                confidence=confidence,
                detector=detector,
            )
        )

    if not has_modulation:
        overall_status = "no_modulation"
        return PersonaExpressionConformance(
            cartridge_id=cartridge_id,
            cartridge_version=cartridge_version,
            selected_state_id=selected_state_id,
            has_modulation=False,
            response_digest=response_digest,
            overall_status=overall_status,
            field_results=tuple(field_results),
            evidence=tuple(evidence),
            unresolved_items=tuple(unresolved_items),
            explicit_contradictions=tuple(explicit_contradictions),
        )

    # voice_texture – indeterminate
    add_result(
        "voice_texture",
        getattr(modulation_snapshot, "voice_texture", ()),
        "indeterminate",
        explanation="Descriptive style labels are not deterministically measurable.",
        confidence="low",
        detector="not_measurable",
    )

    # signature_phrasing
    phrases = getattr(modulation_snapshot, "signature_phrasing", ())
    if phrases:
        observed = tuple(p for p in phrases if _detect_phrase_presence(p, response_text))
        if observed:
            status = "observed"
            explanation = f"Observed configured signature phrase(s): {', '.join(observed)}."
        else:
            status = "not_observed"
            explanation = "No configured signature phrase found."
        add_result(
            "signature_phrasing",
            phrases,
            status,
            observed,
            explanation=explanation,
            confidence="high",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "signature_phrasing",
            (),
            "not_applicable",
            explanation="No signature phrasing configured.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # preferred_moves
    pref_moves = getattr(modulation_snapshot, "preferred_moves", ())
    if pref_moves:
        observed = tuple(m for m in pref_moves if _detect_phrase_presence(m, response_text))
        if observed:
            status = "observed"
            explanation = f"Observed preferred move(s): {', '.join(observed)}."
        else:
            status = "not_observed"
            explanation = "No preferred move detected."
        add_result(
            "preferred_moves",
            pref_moves,
            status,
            observed,
            explanation=explanation,
            confidence="medium",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "preferred_moves",
            (),
            "not_applicable",
            explanation="No preferred moves configured.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # forbidden_moves
    forb_moves = getattr(modulation_snapshot, "forbidden_moves", ())
    if forb_moves:
        observed = tuple(m for m in forb_moves if _detect_exact_presence(m, response_text))
        status = "contradicted" if observed else "not_observed"
        explanation = f"Forbidden move(s) observed: {', '.join(observed)}." if observed else "No forbidden move detected."
        if observed:
            explicit_contradictions.extend(observed)
        add_result(
            "forbidden_moves",
            forb_moves,
            status,
            observed,
            explanation=explanation,
            confidence="high",
            detector="exact_phrase",
        )
    else:
        add_result(
            "forbidden_moves",
            (),
            "not_applicable",
            explanation="No forbidden moves configured.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # lexical_bias
    lexical = getattr(modulation_snapshot, "lexical_bias", ())
    if lexical:
        observed = tuple(l for l in lexical if _detect_phrase_presence(l, response_text))
        if observed:
            status = "observed"
            explanation = f"Observed lexical bias item(s): {', '.join(observed)}."
        else:
            status = "not_observed"
            explanation = "No lexical bias items detected."
        add_result(
            "lexical_bias",
            lexical,
            status,
            observed,
            explanation=explanation,
            confidence="medium",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "lexical_bias",
            (),
            "not_applicable",
            explanation="No lexical bias configured.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # metaphor_bias
    metaphor = getattr(modulation_snapshot, "metaphor_bias", ())
    if metaphor:
        observed = tuple(m for m in metaphor if _detect_phrase_presence(m, response_text))
        if observed:
            status = "observed"
            explanation = f"Observed metaphor bias item(s): {', '.join(observed)}."
        else:
            status = "not_observed"
            explanation = "No metaphor bias items detected."
        add_result(
            "metaphor_bias",
            metaphor,
            status,
            observed,
            explanation=explanation,
            confidence="medium",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "metaphor_bias",
            (),
            "not_applicable",
            explanation="No metaphor bias configured.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # humor_boundary
    humor = getattr(modulation_snapshot, "humor_boundary", None)
    if humor and isinstance(humor, str) and humor.strip():
        if _detect_phrase_presence(humor, response_text):
            status = "observed"
            explanation = f"Humor boundary marker '{humor}' observed."
        else:
            status = "not_observed"
            explanation = f"Humor boundary marker '{humor}' not observed."
        add_result(
            "humor_boundary",
            humor,
            status,
            explanation=explanation,
            confidence="low",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "humor_boundary",
            humor,
            "not_applicable",
            explanation="No humor boundary configured or not measurable.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # warmth_boundary
    warmth = getattr(modulation_snapshot, "warmth_boundary", None)
    if warmth and isinstance(warmth, str) and warmth.strip():
        if _detect_phrase_presence(warmth, response_text):
            status = "observed"
            explanation = f"Warmth boundary marker '{warmth}' observed."
        else:
            status = "not_observed"
            explanation = f"Warmth boundary marker '{warmth}' not observed."
        add_result(
            "warmth_boundary",
            warmth,
            status,
            explanation=explanation,
            confidence="low",
            detector="normalized_phrase",
        )
    else:
        add_result(
            "warmth_boundary",
            warmth,
            "not_applicable",
            explanation="No warmth boundary configured or not measurable.",
            confidence="not_applicable",
            detector="not_applicable",
        )

    # Derive overall status
    if explicit_contradictions:
        overall_status = "explicit_contradiction"
    else:
        observed = any(fr.status == "observed" for fr in field_results)
        not_observed = any(fr.status == "not_observed" for fr in field_results)
        mixed = any(fr.status == "mixed" for fr in field_results)
        if mixed:
            overall_status = "mixed"
        elif observed and not not_observed:
            overall_status = "consistent"
        elif observed and not_observed:
            # Exclude not_observed from forbidden_moves and other optional fields
            not_observed_fields = {fr.field_name for fr in field_results if fr.status == "not_observed"}
            # If the only not_observed fields are those we ignore, treat as consistent
            ignored = {"forbidden_moves"}
            if not_observed_fields.issubset(ignored):
                overall_status = "consistent"
            else:
                overall_status = "mixed"
        elif not observed and not_observed:
            overall_status = "consistent"
        else:
            overall_status = "insufficient_evidence"

    return PersonaExpressionConformance(
        cartridge_id=cartridge_id,
        cartridge_version=cartridge_version,
        selected_state_id=selected_state_id,
        has_modulation=has_modulation,
        response_digest=response_digest,
        overall_status=overall_status,
        field_results=tuple(field_results),
        evidence=tuple(evidence),
        unresolved_items=tuple(unresolved_items),
        explicit_contradictions=tuple(explicit_contradictions),
    )
