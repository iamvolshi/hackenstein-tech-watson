"""
FREEMAP catalog assignment CLI.

Use this after reviewing model profiles to update freemap/catalog.yaml without
hand-editing YAML every time.

Examples:
    python freemap/assign_model.py technical openrouter/example:free --primary
    python freemap/assign_model.py research openrouter/example:free --fallback
    python freemap/assign_model.py fast openrouter/example:free --avoid
    python freemap/assign_model.py technical openrouter/example:free --strength code --weakness verbose --feels-like engineer
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

CATALOG_PATH = Path(__file__).parent / "catalog.yaml"


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"catalog not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_catalog(catalog: dict[str, Any], path: Path = CATALOG_PATH) -> None:
    catalog["updated"] = datetime.now(timezone.utc).isoformat()
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(catalog, f, sort_keys=False, allow_unicode=True)


def ensure_category(catalog: dict[str, Any], category: str) -> dict[str, Any]:
    categories = catalog.setdefault("categories", {})
    if category not in categories:
        categories[category] = {
            "description": "",
            "primary": None,
            "fallback": [],
            "avoid": [],
            "selection_notes": [],
        }
    data = categories[category]
    data.setdefault("primary", None)
    data.setdefault("fallback", [])
    data.setdefault("avoid", [])
    data.setdefault("selection_notes", [])
    return data


def ensure_model(catalog: dict[str, Any], model_id: str) -> dict[str, Any]:
    models = catalog.setdefault("models", {})
    if model_id not in models:
        models[model_id] = {
            "strengths": [],
            "weaknesses": [],
            "feels_like": [],
            "best_for": [],
            "avoid_for": [],
            "notes": [],
        }
    data = models[model_id]
    for key in ("strengths", "weaknesses", "feels_like", "best_for", "avoid_for", "notes"):
        data.setdefault(key, [])
    return data


def add_unique(items: list[Any], value: Any) -> None:
    if value is None:
        return
    if isinstance(value, str) and not value.strip():
        return
    if value not in items:
        items.append(value)


def assign(args: argparse.Namespace) -> None:
    catalog = load_catalog()
    category = args.category.strip().lower()
    model_id = args.model.strip()

    category_data = ensure_category(catalog, category)
    model_data = ensure_model(catalog, model_id)

    if args.primary:
        category_data["primary"] = model_id
        add_unique(model_data["best_for"], category)

    if args.fallback:
        add_unique(category_data["fallback"], model_id)
        add_unique(model_data["best_for"], category)

    if args.avoid:
        add_unique(category_data["avoid"], model_id)
        add_unique(model_data["avoid_for"], category)

    for item in args.strength or []:
        add_unique(model_data["strengths"], item)

    for item in args.weakness or []:
        add_unique(model_data["weaknesses"], item)

    for item in args.feels_like or []:
        add_unique(model_data["feels_like"], item)

    for item in args.note or []:
        add_unique(model_data["notes"], item)
        add_unique(category_data["selection_notes"], f"{model_id}: {item}")

    save_catalog(catalog)
    print(f"Updated catalog: {category} -> {model_id}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assign a model into the FREEMAP routing catalog.")
    parser.add_argument("category", help="conversation | research | technical | creative | sentinel | reflective | fast")
    parser.add_argument("model", help="OpenRouter model id, usually a free model id")
    parser.add_argument("--primary", action="store_true", help="Set as primary model for this category")
    parser.add_argument("--fallback", action="store_true", help="Add as fallback model for this category")
    parser.add_argument("--avoid", action="store_true", help="Mark as avoided for this category")
    parser.add_argument("--strength", action="append", help="Add a model strength")
    parser.add_argument("--weakness", action="append", help="Add a model weakness")
    parser.add_argument("--feels-like", action="append", help="Add a temperament / feels-like note")
    parser.add_argument("--note", action="append", help="Add a freeform note")
    return parser.parse_args()


if __name__ == "__main__":
    assign(parse_args())
