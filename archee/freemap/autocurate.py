"""
FREEMAP autocuration workflow.

Runs the FREEMAP toolchain in order and produces curation artifacts.
It does not automatically modify catalog.yaml. Human approval remains required.

Workflow:
    1. run_freemap.py       -> free model discovery + raw results
    2. build_profiles.py    -> per-model field guide stubs
    3. suggest_models.py    -> keyword-assisted category candidates
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FREEMAP_DIR = Path(__file__).resolve().parent


def run_step(command: list[str]) -> None:
    print("\n$ " + " ".join(command))
    subprocess.run(command, cwd=ROOT, check=True)


def latest_raw_results() -> Path | None:
    results_dir = FREEMAP_DIR / "results"
    candidates = sorted(results_dir.glob("raw_results_*.jsonl"))
    return candidates[-1] if candidates else None


def autocurate(args: argparse.Namespace) -> None:
    python = sys.executable

    run_command = [python, "freemap/run_freemap.py"]
    if args.all:
        run_command.append("--all")
    if args.limit_models is not None:
        run_command.extend(["--limit-models", str(args.limit_models)])
    if args.limit_prompts is not None:
        run_command.extend(["--limit-prompts", str(args.limit_prompts)])
    if args.max_tokens is not None:
        run_command.extend(["--max-tokens", str(args.max_tokens)])
    if args.sleep is not None:
        run_command.extend(["--sleep", str(args.sleep)])

    run_step(run_command)

    raw_results = latest_raw_results()
    if not raw_results:
        raise RuntimeError("No raw results found after FREEMAP run")

    run_step([python, "freemap/build_profiles.py", str(raw_results)])

    suggest_command = [python, "freemap/suggest_models.py", "--write"]
    if args.category:
        suggest_command.insert(2, args.category)
    if args.suggestion_limit is not None:
        suggest_command.extend(["--limit", str(args.suggestion_limit)])

    run_step(suggest_command)

    print("\nFREEMAP autocuration complete.")
    print("Review:")
    print("  freemap/model_profiles/")
    print("  freemap/suggestions/")
    print("Then update catalog.yaml manually or with assign_model.py.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the FREEMAP curation pipeline.")
    parser.add_argument("category", nargs="?", help="Optional category for suggestions")
    parser.add_argument("--all", action="store_true", help="Run against all discovered free models")
    parser.add_argument("--limit-models", type=int, default=None, help="Only test the first N free models")
    parser.add_argument("--limit-prompts", type=int, default=None, help="Only run the first N prompts")
    parser.add_argument("--max-tokens", type=int, default=None, help="Max tokens per response")
    parser.add_argument("--sleep", type=float, default=None, help="Sleep between models")
    parser.add_argument("--suggestion-limit", type=int, default=10, help="Max suggestions per category")
    return parser.parse_args()


if __name__ == "__main__":
    autocurate(parse_args())
