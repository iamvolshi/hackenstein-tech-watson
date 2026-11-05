from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from peep.adapter import ExecutionAdapter
from peep.aider_adapter import AiderAdapter
from peep.amp_adapter import AmpAdapter
from peep.claude_code_adapter import ClaudeCodeAdapter
from peep.codex_adapter import CodexAdapter
from peep.cursor_adapter import CursorAdapter
from peep.gemini_cli_adapter import GeminiCLIAdapter
from peep.opencode_adapter import OpenCodeAdapter

type BuilderAdapterType = type[ExecutionAdapter]


@dataclass(frozen=True, slots=True)
class BuilderDefinition:
    name: str
    executable: str
    adapter_type: BuilderAdapterType
    contract_stdin: bool = True


BUILDERS: tuple[BuilderDefinition, ...] = (
    BuilderDefinition(
        "opencode", "opencode", OpenCodeAdapter, contract_stdin=True
    ),
    BuilderDefinition("codex", "codex", CodexAdapter, contract_stdin=True),
    BuilderDefinition(
        "claude", "claude", ClaudeCodeAdapter, contract_stdin=True
    ),
    BuilderDefinition(
        "gemini", "gemini", GeminiCLIAdapter, contract_stdin=True
    ),
    BuilderDefinition(
        "cursor", "cursor", CursorAdapter, contract_stdin=True
    ),
    BuilderDefinition("aider", "aider", AiderAdapter, contract_stdin=True),
    BuilderDefinition("amp", "amp", AmpAdapter, contract_stdin=True),
)


def get_builder(name: str) -> BuilderDefinition:
    for builder in BUILDERS:
        if builder.name == name:
            return builder
    raise ValueError(f"unknown builder: {name}")


def is_builder_installed(builder: BuilderDefinition) -> bool:
    return shutil.which(builder.executable) is not None


def installed_builders() -> tuple[BuilderDefinition, ...]:
    return tuple(
        builder for builder in BUILDERS if is_builder_installed(builder)
    )


def default_preference_path() -> Path:
    return Path.home() / ".peep" / "config.json"


def save_preferred_builder(
    builder_name: str,
    path: Path | None = None,
) -> None:
    get_builder(builder_name)
    target = path if path is not None else default_preference_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    contents = json.dumps(
        {"builder": builder_name},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    target.write_text(contents, encoding="utf-8")


def load_preferred_builder(
    path: Path | None = None,
) -> BuilderDefinition | None:
    target = path if path is not None else default_preference_path()
    if not target.exists():
        return None
    try:
        text = target.read_text(encoding="utf-8")
        data = json.loads(text)
    except (OSError, json.JSONDecodeError):
        raise ValueError("invalid builder preference") from None
    if not isinstance(data, dict):
        raise ValueError("invalid builder preference")
    if set(data.keys()) != {"builder"}:
        raise ValueError("invalid builder preference")
    builder_name = data["builder"]
    if not isinstance(builder_name, str):
        raise ValueError("invalid builder preference")
    try:
        return get_builder(builder_name)
    except ValueError:
        raise ValueError("invalid builder preference") from None


__all__ = [
    "BUILDERS",
    "BuilderDefinition",
    "get_builder",
    "is_builder_installed",
    "installed_builders",
    "default_preference_path",
    "save_preferred_builder",
    "load_preferred_builder",
]
