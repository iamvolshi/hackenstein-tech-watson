"""Runtime Provenance Ledger for ARCHEngine.

Immutable execution record capturing how a response was produced.
Created after conformance evaluation, before TurnResult finalization.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

RUNTIME_PROVENANCE_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class ExecutionStep:
    """Single pipeline execution step with deterministic metadata."""

    step_number: int
    step_name: str
    component: str
    status: str
    started_at: float
    finished_at: float
    duration_ms: float
    digest: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary with deep-copied mutable fields."""
        return {
            "step_number": self.step_number,
            "step_name": self.step_name,
            "component": self.component,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "digest": self.digest,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ExecutionStep":
        """Reconstruct from a serialized dictionary."""
        return cls(
            step_number=d.get("step_number", 0),
            step_name=d.get("step_name", ""),
            component=d.get("component", ""),
            status=d.get("status", ""),
            started_at=d.get("started_at", 0.0),
            finished_at=d.get("finished_at", 0.0),
            duration_ms=d.get("duration_ms", 0.0),
            digest=d.get("digest", ""),
            metadata=dict(d.get("metadata", {})),
        )


@dataclass(frozen=True, slots=True)
class RuntimeLedger:
    """Immutable runtime provenance record for one completed turn."""

    ledger_version: str = "0.1.0"
    turn_id: str = ""
    session_id: str = ""
    provider: str = ""
    model: str = ""
    request_timestamp: str = ""
    response_timestamp: str = ""
    duration_ms: float = 0.0
    response_digest: str = ""
    prompt_digest: str = ""
    effective_persona: str = ""
    effective_state: str = ""
    effective_mode: str = ""
    effective_modulation_digest: str = ""
    cartridge_identifier: str = ""
    cartridge_version: str = ""
    communication_state: str = ""
    execution_path: tuple[ExecutionStep, ...] = ()
    conformance_digest: str = ""
    warning_count: int = 0
    error_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary with deep-copied mutable fields."""
        return {
            "ledger_version": self.ledger_version,
            "turn_id": self.turn_id,
            "session_id": self.session_id,
            "provider": self.provider,
            "model": self.model,
            "request_timestamp": self.request_timestamp,
            "response_timestamp": self.response_timestamp,
            "duration_ms": self.duration_ms,
            "response_digest": self.response_digest,
            "prompt_digest": self.prompt_digest,
            "effective_persona": self.effective_persona,
            "effective_state": self.effective_state,
            "effective_mode": self.effective_mode,
            "effective_modulation_digest": self.effective_modulation_digest,
            "cartridge_identifier": self.cartridge_identifier,
            "cartridge_version": self.cartridge_version,
            "communication_state": self.communication_state,
            "execution_path": [step.as_dict() for step in self.execution_path],
            "conformance_digest": self.conformance_digest,
            "warning_count": self.warning_count,
            "error_count": self.error_count,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RuntimeLedger":
        """Reconstruct from a serialized dictionary."""
        return cls(
            ledger_version=d.get("ledger_version", "0.1.0"),
            turn_id=d.get("turn_id", ""),
            session_id=d.get("session_id", ""),
            provider=d.get("provider", ""),
            model=d.get("model", ""),
            request_timestamp=d.get("request_timestamp", ""),
            response_timestamp=d.get("response_timestamp", ""),
            duration_ms=d.get("duration_ms", 0.0),
            response_digest=d.get("response_digest", ""),
            prompt_digest=d.get("prompt_digest", ""),
            effective_persona=d.get("effective_persona", ""),
            effective_state=d.get("effective_state", ""),
            effective_mode=d.get("effective_mode", ""),
            effective_modulation_digest=d.get("effective_modulation_digest", ""),
            cartridge_identifier=d.get("cartridge_identifier", ""),
            cartridge_version=d.get("cartridge_version", ""),
            communication_state=d.get("communication_state", ""),
            execution_path=tuple(
                ExecutionStep.from_dict(step) for step in d.get("execution_path", [])
            ),
            conformance_digest=d.get("conformance_digest", ""),
            warning_count=d.get("warning_count", 0),
            error_count=d.get("error_count", 0),
        )

    def compute_ledger_digest(self) -> str:
        """Compute deterministic SHA-256 digest of the ledger content."""
        canonical = self.as_dict()

        def _canonicalize(obj: Any) -> Any:
            if isinstance(obj, float):
                return round(obj, 6)
            if isinstance(obj, dict):
                return {k: _canonicalize(v) for k, v in sorted(obj.items())}
            if isinstance(obj, (list, tuple)):
                return [_canonicalize(item) for item in obj]
            return obj

        canonical = _canonicalize(canonical)
        serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def compute_runtime_digest(content: str) -> str:
    """Deterministic SHA-256 fingerprint of arbitrary string content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def compute_prompt_digest(prompt_text: str) -> str:
    """Deterministic SHA-256 fingerprint of the assembled system prompt."""
    return compute_runtime_digest(prompt_text)


def compute_modulation_digest(modulation_dict: dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint of effective modulation data."""
    def _canonicalize(obj: Any) -> Any:
        if isinstance(obj, float):
            return round(obj, 6)
        if isinstance(obj, dict):
            return {k: _canonicalize(v) for k, v in sorted(obj.items())}
        if isinstance(obj, (list, tuple)):
            return [_canonicalize(item) for item in obj]
        return obj

    canonical = _canonicalize(modulation_dict)
    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def compute_conformance_digest(conformance_dict: dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint of conformance record."""
    def _canonicalize(obj: Any) -> Any:
        if isinstance(obj, float):
            return round(obj, 6)
        if isinstance(obj, dict):
            return {k: _canonicalize(v) for k, v in sorted(obj.items())}
        if isinstance(obj, (list, tuple)):
            return [_canonicalize(item) for item in obj]
        return obj

    canonical = _canonicalize(conformance_dict)
    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _compute_step_digest(step: ExecutionStep) -> str:
    """Compute deterministic digest of an execution step."""
    step_dict = step.as_dict()
    serialized = json.dumps(step_dict, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def build_runtime_ledger(
    *,
    turn_id: str,
    session_id: str,
    provider: str,
    model: str,
    request_timestamp: str,
    response_timestamp: str,
    duration_ms: float,
    response_text: str,
    prompt_text: str,
    effective_persona: str,
    effective_state: str,
    effective_mode: str,
    modulation_dict: dict[str, Any],
    cartridge_identifier: str,
    cartridge_version: str,
    communication_state: str,
    trace_metadata: dict[str, Any],
    conformance_dict: dict[str, Any],
    warning_count: int = 0,
    error_count: int = 0,
) -> RuntimeLedger:
    """Build a complete RuntimeLedger from turn execution data.

    Args:
        turn_id: Unique turn identifier
        session_id: Session identifier
        provider: Provider name (e.g., "mock-provider", "openrouter")
        model: Model identifier
        request_timestamp: ISO timestamp when request was sent
        response_timestamp: ISO timestamp when response received
        duration_ms: Total turn duration in milliseconds
        response_text: Raw response content
        prompt_text: Assembled system prompt
        effective_persona: Persona identifier
        effective_state: Communication state ID
        effective_mode: Operating mode ID
        modulation_dict: Effective modulation dictionary
        cartridge_identifier: Cartridge ID
        cartridge_version: Cartridge version
        communication_state: Communication state slot
        trace_metadata: FullTurnTrace.metadata containing stage_dispositions and stage_timing
        conformance_dict: Serialized PersonaExpressionConformance
        warning_count: Number of warnings during execution
        error_count: Number of errors during execution

    Returns:
        Immutable RuntimeLedger record
    """
    # Compute digests
    response_digest = compute_runtime_digest(response_text)
    prompt_digest = compute_prompt_digest(prompt_text)
    effective_modulation_digest = compute_modulation_digest(modulation_dict)
    conformance_digest = compute_conformance_digest(conformance_dict)

    # Build execution path from trace metadata
    stage_dispositions = trace_metadata.get("stage_dispositions", {})
    stage_timing = trace_metadata.get("stage_timing", {})

    # Pipeline stage order matching TURN_TRACE_STAGES
    pipeline_order = [
        "packet",
        "threat_hounds",
        "perception_hounds",
        "reason_hounds",
        "recall_hounds",
        "social_hounds",
        "reward_hounds",
        "lords",
        "signals",
        "pressure",
        "whisperers",
        "tribunal_pressure",
        "tribunal_authority",
        "tribunal",
        "communication",
        "core",
        "trust_balancer",
        "prompt",
        "request",
        "provider",
        "model",
        "delivery",
        "archive",
    ]

    execution_path = []
    for idx, stage in enumerate(pipeline_order):
        disposition = stage_dispositions.get(stage)
        if disposition is None:
            continue

        timing = stage_timing.get(stage, {})
        started_at = timing.get("started_at", 0.0)
        finished_at = timing.get("completed_at", 0.0)
        duration_ms = timing.get("duration_ms", 0.0)

        # Determine component name from stage
        component_map = {
            "packet": "packet",
            "threat_hounds": "hounds.threat",
            "perception_hounds": "hounds.perception",
            "reason_hounds": "hounds.reason",
            "recall_hounds": "hounds.recall",
            "social_hounds": "hounds.social",
            "reward_hounds": "hounds.reward",
            "lords": "lords",
            "signals": "signals",
            "pressure": "pressure",
            "whisperers": "whisperers",
            "tribunal_pressure": "tribunal.pressure",
            "tribunal_authority": "tribunal.authority",
            "tribunal": "tribunal",
            "communication": "communication",
            "core": "core",
            "trust_balancer": "trust_balancer",
            "prompt": "prompt_assembler",
            "request": "request_assembler",
            "provider": "provider",
            "model": "model",
            "delivery": "delivery",
            "archive": "archive",
        }

        step = ExecutionStep(
            step_number=idx + 1,
            step_name=stage,
            component=component_map.get(stage, stage),
            status=disposition,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            digest="",  # Will be computed after creation
            metadata={},
        )
        # Compute digest after step creation
        step_digest = _compute_step_digest(step)
        execution_path.append(
            ExecutionStep(
                step_number=step.step_number,
                step_name=step.step_name,
                component=step.component,
                status=step.status,
                started_at=step.started_at,
                finished_at=step.finished_at,
                duration_ms=step.duration_ms,
                digest=step_digest,
                metadata=step.metadata,
            )
        )

    return RuntimeLedger(
        turn_id=turn_id,
        session_id=session_id,
        provider=provider,
        model=model,
        request_timestamp=request_timestamp,
        response_timestamp=response_timestamp,
        duration_ms=duration_ms,
        response_digest=response_digest,
        prompt_digest=prompt_digest,
        effective_persona=effective_persona,
        effective_state=effective_state,
        effective_mode=effective_mode,
        effective_modulation_digest=effective_modulation_digest,
        cartridge_identifier=cartridge_identifier,
        cartridge_version=cartridge_version,
        communication_state=communication_state,
        execution_path=tuple(execution_path),
        conformance_digest=conformance_digest,
        warning_count=warning_count,
        error_count=error_count,
    )


def verify_runtime_ledger(ledger: RuntimeLedger) -> dict[str, Any]:
    """Verify a RuntimeLedger for structural and digest integrity.

    Returns:
        Dict with keys: valid (bool), errors (list[str]), warnings (list[str])

    Never throws; returns verification result even for malformed data.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if ledger is None:
        return {
            "valid": False,
            "errors": ["missing_ledger: None"],
            "warnings": [],
        }

    # Required fields presence
    required_fields = [
        "ledger_version",
        "turn_id",
        "session_id",
        "provider",
        "model",
        "request_timestamp",
        "response_timestamp",
        "duration_ms",
        "response_digest",
        "prompt_digest",
        "effective_persona",
        "effective_state",
        "effective_mode",
        "effective_modulation_digest",
        "cartridge_identifier",
        "cartridge_version",
        "communication_state",
        "execution_path",
        "conformance_digest",
    ]

    ledger_dict = ledger.as_dict()
    for field in required_fields:
        if not ledger_dict.get(field):
            errors.append(f"missing_required_field: {field}")

    # Digest verification
    if not errors:
        computed_ledger_digest = ledger.compute_ledger_digest()
        # Note: We don't store the ledger's own digest in the ledger itself
        # but we verify the internal consistency

        # Verify response digest format
        if ledger.response_digest:
            if len(ledger.response_digest) != 64:
                errors.append("response_digest: invalid length (expected 64 hex chars)")

        # Verify prompt digest format
        if ledger.prompt_digest:
            if len(ledger.prompt_digest) != 64:
                errors.append("prompt_digest: invalid length (expected 64 hex chars)")

        # Verify modulation digest format
        if ledger.effective_modulation_digest:
            if len(ledger.effective_modulation_digest) != 64:
                errors.append("effective_modulation_digest: invalid length (expected 64 hex chars)")

        # Verify conformance digest format
        if ledger.conformance_digest:
            if len(ledger.conformance_digest) != 64:
                errors.append("conformance_digest: invalid length (expected 64 hex chars)")

    # Execution path verification
    if ledger.execution_path:
        prev_step_num = 0
        for step in ledger.execution_path:
            if step.step_number <= prev_step_num:
                errors.append(f"execution_path: step_number not strictly increasing at step {step.step_number}")
            prev_step_num = step.step_number

            # Verify step digest
            expected_digest = _compute_step_digest(step)
            if step.digest != expected_digest:
                errors.append(f"step_digest_mismatch: step {step.step_number} ({step.step_name})")

            if step.duration_ms < 0:
                warnings.append(f"step_negative_duration: step {step.step_number} ({step.step_name})")

    # Legacy compatibility: missing ledger is not an error
    if not ledger.turn_id:
        warnings.append("missing_turn_id")
    if not ledger.session_id:
        warnings.append("missing_session_id")

    valid = len(errors) == 0
    return {
        "valid": valid,
        "errors": errors,
        "warnings": warnings,
    }


def ledger_to_dict(ledger: RuntimeLedger) -> dict[str, Any]:
    """Serialize RuntimeLedger to JSON-compatible dict (alias for as_dict)."""
    return ledger.as_dict()


def ledger_from_dict(d: dict[str, Any]) -> RuntimeLedger:
    """Deserialize RuntimeLedger from dict (alias for from_dict)."""
    return RuntimeLedger.from_dict(d)