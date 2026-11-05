"""
FREEMAP catalog lookup helper.

Reads freemap/catalog.yaml and returns category routing choices for TRUST Balancer.
This module does not call models. It only resolves field-guide data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CATALOG_PATH = Path(__file__).parent / "catalog.yaml"
DEFAULT_MODEL = "openrouter/free"


@dataclass(slots=True)
class FreemapRoute:
    category: str
    primary: str = DEFAULT_MODEL
    fallback: list[str] = field(default_factory=lambda: [DEFAULT_MODEL])
    avoid: list[str] = field(default_factory=list)
    selection_notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "primary": self.primary,
            "fallback": self.fallback,
            "avoid": self.avoid,
            "selection_notes": self.selection_notes,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class FreemapCatalog:
    version: str = "0.1.0"
    policy: str = "free_first"
    categories: dict[str, Any] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def lookup(self, category: str, *, default_model: str = DEFAULT_MODEL) -> FreemapRoute:
        key = str(category or "").strip().lower()
        category_data = self.categories.get(key) or {}
        primary = category_data.get("primary") or default_model
        fallback = list(category_data.get("fallback") or [])
        if not fallback:
            fallback = [default_model]

        return FreemapRoute(
            category=key or "general",
            primary=str(primary),
            fallback=[str(item) for item in fallback],
            avoid=[str(item) for item in category_data.get("avoid") or []],
            selection_notes=[str(item) for item in category_data.get("selection_notes") or []],
            metadata={
                "policy": self.policy,
                "description": category_data.get("description"),
                "catalog_version": self.version,
            },
        )

    def best_model_for(self, category: str, *, default_model: str = DEFAULT_MODEL) -> str:
        return self.lookup(category, default_model=default_model).primary


def load_catalog(path: Path | str = CATALOG_PATH) -> FreemapCatalog:
    catalog_path = Path(path)
    if not catalog_path.exists():
        return FreemapCatalog(metadata={"missing_catalog": str(catalog_path)})

    with open(catalog_path, "r", encoding="utf-8") as f:
        payload = yaml.safe_load(f) or {}

    return FreemapCatalog(
        version=str(payload.get("version") or "0.1.0"),
        policy=str(payload.get("policy") or "free_first"),
        categories=dict(payload.get("categories") or {}),
        models=dict(payload.get("models") or {}),
        metadata={
            "updated": payload.get("updated"),
            "notes": payload.get("notes") or [],
            "path": str(catalog_path),
        },
    )


def lookup_model(category: str, *, default_model: str = DEFAULT_MODEL) -> str:
    return load_catalog().best_model_for(category, default_model=default_model)


if __name__ == "__main__":
    catalog = load_catalog()
    for category in sorted(catalog.categories):
        route = catalog.lookup(category)
        print(f"{category}: {route.primary} | fallback={route.fallback}")
