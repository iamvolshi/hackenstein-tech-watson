"""Minimal local cartridge manifest loader.

This module gives ARCHEngine a small, deterministic, local-file-only path for
turning a declarative cartridge manifest into ``CartridgeDescriptor`` objects and
loading them into a ``CartridgeRegistry``.

It is engine machinery, not persona meaning: it parses a manifest, validates it
through ``CartridgeDescriptor``, and hands the resulting descriptors to the
existing registry boundary. It performs no dynamic plugin loading, arbitrary
imports, network I/O, database access, filesystem scanning, or hot reload.

ARCHEngine = machinery.
Cartridge = meaning.
The manifest is a declarative source of cartridge meaning.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .cartridge import CartridgeDescriptor, CartridgeDescriptorError
from .cartridge_registry import CartridgeRegistry, _normalize_id


class CartridgeManifestError(ValueError):
    """Raised when a cartridge manifest cannot be safely loaded."""


_ALLOWED_FIELDS = frozenset(
    {
        "id",
        "name",
        "active",
        "system_prompt",
        "default_temperature",
        "default_max_tokens",
        "default_history_limit",
        "state_modulations",
    }
)


def _read_manifest_document(path: str | Path) -> Any:
    manifest_path = Path(path)
    try:
        raw = manifest_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise CartridgeManifestError(f"manifest file not found: {str(manifest_path)!r}") from exc
    except OSError as exc:
        raise CartridgeManifestError(f"manifest file could not be read: {str(manifest_path)!r}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CartridgeManifestError(f"manifest is not valid JSON: {exc}") from exc


def _extract_entries(document: Any) -> list[Any]:
    if isinstance(document, list):
        return list(document)
    if isinstance(document, dict):
        entries = document.get("cartridges")
        if not isinstance(entries, list):
            raise CartridgeManifestError(
                "manifest object must contain a 'cartridges' list"
            )
        return list(entries)
    raise CartridgeManifestError(
        "manifest must be a list of cartridges or an object with a 'cartridges' list"
    )


def _descriptor_from_entry(entry: Any) -> CartridgeDescriptor:
    if not isinstance(entry, dict):
        raise CartridgeManifestError("each cartridge entry must be an object")

    unknown = set(entry) - _ALLOWED_FIELDS
    if unknown:
        raise CartridgeManifestError(
            f"cartridge entry has unsupported fields: {sorted(unknown)}"
        )

    cartridge_id = entry.get("id")
    if not isinstance(cartridge_id, str) or not cartridge_id.strip():
        raise CartridgeManifestError("cartridge entry requires a non-empty 'id'")

    name = entry.get("name")
    if not isinstance(name, str) or not name.strip():
        raise CartridgeManifestError(
            f"cartridge {cartridge_id!r} requires a non-empty 'name'"
        )

    try:
        return CartridgeDescriptor(**entry)
    except CartridgeDescriptorError as exc:
        raise CartridgeManifestError(
            f"cartridge {cartridge_id!r} has invalid defaults: {exc}"
        ) from exc


def load_cartridge_manifest(path: str | Path) -> tuple[CartridgeDescriptor, ...]:
    """Load a local manifest file into validated cartridge descriptors.

    The manifest may be a JSON list of cartridge objects or a JSON object with a
    ``"cartridges"`` list. Every entry is validated through ``CartridgeDescriptor``.
    Duplicate normalized ids fail safely.
    """
    document = _read_manifest_document(path)
    entries = _extract_entries(document)

    descriptors: list[CartridgeDescriptor] = []
    seen: set[str] = set()
    for entry in entries:
        descriptor = _descriptor_from_entry(entry)
        normalized = _normalize_id(descriptor.id)
        if normalized in seen:
            raise CartridgeManifestError(f"duplicate cartridge id: {descriptor.id!r}")
        seen.add(normalized)
        descriptors.append(descriptor)

    return tuple(descriptors)


def load_cartridge_registry(
    path: str | Path,
    *,
    registry: CartridgeRegistry | None = None,
) -> CartridgeRegistry:
    """Load a manifest into a ``CartridgeRegistry`` through the normal boundary.

    Descriptors are registered under their normalized ids, so loaded cartridges
    are selectable through the same engine-owned registry path as code-seeded
    cartridges. Duplicate ids fail safely.
    """
    target = registry or CartridgeRegistry()
    for descriptor in load_cartridge_manifest(path):
        try:
            target.register(descriptor)
        except ValueError as exc:
            raise CartridgeManifestError(str(exc)) from exc
    return target
