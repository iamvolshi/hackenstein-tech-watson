"""Context-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no retrieval, no
reasoning, no execution.

The Context engine defines the semantic working set for engine evaluation. It
never retrieves data, never filters data itself, and never performs reasoning.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.context.exceptions import (
    ContextCompositionError,
    ContextNotFoundError,
    ContextValidationError,
)
from erie.context.identity import (
    canonical_context_id as _canonical_context_id,
)
from erie.context.identity import context_identity
from erie.context.models import (
    Context,
    ContextIdentity,
    ContextItem,
    ContextScope,
    ContextSummary,
    ContextWindow,
    ContextWindowKind,
)
from erie.context.validation import (
    compute_summary,
    validate_context,
    validate_context_identity,
    validate_context_item,
    validate_context_summary,
    validate_context_window,
)

__all__ = [
    "create_context",
    "create_identity",
    "add_item",
    "remove_item",
    "change_window",
    "change_scope",
    "derive_summary",
    "validate",
]


def create_identity(
    investigation_id: str,
    window_kind: ContextWindowKind,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic context_id.

    Raises :class:`ContextIdentityError` if the inputs are not stable.
    """
    return _canonical_context_id(
        investigation_id, window_kind, schema_version=schema_version
    )


def _rebuild_context(context: Context, **overrides: Any) -> Context:
    """Return a new Context with selected fields overridden (immutable)."""
    return Context(
        context_id=overrides.get("context_id", context.context_id),
        investigation_id=overrides.get("investigation_id", context.investigation_id),
        scope=overrides.get("scope", context.scope),
        window=overrides.get("window", context.window),
        items=overrides.get("items", context.items),
        summary=overrides.get("summary", context.summary),
        metadata=deepcopy(overrides.get("metadata", context.metadata)),
        schema_version=overrides.get("schema_version", context.schema_version),
    )


def _finalize(context: Context) -> Context:
    """Rebuild a context with its derived summary and validate it."""
    rebuilt = _rebuild_context(context, summary=compute_summary(context))

    result = validate_context(rebuilt)
    if not result.valid:
        raise ContextValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_context(
    investigation_id: str,
    *,
    scope: ContextScope = ContextScope.LOCAL,
    window_kind: ContextWindowKind = ContextWindowKind.COMPLETE,
    window_id: str | None = None,
    description: str = "",
    items: tuple[ContextItem, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Context:
    """Create a deterministic :class:`Context` for an investigation and window."""
    if not investigation_id or not str(investigation_id).strip():
        raise ContextCompositionError("An investigation id is required.")

    identity = context_identity(
        investigation_id, window_kind, schema_version=schema_version
    )

    window = ContextWindow(
        window_id=window_id if window_id is not None else f"window_{window_kind.value}",
        kind=window_kind,
        description=description,
    )

    window_result = validate_context_window(window)
    if not window_result.valid:
        raise ContextCompositionError("; ".join(i.message for i in window_result.issues))

    context = Context(
        context_id=identity.context_id,
        investigation_id=identity.investigation_id,
        scope=scope,
        window=window,
        items=tuple(items) if items is not None else (),
        summary=ContextSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(context)


def add_item(context: Context, item: ContextItem) -> Context:
    """Return a new :class:`Context` with an item added (immutable).

    If an item with the same ``item_id`` exists, the existing one is replaced.
    """
    if context is None:
        raise ContextCompositionError("Cannot add an item to None.")
    if item is None:
        raise ContextCompositionError("Cannot add a None item.")

    item_result = validate_context_item(item)
    if not item_result.valid:
        raise ContextCompositionError("; ".join(i.message for i in item_result.issues))

    new_items: list[ContextItem] = []
    seen = False
    for existing in context.items:
        if existing.item_id == item.item_id:
            new_items.append(item)
            seen = True
        else:
            new_items.append(existing)
    if not seen:
        new_items.append(item)

    return _finalize(_rebuild_context(context, items=tuple(new_items)))


def remove_item(context: Context, item_id: str) -> Context:
    """Return a new :class:`Context` with an item removed (immutable)."""
    if context is None:
        raise ContextCompositionError("Cannot remove an item from None.")
    if not item_id or not str(item_id).strip():
        raise ContextCompositionError("An item id is required.")

    removed = [item for item in context.items if item.item_id != item_id]
    if len(removed) == len(context.items):
        raise ContextNotFoundError(f"Context item {item_id!r} not found.")

    return _finalize(_rebuild_context(context, items=tuple(removed)))


def change_window(
    context: Context,
    window_kind: ContextWindowKind,
    *,
    window_id: str | None = None,
    description: str | None = None,
) -> Context:
    """Return a new :class:`Context` with a different active window.

    Because identity includes the window kind, changing the window produces a
    new context identity. The items are preserved.
    """
    if context is None:
        raise ContextCompositionError("Cannot change window on None.")
    if not isinstance(window_kind, ContextWindowKind):
        raise ContextCompositionError(f"Invalid window kind {window_kind!r}.")

    identity = context_identity(
        context.investigation_id, window_kind, schema_version=context.schema_version
    )

    window = ContextWindow(
        window_id=window_id if window_id is not None else f"window_{window_kind.value}",
        kind=window_kind,
        description=description if description is not None else "",
    )

    window_result = validate_context_window(window)
    if not window_result.valid:
        raise ContextCompositionError("; ".join(i.message for i in window_result.issues))

    rebuilt = _rebuild_context(
        context,
        context_id=identity.context_id,
        window=window,
    )
    return _finalize(rebuilt)


def change_scope(context: Context, scope: ContextScope) -> Context:
    """Return a new :class:`Context` with a different semantic scope.

    Scope does not participate in identity, so the context id is unchanged.
    """
    if context is None:
        raise ContextCompositionError("Cannot change scope on None.")
    if not isinstance(scope, ContextScope):
        raise ContextCompositionError(f"Invalid scope {scope!r}.")

    return _finalize(_rebuild_context(context, scope=scope))


def derive_summary(context: Context) -> ContextSummary:
    """Derive the immutable :class:`ContextSummary` for a context.

    Summary is derived only.
    """
    if context is None:
        raise ContextCompositionError("Cannot derive a summary for None.")
    return compute_summary(context)


def validate(
    obj: (
        Context | ContextItem | ContextWindow | ContextSummary | ContextIdentity | None
    ),
) -> Any:
    """Validate a context object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.context.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Context):
        return validate_context(obj)
    if isinstance(obj, ContextItem):
        return validate_context_item(obj)
    if isinstance(obj, ContextWindow):
        return validate_context_window(obj)
    if isinstance(obj, ContextSummary):
        return validate_context_summary(obj)
    if isinstance(obj, ContextIdentity):
        return validate_context_identity(obj)
    return ValidationResult.ok()
