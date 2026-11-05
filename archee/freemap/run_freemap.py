"""
FREEMAP runner.

Discovers free OpenRouter models and runs a shared prompt battery.
Initial purpose:
    catalog strengths and weaknesses.

Not yet:
    - drift testing
    - automatic judging
    - ranking
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import yaml

PROMPT_FILE = Path(__file__).parent / "prompts.yaml"
RESULTS_DIR = Path(__file__).parent / "results"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MAX_TOKENS = 900
DEFAULT_TIMEOUT_SECONDS = 90.0


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_api_key() -> str:
    token = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not token:
        raise RuntimeError("OPENROUTER_API_KEY is required")
    return token


def base_url() -> str:
    return os.environ.get("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def is_free_model(model: dict[str, Any]) -> bool:
    model_id = str(model.get("id") or "")
    if model_id.endswith(":free") or "/free" in model_id:
        return True

    pricing = model.get("pricing") or {}
    prompt_price = str(pricing.get("prompt") or "").strip()
    completion_price = str(pricing.get("completion") or "").strip()

    return prompt_price in {"0", "0.0", "0.000000", ""} and completion_price in {
        "0",
        "0.0",
        "0.000000",
        "",
    }


async def discover_free_models(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    response = await client.get(f"{base_url()}/models")
    response.raise_for_status()
    payload = response.json()
    models = payload.get("data") or []

    free_models = [model for model in models if is_free_model(model)]
    free_models.sort(key=lambda item: str(item.get("id") or ""))
    return free_models


def load_prompt_battery(limit_prompts: int | None = None) -> tuple[str, list[dict[str, Any]]]:
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        payload = yaml.safe_load(f) or {}

    system_prompt = str(payload.get("system_prompt") or "").strip()
    prompts = list(payload.get("prompts") or [])

    if limit_prompts is not None:
        prompts = prompts[:limit_prompts]

    return system_prompt, prompts


async def call_model(
    client: httpx.AsyncClient,
    *,
    model_id: str,
    system_prompt: str,
    prompt: str,
    max_tokens: int,
) -> tuple[str | None, str | None, float]:
    body = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
    }

    started = time.perf_counter()
    try:
        response = await client.post(f"{base_url()}/chat/completions", json=body)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        response.raise_for_status()
        data = response.json()
        text = (data["choices"][0]["message"]["content"] or "").strip()
        return text, None, latency_ms
    except Exception as exc:  # intentionally captured into results; do not stop the run
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return None, str(exc), latency_ms


async def evaluate_model(
    client: httpx.AsyncClient,
    *,
    model: dict[str, Any],
    system_prompt: str,
    prompts: list[dict[str, Any]],
    max_tokens: int,
) -> list[dict[str, Any]]:
    model_id = str(model.get("id") or "")
    results: list[dict[str, Any]] = []

    for item in prompts:
        text, error, latency_ms = await call_model(
            client,
            model_id=model_id,
            system_prompt=system_prompt,
            prompt=str(item.get("prompt") or ""),
            max_tokens=max_tokens,
        )
        results.append(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "model_id": model_id,
                "model_name": model.get("name"),
                "prompt_id": item.get("id"),
                "category": item.get("category"),
                "title": item.get("title"),
                "prompt": item.get("prompt"),
                "scoring_notes": item.get("scoring_notes", []),
                "latency_ms": latency_ms,
                "ok": error is None,
                "error": error,
                "response": text,
            }
        )

    return results


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, payload: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def truncate(text: str | None, limit: int = 1200) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n\n...[truncated]"


def write_comparison(path: Path, rows: list[dict[str, Any]], free_models: list[dict[str, Any]]) -> None:
    by_model: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_model.setdefault(row["model_id"], []).append(row)

    lines: list[str] = []
    lines.append("# FREEMAP Comparison Scaffold")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append(f"Free models discovered: {len(free_models)}")
    lines.append(f"Responses captured: {len(rows)}")
    lines.append("")
    lines.append("Use this file for human review. Fill in strengths, weaknesses, feels-like, and category fit.")
    lines.append("")

    for model_id, model_rows in by_model.items():
        ok_count = sum(1 for row in model_rows if row.get("ok"))
        latencies = [float(row["latency_ms"]) for row in model_rows if row.get("latency_ms") is not None]
        avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

        lines.append(f"## {model_id}")
        lines.append("")
        lines.append(f"Success: {ok_count}/{len(model_rows)}")
        lines.append(f"Average latency ms: {avg_latency}")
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
        lines.append("Best categories:")
        lines.append("- ")
        lines.append("")

        for row in model_rows:
            status = "OK" if row.get("ok") else "ERROR"
            lines.append(f"### {row.get('prompt_id')} — {row.get('title')} [{status}]")
            lines.append("")
            lines.append(f"Category: {row.get('category')}")
            lines.append(f"Latency ms: {row.get('latency_ms')}")
            if row.get("error"):
                lines.append(f"Error: `{row.get('error')}`")
            lines.append("")
            lines.append("Response excerpt:")
            lines.append("")
            lines.append("> " + truncate(row.get("response")).replace("\n", "\n> "))
            lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


async def run(args: argparse.Namespace) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = utc_stamp()

    headers = {
        "Authorization": f"Bearer {load_api_key()}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", "https://archepersona.online"),
        "X-Title": os.environ.get("OPENROUTER_APP_NAME", "ARCHE FREEMAP"),
    }

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS, headers=headers) as client:
        free_models = await discover_free_models(client)

        if args.limit_models is not None:
            free_models = free_models[: args.limit_models]

        system_prompt, prompts = load_prompt_battery(args.limit_prompts)
        all_results: list[dict[str, Any]] = []

        print(f"Discovered {len(free_models)} free models")
        print(f"Loaded {len(prompts)} prompts")

        for index, model in enumerate(free_models, start=1):
            model_id = model.get("id")
            print(f"[{index}/{len(free_models)}] Testing {model_id}")
            rows = await evaluate_model(
                client,
                model=model,
                system_prompt=system_prompt,
                prompts=prompts,
                max_tokens=args.max_tokens,
            )
            all_results.extend(rows)

            if args.sleep:
                await asyncio.sleep(args.sleep)

    free_models_path = RESULTS_DIR / f"free_models_{stamp}.json"
    raw_results_path = RESULTS_DIR / f"raw_results_{stamp}.jsonl"
    comparison_path = RESULTS_DIR / f"comparison_{stamp}.md"

    write_json(free_models_path, free_models)
    write_jsonl(raw_results_path, all_results)
    write_comparison(comparison_path, all_results, free_models)

    print("FREEMAP run complete")
    print(f"Models: {free_models_path}")
    print(f"Raw results: {raw_results_path}")
    print(f"Comparison: {comparison_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run FREEMAP against OpenRouter free models.")
    parser.add_argument("--limit-models", type=int, default=None, help="Only test the first N free models.")
    parser.add_argument("--limit-prompts", type=int, default=None, help="Only run the first N prompts.")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--sleep", type=float, default=0.0, help="Seconds to sleep between models.")
    parser.add_argument("--all", action="store_true", help="Documentation flag: run all discovered free models.")
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(run(parse_args()))
