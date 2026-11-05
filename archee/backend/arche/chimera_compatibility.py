"""CHIMERA compatibility intake for ARCHEngine.

Accepts a serialized CHIMERA ``CartridgeDescriptorPayload`` as a ``Mapping``,
validates the boundary contract, and constructs the existing ARCHEngine
``CartridgeDescriptor``.

Ownership boundary
------------------
- CHIMERA translates ``RuntimePersonaProjection`` → serialized payload.
- This module accepts the serialized payload → ``CartridgeDescriptor``.
- ARCHEngine does not import CHIMERA, reinterpret CHIMERA semantics,
  or create a second translation layer.

Authority rule: This module performs boundary validation and safe construction
only. It does not own persona semantics, policy execution, or pipeline behavior.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from .cartridge import CartridgeDescriptor

CHIMERA_COMPATIBILITY_VERSION = "1"
"""Version of this compatibility intake adapter."""


class ChimeraCompatibilityError(ValueError):
    """Raised when a serialized CHIMERA payload cannot be accepted."""


# ── Helpers ────────────────────────────────────────────────────────────────

_JSON_SCALAR_TYPES = (str, int, float, bool, type(None))


def _raise(path: str, message: str) -> None:
    raise ChimeraCompatibilityError(f"{path}: {message}")


def _ensure_mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        _raise(path, "must be a mapping")
    return value


def _ensure_list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, (list, tuple)):
        _raise(path, "must be a list")
    return list(value)


def _ensure_str(value: Any, path: str) -> str:
    if not isinstance(value, str):
        _raise(path, "must be a string")
    return value


def _ensure_nonempty_str(value: Any, path: str) -> str:
    s = _ensure_str(value, path)
    if not s.strip():
        _raise(path, "must be a non-empty string")
    return s


def _ensure_bool(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        _raise(path, "must be a boolean")
    return value


def _ensure_str_list(value: Any, path: str) -> list[str]:
    items = _ensure_list(value, path)
    for i, item in enumerate(items):
        _ensure_str(item, f"{path}[{i}]")
    return items


def _is_json_compatible(value: Any) -> bool:
    """Return True if value is JSON-compatible (scalar, list, or mapping)."""
    if isinstance(value, _JSON_SCALAR_TYPES):
        return True
    if isinstance(value, (list, tuple)):
        return all(_is_json_compatible(v) for v in value)
    if isinstance(value, Mapping):
        return all(isinstance(k, str) for k in value) and all(
            _is_json_compatible(v) for v in value.values()
        )
    return False


# ── Payload validation ─────────────────────────────────────────────────────


def _validate_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a serialized CHIMERA payload and return safe normalized dict.

    Returns a shallow copy with validated top-level fields. Nested containers
    are deep-copied for defensive isolation.
    """
    # Phase 2: Boundary type
    raw: dict[str, Any] = dict(payload)

    # Phase 3: Required top-level fields
    payload_id = _ensure_nonempty_str(raw.get("id"), "id")
    payload_name = _ensure_str(raw.get("name"), "name")
    payload_version = _ensure_str(raw.get("version"), "version")
    payload_active = _ensure_bool(raw.get("active"), "active")
    raw_system_prompt = raw.get("system_prompt")
    if raw_system_prompt is not None:
        payload_system_prompt = _ensure_str(raw_system_prompt, "system_prompt")
    else:
        payload_system_prompt = None

    # Phase 4: Nested mapping fields
    values = _ensure_mapping(raw.get("values", {}), "values")
    disposition = _ensure_mapping(raw.get("disposition", {}), "disposition")
    preferences = raw.get("preferences")
    if preferences is not None:
        preferences = _ensure_mapping(preferences, "preferences")
        if not _is_json_compatible(preferences):
            _raise("preferences", "contains unsupported values")
        preferences = deepcopy(dict(preferences))
    boundaries = raw.get("boundaries")
    if boundaries is not None:
        boundaries = _ensure_mapping(boundaries, "boundaries")

    # policies within boundaries
    policies: list[dict[str, Any]] = []
    if boundaries is not None:
        raw_policies = boundaries.get("policies")
        if raw_policies is not None:
            raw_policies_list = _ensure_list(raw_policies, "boundaries.policies")
            for i, entry in enumerate(raw_policies_list):
                entry_map = _ensure_mapping(entry, f"boundaries.policies[{i}]")
                entry_copy: dict[str, Any] = {}
                for key in ("identifier", "title", "description", "category", "policy_type", "enabled"):
                    if key in entry_map:
                        val = entry_map[key]
                        if key == "enabled":
                            entry_copy[key] = _ensure_bool(val, f"boundaries.policies[{i}].{key}")
                        elif key in ("identifier", "title"):
                            entry_copy[key] = _ensure_nonempty_str(val, f"boundaries.policies[{i}].{key}")
                        else:
                            entry_copy[key] = _ensure_str(val, f"boundaries.policies[{i}].{key}")
                policies.append(entry_copy)

    # string-list sub-fields
    values_core = _ensure_str_list(values.get("core_values", []), "values.core_values")

    # state_modulations — raw container, deep validation deferred to
    # CartridgeDescriptor.__post_init__ → _normalize_state_modulations()
    raw_state_modulations = raw.get("state_modulations")
    if raw_state_modulations is not None:
        state_modulations = _ensure_mapping(raw_state_modulations, "state_modulations")
        for key, val in state_modulations.items():
            if not isinstance(key, str):
                _raise(f"state_modulations[{key!r}]", "key must be a string")
            _ensure_mapping(val, f"state_modulations[{key!r}]")
        state_modulations = deepcopy(dict(state_modulations))
    else:
        state_modulations = None
    values_motivations = _ensure_str_list(values.get("motivations", []), "values.motivations")
    disp_strengths = _ensure_str_list(disposition.get("strengths", []), "disposition.strengths")
    disp_limitations = _ensure_str_list(disposition.get("limitations", []), "disposition.limitations")
    disp_goals = _ensure_str_list(disposition.get("goals", []), "disposition.goals")
    disp_boundaries = _ensure_str_list(disposition.get("boundaries", []), "disposition.boundaries")

    # Phase 6: Build structured values/disposition from CHIMERA shape
    normalized_values: dict[str, Any] = {
        "core_values": values_core,
        "motivations": values_motivations,
    }
    normalized_disposition: dict[str, Any] = {
        "strengths": disp_strengths,
        "limitations": disp_limitations,
        "goals": disp_goals,
        "boundaries": disp_boundaries,
    }

    # Phase 7: Metadata and CHIMERA provenance
    metadata = _ensure_mapping(raw.get("metadata", {}), "metadata")
    if "chimera" not in metadata:
        _raise("metadata.chimera", "is required for CHIMERA compatibility")
    chimera_provenance = _ensure_mapping(metadata["chimera"], "metadata.chimera")

    # Build safe metadata copy with provenance preserved
    safe_metadata = {"chimera": deepcopy(dict(chimera_provenance))}
    # Add ARCHEngine compatibility metadata under separate namespace
    safe_metadata["archengine_compatibility"] = {
        "adapter_version": CHIMERA_COMPATIBILITY_VERSION,
    }

    # Phase 5: Build boundaries dict with policies
    safe_boundaries: dict[str, Any] = {}
    if policies:
        safe_boundaries["policies"] = policies

    return {
        "id": payload_id,
        "name": payload_name,
        "version": payload_version,
        "active": payload_active,
        "system_prompt": payload_system_prompt,
        "values": normalized_values,
        "disposition": normalized_disposition,
        "preferences": preferences if preferences is not None else {},
        "boundaries": safe_boundaries,
        "state_modulations": state_modulations,
        "metadata": safe_metadata,
    }


