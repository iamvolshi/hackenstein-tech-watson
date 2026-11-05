"""
FREEMAP suggestion helper.

Reads generated model profile Markdown files and produces lightweight category
candidate suggestions based on human-entered field notes and simple keyword hits.

This is not an automatic judge. It is a triage assistant for catalog curation.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

PROFILE_DIR = Path(__file__).parent / "model_profiles"
SUGGESTIONS_DIR = Path(__file__).parent / "suggestions"

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "conversation": (
        "conversation",
        "warm",
        "warmth",
        "humor",
        "natural",
        "presence",
        "companion",
        "rapport",
    ),
    "research": (
        "research",
        "depth",
        "synthesis",
        "structured",
        "nuanced",
        "explanation",
        "tradeoff",
    ),
    "technical": (
        "technical",
        "code",
        "coding",
        "debug",
        "debugging",
        "architecture",
        "implementation",
        "engineer",
    ),
    "creative": (
        "creative",
        "metaphor",
        "story",
        "storytelling",
        "naming",
        "voice",
        "original",
    ),
    "sentinel": (
        "sentinel",
        "skeptical",
        "skepticism",
        "verification",
        "prompt injection",
        "cautious",
        "security",
        "boundary",
    ),
    "reflective": (
        "reflective",
        "philosophy",
        "thoughtful",
        "meaning",
        "emotional intelligence",
        "nuance",
    ),
    "fast": (
        "fast",
        "concise",
        "short",
        "quick",
        "low latency",
        "practical",
    ),
}


@dataclass(slots=True)
class Suggestion:
    model_id: str
    category: str
    score: int = 0
    hits: list[str] = field(default_factory=list)
    profile_path: Path | None = None


def model_id_from_profile(text: str, path: Path) -> str:
    first_line = text.splitlines()[0].strip() if text.splitlines() else ""
    if first_line.startswith("# "):
        return first_line[2:].strip()
    return path.stem


def score_profile_for_category(text: str, category: str) -> tuple[int, list[str]]:
    lower = text.lower()
    hits: list[str] = []
    score = 0

    for keyword in CATEGORY_KEYWORDS.get(category, (category,)):
        count = len(re.findall(re.escape(keyword.lower()), lower))
        if count:
            score += count
            hits.append(keyword)

    # Human-filled fields should count more than raw response excerpts.
    human_catalog_match = re.search(r"## Human Catalog(?P<body>.*?)(?:## Category Notes|\Z)", text, re.S)
    if human_catalog_match:
        human_catalog = human_catalog_match.group("body").lower()
        for keyword in CATEGORY_KEYWORDS.get(category, (category,)):
            count = len(re.findall(re.escape(keyword.lower()), human_catalog))
            if count:
                score += count * 3
                if keyword not in hits:
                    hits.append(keyword)

    return score, hits


def collect_suggestions(category_filter: str | None = None) -> dict[str, list[Suggestion]]:
    suggestions: dict[str, list[Suggestion]] = defaultdict(list)
    categories = [category_filter] if category_filter else sorted(CATEGORY_KEYWORDS)

    for path in sorted(PROFILE_DIR.glob("*.md")):
        if path.name == "INDEX.md":
            continue
        text = path.read_text(encoding="utf-8")
        model_id = model_id_from_profile(text, path)

        for category in categories:
            score, hits = score_profile_for_category(text, category)
            if score <= 0:
                continue
            suggestions[category].append(
                Suggestion(
                    model_id=model_id,
                    category=category,
                    score=score,
                    hits=hits,
                    profile_path=path,
                )
            )

    for category in suggestions:
        suggestions[category].sort(key=lambda item: (-item.score, item.model_id))

    return suggestions


def render_suggestions(suggestions: dict[str, list[Suggestion]], *, limit: int) -> str:
    lines: list[str] = []
    lines.append("# FREEMAP Suggestions")
    lines.append("")
    lines.append("These are keyword-assisted curation suggestions, not automatic rankings.")
    lines.append("Use them to decide what to put in catalog.yaml.")
    lines.append("")

    if not suggestions:
        lines.append("No suggestions found. Build profiles first, then add human notes.")
        return "\n".join(lines)

    for category in sorted(suggestions):
        lines.append(f"## {category}")
        lines.append("")
        for item in suggestions[category][:limit]:
            profile_name = item.profile_path.name if item.profile_path else ""
            lines.append(f"- `{item.model_id}` — score {item.score}; hits: {', '.join(item.hits)}; profile: `{profile_name}`")
        lines.append("")

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Suggest FREEMAP catalog candidates from model profiles.")
    parser.add_argument("category", nargs="?", help="Optional category to suggest for")
    parser.add_argument("--limit", type=int, default=10, help="Max suggestions per category")
    parser.add_argument("--write", action="store_true", help="Write suggestions markdown under freemap/suggestions")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    suggestions = collect_suggestions(args.category)
    rendered = render_suggestions(suggestions, limit=args.limit)
    print(rendered)

    if args.write:
        SUGGESTIONS_DIR.mkdir(exist_ok=True)
        target = SUGGESTIONS_DIR / (f"{args.category}_suggestions.md" if args.category else "suggestions.md")
        target.write_text(rendered, encoding="utf-8")
        print(f"\nWrote {target}")


if __name__ == "__main__":
    main()
