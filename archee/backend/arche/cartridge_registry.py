"""Engine-owned cartridge registry.

The registry is ARCHEngine's boundary for knowing which cartridges are available
and for resolving a cartridge id into its descriptor. It holds meaning-bearing
descriptors but contains no persona behavior, no model calls, and no transport.

ARCHEngine = machinery.
Cartridge = meaning.
The registry is the seam between them.
"""

from __future__ import annotations

from .cartridge import CartridgeDescriptor


class CartridgeRegistryError(ValueError):
    """Base class for engine-owned cartridge registry errors."""


class UnknownCartridgeError(CartridgeRegistryError):
    """Raised when a cartridge id is not registered."""


class CartridgeUnavailableError(CartridgeRegistryError):
    """Raised when a registered cartridge is inactive/unavailable."""


def _normalize_id(cartridge_id: str | None) -> str:
    if cartridge_id is None:
        return ""
    return str(cartridge_id).strip().lower()


class CartridgeRegistry:
    """In-memory registry of available cartridge descriptors."""

    def __init__(self) -> None:
        self._cartridges: dict[str, CartridgeDescriptor] = {}

    def register(
        self,
        cartridge: CartridgeDescriptor,
        *,
        replace: bool = False,
    ) -> CartridgeDescriptor:
        """Register a cartridge descriptor under its normalized id."""
        cartridge_id = _normalize_id(cartridge.id)
        if not cartridge_id:
            raise CartridgeRegistryError("cartridge id is required")
        if cartridge_id in self._cartridges and not replace:
            raise CartridgeRegistryError(f"cartridge already registered: {cartridge_id!r}")
        self._cartridges[cartridge_id] = cartridge
        return cartridge

    def available_ids(self, *, active_only: bool = True) -> tuple[str, ...]:
        """Return registered cartridge ids, active ones only by default."""
        ids = [
            cartridge_id
            for cartridge_id, cartridge in self._cartridges.items()
            if cartridge.active or not active_only
        ]
        return tuple(sorted(ids))

    def is_available(self, cartridge_id: str) -> bool:
        """Return whether a cartridge id is registered and active."""
        cartridge = self._cartridges.get(_normalize_id(cartridge_id))
        return cartridge is not None and cartridge.active

    def select(self, cartridge_id: str) -> CartridgeDescriptor:
        """Resolve a cartridge id into its descriptor.

        Raises UnknownCartridgeError for ids that are not registered and
        CartridgeUnavailableError for registered but inactive cartridges.
        """
        normalized = _normalize_id(cartridge_id)
        if not normalized:
            raise UnknownCartridgeError("cartridge id is required")
        cartridge = self._cartridges.get(normalized)
        if cartridge is None:
            raise UnknownCartridgeError(f"unknown cartridge id: {cartridge_id!r}")
        if not cartridge.active:
            raise CartridgeUnavailableError(f"cartridge unavailable: {cartridge_id!r}")
        return cartridge


def default_cartridge_registry() -> CartridgeRegistry:
    """Return a registry seeded with the engine's default cartridge slot."""
    registry = CartridgeRegistry()
    registry.register(CartridgeDescriptor(id="brunel", name="Brunel"))
    return registry
