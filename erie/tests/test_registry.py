"""Tests for the component registry contract and container resolution."""

import pytest

from erie.core import ComponentRegistry, Container, RegistryError


class Model:
    """Test contract."""


class Engine:
    """Test contract."""

    def __init__(self, model: Model) -> None:
        self.model = model


def test_resolve_registered_instance() -> None:
    container = Container()
    model = Model()
    container.register(Model, model)

    assert container.resolve(Model) is model


def test_resolve_unregistered_contract_raises() -> None:
    container = Container()

    with pytest.raises(RegistryError):
        container.resolve(Model)


def test_factory_resolves_dependencies() -> None:
    container = Container()
    model = Model()
    container.register(Model, model)
    container.register_factory(
        Engine,
        lambda registry: Engine(registry.resolve(Model)),
    )

    engine = container.resolve(Engine)

    assert engine.model is model


def test_singleton_factory_caches_instance() -> None:
    container = Container()
    container.register_factory(Engine, lambda _registry: Engine(Model()))

    assert container.resolve(Engine) is container.resolve(Engine)


def test_transient_factory_creates_new_instance() -> None:
    container = Container()
    container.register_factory(
        Engine,
        lambda _registry: Engine(Model()),
        singleton=False,
    )

    assert container.resolve(Engine) is not container.resolve(Engine)


def test_registry_contract_is_satisfied() -> None:
    container = Container()

    assert isinstance(container, ComponentRegistry)


def test_containers_are_isolated() -> None:
    first = Container()
    second = Container()
    model = Model()
    first.register(Model, model)

    assert first.resolve(Model) is model
    with pytest.raises(RegistryError):
        second.resolve(Model)
