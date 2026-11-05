"""Capability-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no plugin discovery, no
execution, no orchestration.

The Capability engine describes the engine itself. It never executes work,
never invokes engine domains, and never performs orchestration.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.capability.exceptions import (
    CapabilityCompositionError,
    CapabilityValidationError,
)
from erie.capability.identity import (
    canonical_capability_id as _canonical_capability_id,
)
from erie.capability.identity import capability_identity
from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityDependency,
    CapabilityIdentity,
    CapabilityInput,
    CapabilityKind,
    CapabilityOutput,
    CapabilitySummary,
)
from erie.capability.validation import (
    compute_summary,
    validate_capability,
    validate_capability_constraint,
    validate_capability_dependency,
    validate_capability_identity,
    validate_capability_input,
    validate_capability_output,
    validate_capability_summary,
)

__all__ = [
    "create_capability",
    "create_identity",
    "add_input",
    "add_output",
    "add_dependency",
    "add_constraint",
    "derive_summary",
    "validate",
]


def create_identity(
    capability_name: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic capability_id.

    Raises :class:`CapabilityIdentityError` if the name is missing.
    """
    return _canonical_capability_id(capability_name, schema_version=schema_version)


def _rebuild_capability(capability: Capability, **overrides: Any) -> Capability:
    """Return a new Capability with selected fields overridden (immutable)."""
    return Capability(
        capability_id=overrides.get("capability_id", capability.capability_id),
        capability_name=overrides.get("capability_name", capability.capability_name),
        kind=overrides.get("kind", capability.kind),
        description=overrides.get("description", capability.description),
        inputs=overrides.get("inputs", capability.inputs),
        outputs=overrides.get("outputs", capability.outputs),
        constraints=overrides.get("constraints", capability.constraints),
        dependencies=overrides.get("dependencies", capability.dependencies),
        summary=overrides.get("summary", capability.summary),
        metadata=deepcopy(overrides.get("metadata", capability.metadata)),
        schema_version=overrides.get("schema_version", capability.schema_version),
    )