# ── Public API ─────────────────────────────────────────────────────────────


def cartridge_descriptor_from_chimera_payload(
    payload: Mapping[str, Any],
) -> CartridgeDescriptor:
    """Validate a serialized CHIMERA payload and construct ``CartridgeDescriptor``.

    Parameters
    ----------
    payload
        A ``Mapping`` representing the serialized CHIMERA
        ``CartridgeDescriptorPayload``.

    Returns
    -------
    CartridgeDescriptor
        An ARCHEngine cartridge descriptor suitable for registry registration,
        session binding, and the canonical runtime pipeline.

    Raises
    ------
    ChimeraCompatibilityError
        If the payload fails boundary or field validation.
    """
    # Phase 2: Boundary type — reject non-mapping payloads
    if not isinstance(payload, Mapping):
        raise ChimeraCompatibilityError("payload must be a mapping")

    try:
        validated = _validate_payload(payload)
    except ChimeraCompatibilityError:
        raise
    except Exception as exc:
        raise ChimeraCompatibilityError(
            "unexpected validation error"
        ) from exc

    # Phase 9: Construct descriptor
    try:
        descriptor = CartridgeDescriptor(
            id=validated["id"],
            name=validated["name"],
            version=validated["version"],
            active=validated["active"],
            system_prompt=validated["system_prompt"],
            values=deepcopy(validated["values"]),
            disposition=deepcopy(validated["disposition"]),
            preferences=deepcopy(validated["preferences"]),
            boundaries=deepcopy(validated["boundaries"]),
            state_modulations=validated.get("state_modulations"),
            metadata=deepcopy(validated["metadata"]),
        )
    except (ValueError, TypeError, KeyError) as exc:
        raise ChimeraCompatibilityError(
            f"CartridgeDescriptor rejected CHIMERA payload: {exc}"
        ) from exc

    return descriptor


# ── Registry helper (Phase 10) ─────────────────────────────────────────────


def register_chimera_payload(
    registry: Any,
    payload: Mapping[str, Any],
    *,
    replace: bool = False,
) -> CartridgeDescriptor:
    """Validate a CHIMERA payload and register the result through a registry.

    Parameters
    ----------
    registry
        An ARCHEngine ``CartridgeRegistry`` instance.
    payload
        The serialized CHIMERA payload.
    replace
        Passed through to ``registry.register(replace=replace)``.

    Returns
    -------
    CartridgeDescriptor
        The registered descriptor.
    """
    from .cartridge_registry import CartridgeRegistry

    if not isinstance(registry, CartridgeRegistry):
        raise ChimeraCompatibilityError("registry must be a CartridgeRegistry")

    descriptor = cartridge_descriptor_from_chimera_payload(payload)
    registry.register(descriptor, replace=replace)
    return descriptor
