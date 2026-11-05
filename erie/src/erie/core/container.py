"""Dependency injection container.

An explicit, provider-agnostic composition container. Implementations are bound
to contracts as pre-constructed instances (``register``) or as explicit factory
functions (``register_factory``). Resolution is by contract type only: there is
no reflection, no auto-wiring, and no global singleton.

Singleton scope is per-container: a factory-created singleton is built once and
reused for the container's lifetime. Transient factories build a fresh instance
on every resolve.

The container knows no vendors and owns no business logic. The application's
composition root registers concrete adapters against contracts; engine code
resolves them through ``ComponentRegistry``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from erie.core.lifecycle import Lifecycle, Managed
from erie.core.registry import ComponentRegistry, RegistryError

Factory = Callable[[ComponentRegistry], Any]


class Container(ComponentRegistry, Lifecycle):
    """Explicit dependency injection container.

    Managed components are started in creation order and stopped in reverse
    order, so dependencies (created first) start first and shut down last.
    Register or resolve dependencies before the components that depend on them.
    """

    def __init__(self) -> None:
        self._instances: dict[type[Any], Any] = {}
        self._factories: dict[type[Any], Factory] = {}
        self._transient: set[type[Any]] = set()
        self._managed: list[Managed] = []
        self._started_components: list[Managed] = []
        self._started = False

    def register(self, contract: type[Any], implementation: Any) -> None:
        """Bind a pre-constructed instance to a contract."""
        self._assert_registrable()
        # Re-registration replaces all previous registration state.
        self._factories.pop(contract, None)
        self._transient.discard(contract)
        self._instances[contract] = implementation
        self._manage(implementation)

    def register_factory(
        self,
        contract: type[Any],
        factory: Factory,
        *,
        singleton: bool = True,
    ) -> None:
        """Bind an explicit factory to a contract.

        ``singleton`` scopes the created instance to this container; transient
        factories create a new instance on every resolve.

        Re-registration completely replaces previous registration state:
        a cached singleton is evicted and any stale transient scope is cleared.
        """
        self._assert_registrable()
        # Re-registration replaces the previous factory, evicts any cached
        # singleton, and clears stale scope metadata.
        self._instances.pop(contract, None)
        self._transient.discard(contract)
        self._factories[contract] = factory
        if not singleton:
            self._transient.add(contract)

    def resolve(self, contract: type[Any]) -> Any:
        """Resolve the implementation bound to a contract."""
        if contract in self._instances:
            return self._instances[contract]
        factory = self._factories.get(contract)
        if factory is None:
            raise RegistryError(
                f"no implementation registered for {contract.__name__}"
            )
        if contract in self._transient:
            return factory(self)
        instance = factory(self)
        self._instances[contract] = instance
        self._manage(instance)
        return instance

    def start(self) -> None:
        """Start all managed components in creation order.

        Lazy resolution during startup may start a component immediately;
        the startup loop never starts a component more than once.
        """
        if self._started:
            raise RegistryError("container already started")
        self._started = True
        for component in list(self._managed):
            if _contains(self._started_components, component):
                continue
            self._started_components.append(component)
            component.start()

    def shutdown(self) -> None:
        """Stop all managed components in reverse creation order."""
        if not self._started:
            return
        self._started = False
        for component in reversed(self._managed):
            if not _contains(self._started_components, component):
                continue
            component.stop()
        self._started_components.clear()

    def _manage(self, component: object) -> None:
        if isinstance(component, Managed):
            # A managed instance is managed exactly once, even when it is
            # registered or resolved under multiple contracts.
            if _contains(self._managed, component):
                return
            self._managed.append(component)
            if self._started:
                self._started_components.append(component)
                component.start()

    def _assert_registrable(self) -> None:
        if self._started:
            raise RegistryError(
                "cannot register after the container has started"
            )


def _contains(components: list[Managed], target: Managed) -> bool:
    """True if ``target`` is already present by identity."""
    return any(component is target for component in components)