def _finalize(capability: Capability) -> Capability:
    """Rebuild a capability with its derived summary and validate it."""
    rebuilt = _rebuild_capability(capability, summary=compute_summary(capability))

    result = validate_capability(rebuilt)
    if not result.valid:
        raise CapabilityValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_capability(
    capability_name: str,
    kind: CapabilityKind,
    *,
    description: str = "",
    inputs: tuple[CapabilityInput, ...] | None = None,
    outputs: tuple[CapabilityOutput, ...] | None = None,
    constraints: tuple[CapabilityConstraint, ...] | None = None,
    dependencies: tuple[CapabilityDependency, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Capability:
    """Create a deterministic :class:`Capability` describing one engine function."""
    if not capability_name or not str(capability_name).strip():
        raise CapabilityCompositionError("A capability name is required.")
    if not isinstance(kind, CapabilityKind):
        raise CapabilityCompositionError(f"Invalid capability kind {kind!r}.")

    identity = capability_identity(capability_name, schema_version=schema_version)

    capability = Capability(
        capability_id=identity.capability_id,
        capability_name=identity.capability_name,
        kind=kind,
        description=description,
        inputs=tuple(inputs) if inputs is not None else (),
        outputs=tuple(outputs) if outputs is not None else (),
        constraints=tuple(constraints) if constraints is not None else (),
        dependencies=tuple(dependencies) if dependencies is not None else (),
        summary=CapabilitySummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(capability)


def _append_unique(
    capability: Capability,
    field: str,
    item: Any,
    validate: Any,
    id_field: str,
) -> Capability:
    validate_result = validate(item)
    if not validate_result.valid:
        raise CapabilityCompositionError(
            "; ".join(i.message for i in validate_result.issues)
        )

    current = getattr(capability, field)
    new_items: list[Any] = []
    seen = False
    for existing in current:
        if getattr(existing, id_field) == getattr(item, id_field):
            new_items.append(item)
            seen = True
        else:
            new_items.append(existing)
    if not seen:
        new_items.append(item)

    return _finalize(_rebuild_capability(capability, **{field: tuple(new_items)}))


def add_input(capability: Capability, input_: CapabilityInput) -> Capability:
    """Return a new :class:`Capability` with an input added (immutable).

    If an input with the same ``input_id`` exists, the existing one is
    replaced.
    """
    if capability is None:
        raise CapabilityCompositionError("Cannot add an input to None.")
    if input_ is None:
        raise CapabilityCompositionError("Cannot add a None input.")
    return _append_unique(
        capability, "inputs", input_, validate_capability_input, "input_id"
    )


def add_output(capability: Capability, output: CapabilityOutput) -> Capability:
    """Return a new :class:`Capability` with an output added (immutable).

    If an output with the same ``output_id`` exists, the existing one is
    replaced.
    """
    if capability is None:
        raise CapabilityCompositionError("Cannot add an output to None.")
    if output is None:
        raise CapabilityCompositionError("Cannot add a None output.")
    return _append_unique(
        capability, "outputs", output, validate_capability_output, "output_id"
    )


def add_constraint(
    capability: Capability,
    constraint: CapabilityConstraint,
) -> Capability:
    """Return a new :class:`Capability` with a constraint added (immutable).

    If a constraint with the same ``constraint_id`` exists, the existing one is
    replaced.
    """
    if capability is None:
        raise CapabilityCompositionError("Cannot add a constraint to None.")
    if constraint is None:
        raise CapabilityCompositionError("Cannot add a None constraint.")
    return _append_unique(
        capability,
        "constraints",
        constraint,
        validate_capability_constraint,
        "constraint_id",
    )


def add_dependency(
    capability: Capability,
    dependency: CapabilityDependency,
) -> Capability:
    """Return a new :class:`Capability` with a dependency added (immutable).

    The dependency's source must be this capability; the target must be another
    capability. If a dependency with the same ``dependency_id`` exists, the
    existing one is replaced.
    """
    if capability is None:
        raise CapabilityCompositionError("Cannot add a dependency to None.")
    if dependency is None:
        raise CapabilityCompositionError("Cannot add a None dependency.")

    dependency_result = validate_capability_dependency(dependency)
    if not dependency_result.valid:
        raise CapabilityCompositionError(
            "; ".join(i.message for i in dependency_result.issues)
        )

    if dependency.source_capability_id != capability.capability_id:
        raise CapabilityCompositionError(
            "A dependency's source must be the capability itself."
        )
    if dependency.target_capability_id == capability.capability_id:
        raise CapabilityCompositionError("A capability must not depend on itself.")

    new_dependencies: list[CapabilityDependency] = []
    seen = False
    for existing in capability.dependencies:
        if existing.dependency_id == dependency.dependency_id:
            new_dependencies.append(dependency)
            seen = True
        else:
            new_dependencies.append(existing)
    if not seen:
        new_dependencies.append(dependency)

    return _finalize(
        _rebuild_capability(capability, dependencies=tuple(new_dependencies))
    )


def derive_summary(capability: Capability) -> CapabilitySummary:
    """Derive the immutable :class:`CapabilitySummary` for a capability.

    Summary is derived only.
    """
    if capability is None:
        raise CapabilityCompositionError("Cannot derive a summary for None.")
    return compute_summary(capability)


def validate(
    obj: (
        Capability
        | CapabilityInput
        | CapabilityOutput
        | CapabilityConstraint
        | CapabilityDependency
        | CapabilitySummary
        | CapabilityIdentity
        | None
    ),
) -> Any:
    """Validate a capability object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.capability.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Capability):
        return validate_capability(obj)
    if isinstance(obj, CapabilityInput):
        return validate_capability_input(obj)
    if isinstance(obj, CapabilityOutput):
        return validate_capability_output(obj)
    if isinstance(obj, CapabilityConstraint):
        return validate_capability_constraint(obj)
    if isinstance(obj, CapabilityDependency):
        return validate_capability_dependency(obj)
    if isinstance(obj, CapabilitySummary):
        return validate_capability_summary(obj)
    if isinstance(obj, CapabilityIdentity):
        return validate_capability_identity(obj)
    return ValidationResult.ok()
