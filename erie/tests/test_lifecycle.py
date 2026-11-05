"""Tests for container lifecycle management."""

import pytest

from erie.core import Container, RegistryError


class Alpha:
    """Test contract."""


class Beta:
    """Test contract."""


class ManagedService(Alpha, Beta):
    """A managed component that records lifecycle events."""

    def __init__(self, events: list[str], name: str) -> None:
        self._events = events
        self._name = name

    def start(self) -> None:
        self._events.append(f"start:{self._name}")

    def stop(self) -> None:
        self._events.append(f"stop:{self._name}")


def test_start_and_shutdown_in_reverse_order() -> None:
    events: list[str] = []
    container = Container()
    container.register(Alpha, ManagedService(events, "alpha"))
    container.register(Beta, ManagedService(events, "beta"))

    container.start()
    container.shutdown()

    assert events == ["start:alpha", "start:beta", "stop:beta", "stop:alpha"]


def test_factory_singleton_is_lifecycle_managed() -> None:
    events: list[str] = []
    container = Container()
    container.register_factory(
        Alpha,
        lambda _registry: ManagedService(events, "alpha"),
    )

    container.resolve(Alpha)
    container.start()
    container.shutdown()

    assert events == ["start:alpha", "stop:alpha"]


def test_resolve_after_start_auto_starts_singleton() -> None:
    events: list[str] = []
    container = Container()
    container.register_factory(
        Alpha,
        lambda _registry: ManagedService(events, "alpha"),
    )

    container.start()
    container.resolve(Alpha)
    container.shutdown()

    assert events == ["start:alpha", "stop:alpha"]


def test_register_after_start_raises() -> None:
    container = Container()
    container.start()

    with pytest.raises(RegistryError):
        container.register(Alpha, ManagedService([], "alpha"))


def test_double_start_raises() -> None:
    container = Container()
    container.start()

    with pytest.raises(RegistryError):
        container.start()


def test_shutdown_before_start_is_noop() -> None:
    events: list[str] = []
    container = Container()
    container.register(Alpha, ManagedService(events, "alpha"))

    container.shutdown()

    assert events == []


def test_same_instance_under_multiple_contracts_started_once() -> None:
    """Issue 6: a managed instance registered under several contracts gets
    exactly one start and one stop."""
    events: list[str] = []
    container = Container()
    service = ManagedService(events, "service")

    container.register(Alpha, service)
    container.register(Beta, service)

    container.start()
    container.shutdown()

    assert events == ["start:service", "stop:service"]


def test_lazy_resolution_during_start_not_double_started() -> None:
    """Issue 7: a component resolved lazily inside another component's
    start() must not be started again by the startup loop."""

    class LazyB(Alpha):
        def __init__(self, events: list[str]) -> None:
            self._events = events

        def start(self) -> None:
            self._events.append("start:B")

        def stop(self) -> None:
            self._events.append("stop:B")

    class LazyA(Beta):
        def __init__(self, events: list[str], container: Container) -> None:
            self._events = events
            self._container = container

        def start(self) -> None:
            self._events.append("start:A")
            self._container.resolve(Alpha)

        def stop(self) -> None:
            self._events.append("stop:A")

    events: list[str] = []
    container = Container()
    container.register(Beta, LazyA(events, container))
    container.register_factory(Alpha, lambda _reg: LazyB(events))

    container.start()
    container.shutdown()

    assert events == ["start:A", "start:B", "stop:B", "stop:A"]


def test_factory_reregistration_transient_to_singleton() -> None:
    """Issue 8: re-registering a contract replaces all previous state;
    transient -> singleton actually changes resolution behavior."""

    class Counter:
        def __init__(self) -> None:
            self.calls = 0

        def __call__(self, _registry: object) -> ManagedService:
            self.calls += 1
            return ManagedService([], f"svc-{self.calls}")

    counter = Counter()
    container = Container()

    container.register_factory(Alpha, counter, singleton=False)
    first = container.resolve(Alpha)
    second = container.resolve(Alpha)
    assert first is not second
    assert counter.calls == 2

    container.register_factory(Alpha, counter, singleton=True)
    one = container.resolve(Alpha)
    two = container.resolve(Alpha)
    assert one is two
    assert counter.calls == 3


def test_factory_reregistration_evicts_cached_singleton() -> None:
    """Issue 8: re-registering a singleton contract evicts the cached
    instance so the new factory actually runs."""

    class Counter:
        def __init__(self) -> None:
            self.calls = 0

        def __call__(self, _registry: object) -> ManagedService:
            self.calls += 1
            return ManagedService([], f"svc-{self.calls}")

    counter = Counter()
    container = Container()

    container.register_factory(Alpha, counter)
    first = container.resolve(Alpha)
    assert counter.calls == 1

    container.register_factory(Alpha, counter)
    second = container.resolve(Alpha)
    assert first is not second
    assert counter.calls == 2
