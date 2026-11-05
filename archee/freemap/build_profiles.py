"""
Build FREEMAP model profile stubs from a raw_results JSONL file.

This does not judge models automatically. It organizes captured responses into
human-editable profile files so strengths, weaknesses, and category fit can be
cataloged by hand.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESULTS_DIR = Path(__file__).parent / "results"
PROFILE_DIR = Path(__file__).parent / "model_profiles"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip())
    slug = slug.strip("-").lower()
    return slug or "unknown-model"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def latest_raw_results() -> Path:
    candidates = sorted(RESULTS_DIR.glob("raw_results_*.jsonl"))
    if not candidates:
        raise FileNotFoundError("No raw_results_*.jsonl files found under freemap/results")
    return candidates[-1]


def excerpt(text: str | None, limit: int = 900) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n\n...[truncated]"


def build_profile(model_id: str, rows: list[dict[str, Any]]) -> str:
    ok_count = sum(1 for row in rows if row.get("ok"))
    latencies = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None
    categories = sorted({str(row.get("category")) for row in rows if row.get("category")})

    lines: list[str] = []
    lines.append(f"# {model_id}")
    lines.append("")
    lines.append("## FREEMAP Profile")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append(f"Responses captured: {len(rows)}")
    lines.append(f"Successful responses: {ok_count}/{len(rows)}")
    lines.append(f"Average latency ms: {avg_latency}")
    lines.append(f"Categories tested: {', '.join(categories)}")
    lines.append("")
    lines.append("## Human Catalog")
    lines.append("")
    lines.append("Strengths:")
    lines.append("- ")
    lines.append("")
    lines.append("Weaknesses:")
    lines.append("- ")
    lines.append("")
    lines.append("Feels like:")
    lines.append("- ")
    lines.append("")
    lines.append("Best fit:")
    lines.append("- ")
    lines.append("")
    lines.append("Avoid for:")
    lines.append("- ")
    lines.append("")
    lines.append("Notes:")
    lines.append("- ")
    lines.append("")
    lines.append("## Category Notes")
    lines.append("")

    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_category[str(row.get("category") or "uncategorized")].append(row)

    for category, category_rows in sorted(by_category.items()):
        lines.append(f"### {category}")
        lines.append("")
        lines.append("Observed strengths:")
        lines.append("- ")
        lines.append("")
        lines.append("Observed weaknesses:")
        lines.append("- ")
        lines.append("")

        for row in category_rows:
            status = "OK" if row.get("ok") else "ERROR"
            lines.append(f"#### {row.get('prompt_id')} — {row.get('title')} [{status}]")
            lines.append("")
            lines.append(f"Latency ms: {row.get('latency_ms')}")
            if row.get("error"):
                lines.append(f"Error: `{row.get('error')}`")
            lines.append("")
            lines.append("Response excerpt:")
            lines.append("")
            rendered = excerpt(row.get("response")).replace("\n", "\n> ")
            lines.append("> " + rendered)
            lines.append("")

    return "\n".join(lines)


def write_index(grouped: dict[str, list[dict[str, Any]]]) -> None:
    lines: list[str] = []
    lines.append("# FREEMAP Model Profiles")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append("")
    lines.append("These are human-editable field notes. They are not automatic rankings.")
    lines.append("")

    for model_id in sorted(grouped):
        filename = slugify(model_id) + ".md"
        rows = grouped[model_id]
        ok_count = sum(1 for row in rows if row.get("ok"))
        lines.append(f"- [{model_id}]({filename}) — {ok_count}/{len(rows)} successful responses")

    (PROFILE_DIR / "INDEX.md").write_text("\n".join(lines), encoding="utf-8")


def build_profiles(raw_results_path: Path) -> None:
    rows = load_jsonl(raw_results_path)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in rows:
        grouped[str(row.get("model_id") or "unknown-model")].append(row)

    PROFILE_DIR.mkdir(exist_ok=True)

    for model_id, model_rows in grouped.items():
        path = PROFILE_DIR / f"{slugify(model_id)}.md"
        path.write_text(build_profile(model_id, model_rows), encoding="utf-8")

    write_index(grouped)

    print(f"Built {len(grouped)} model profiles in {PROFILE_DIR}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build FREEMAP model profiles from raw results.")
    parser.add_argument(
        "raw_results",
        nargs="?",
        help="Path to raw_results_*.jsonl. Defaults to latest under freemap/results.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    raw_path = Path(args.raw_results) if args.raw_results else latest_raw_results()
    build_profiles(raw_path)
