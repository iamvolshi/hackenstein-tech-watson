"""
Lord packet validation.

The validator protects the architecture boundary: external containers may
produce perception evidence, but they may not write user-facing answers, vote,
refuse, approve, govern, or override downstream authority layers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from backend.arche.lord_runtime.slot_registry import normalize_container_id

REQUIRED_PACKET_FIELDS: tuple[str, ...] = (
    "container_id",
    "event_id",
    "status",
    "activation_reason",
    "observations",
    "flags",
    "salience",
    "confidence",
    "pressure",
    "relevant_memory_hooks",
    "trim_seen",
    "archive_write_suggestions",
    "myth_layer_relevance",
    "uncertainty",
    "non_binding_report",
    "training_value",
)

FORBIDDEN_PACKET_KEYS: tuple[str, ...] = (
    "lord_id",
    "lord_name",
    "lord_role",
    "role_name",
    "display_name",
)

FORBIDDEN_LANGUAGE_MARKERS: tuple[str, ...] = (
    "i vote",
    "my vote",
    "final answer should",
    "the final answer",
    "answer the user",
    "respond to the user",
    "refuse the user",
    "approve this action",
    "deny this action",
    "override the tribunal",
    "override core",
    "override the output gate",
    "as lord",
    "as observer",
    "as recaller",
    "as reckoner",
    "as warder",
    "as mender",
    "as kindler",
    "as shaper",
    "as delver",
    "as seer",
)


@dataclass(frozen=True, slots=True)
class PacketValidationIssue:
    field: str
    message: str


@dataclass(frozen=True, slots=True)
class PacketValidationResult:
    valid: bool
    issues: tuple[PacketValidationIssue, ...] = ()
    normalized_container_id: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _walk_strings(value: Any) -> tuple[str, ...]:
    """Collect strings from a nested packet value for language-boundary checks."""

    if isinstance(value, str):
        return (value,)
    if isinstance(value, Mapping):
        collected: list[str] = []
        for item in value.values():
            collected.extend(_walk_strings(item))
        return tuple(collected)
    if isinstance(value, (list, tuple, set)):
        collected = []
        for item in value:
            collected.extend(_walk_strings(item))
        return tuple(collected)
    return ()


def _is_normalized_float(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return 0.0 <= float(value) <= 1.0


def validate_lord_packet(packet: Mapping[str, Any]) -> PacketValidationResult:
    """Validate a numbered Lord packet without executing or interpreting it."""

    issues: list[PacketValidationIssue] = []
    normalized_container_id: int | None = None

    for key in FORBIDDEN_PACKET_KEYS:
        if key in packet:
            issues.append(
                PacketValidationIssue(
                    field=key,
                    message="Lord names and role ids are not allowed in machine packets.",
                )
            )

    for field_name in REQUIRED_PACKET_FIELDS:
        if field_name not in packet:
            issues.append(PacketValidationIssue(field=field_name, message="Required field missing."))

    if "container_id" in packet:
        try:
            normalized_container_id = normalize_container_id(packet["container_id"])
        except ValueError as exc:
            issues.append(PacketValidationIssue(field="container_id", message=str(exc)))

    for field_name in ("salience", "confidence", "pressure", "myth_layer_relevance"):
        if field_name in packet and not _is_normalized_float(packet[field_name]):
            issues.append(
                PacketValidationIssue(
                    field=field_name,
                    message="Field must be a normalized numeric value between 0.0 and 1.0.",
                )
            )

    for text in _walk_strings(packet):
        lowered = text.lower()
        for marker in FORBIDDEN_LANGUAGE_MARKERS:
            if marker in lowered:
                issues.append(
                    PacketValidationIssue(
                        field="language_boundary",
                        message=f"Forbidden decision/response language detected: {marker}",
                    )
                )

    return PacketValidationResult(
        valid=not issues,
        issues=tuple(issues),
        normalized_container_id=normalized_container_id,
        metadata={"boundary": "non_binding_perception_evidence"},
    )
