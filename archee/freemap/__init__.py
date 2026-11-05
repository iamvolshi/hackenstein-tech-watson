"""
FREEMAP package surface.

FREEMAP owns model field-guide catalog loading and human-reviewed routing hints.
It does not select runtime authority, call models for production turns, or edit
its catalog autonomously.
"""

from .catalog_loader import (
    CATALOG_PATH,
    DEFAULT_MODEL,
    FreemapCatalog,
    FreemapRoute,
    load_catalog,
    lookup_model,
)

__all__ = [
    "CATALOG_PATH",
    "DEFAULT_MODEL",
    "FreemapCatalog",
    "FreemapRoute",
    "load_catalog",
    "lookup_model",
]
