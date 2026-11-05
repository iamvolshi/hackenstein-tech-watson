from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

import peep
from peep.aider_adapter import AiderAdapter
from peep.amp_adapter import AmpAdapter
from peep.builders import (
    BUILDERS,
    BuilderDefinition,
    default_preference_path,
    get_builder,
    installed_builders,
    is_builder_installed,
    load_preferred_builder,
    save_preferred_builder,
)
from peep.claude_code_adapter import ClaudeCodeAdapter
from peep.codex_adapter import CodexAdapter
from peep.cursor_adapter import CursorAdapter
from peep.gemini_cli_adapter import GeminiCLIAdapter
from peep.opencode_adapter import OpenCodeAdapter

CANONICAL_NAMES = [
    "opencode",
    "codex",
    "claude",
    "gemini",
    "cursor",
    "aider",
    "amp",
]


def test_registry_contains_exactly_seven() -> None:
    assert len(BUILDERS) == 7


def test_registry_order_exact() -> None:
    assert [b.name for b in BUILDERS] == CANONICAL_NAMES


def test_canonical_names_exact() -> None:
    assert tuple(b.name for b in BUILDERS) == tuple(CANONICAL_NAMES)


def test_executable_names_exact() -> None:
    assert [b.executable for b in BUILDERS] == CANONICAL_NAMES


def test_adapter_mappings_exact() -> None:
    expected = {
        "opencode": OpenCodeAdapter,
        "codex": CodexAdapter,
        "claude": ClaudeCodeAdapter,
        "gemini": GeminiCLIAdapter,
        "cursor": CursorAdapter,
        "aider": AiderAdapter,
        "amp": AmpAdapter,
    }
    for builder in BUILDERS:
        assert builder.adapter_type is expected[builder.name]


def test_every_builder_declares_bool_contract_stdin() -> None:
    for builder in BUILDERS:
        assert isinstance(builder.contract_stdin, bool)


@pytest.mark.parametrize(
    ("name", "contract_stdin"),
    [
        ("opencode", True),
        ("codex", True),
        ("claude", True),
        ("gemini", True),
        ("cursor", True),
        ("aider", True),
        ("amp", True),
    ],
)
def test_registered_builder_stdin_capability_explicit(
    name: str,
    contract_stdin: bool,
) -> None:
    assert get_builder(name).contract_stdin is contract_stdin


def test_registry_is_tuple() -> None:
    assert isinstance(BUILDERS, tuple)


def test_builder_definitions_frozen() -> None:
    builder = BUILDERS[0]
    try:
        builder.name = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_builder_definitions_use_slots() -> None:
    builder = BUILDERS[0]
    assert "__slots__" in builder.__class__.__dict__


def test_every_canonical_builder_resolves() -> None:
    for name in CANONICAL_NAMES:
        assert get_builder(name).name == name


def test_lookup_case_sensitive() -> None:
    with pytest.raises(ValueError):
        get_builder("OpenCode")


def test_lookup_does_not_trim_input() -> None:
    with pytest.raises(ValueError):
        get_builder(" opencode ")


def test_unknown_builder_raises_exact_error() -> None:
    try:
        get_builder("nope")
    except ValueError as exc:
        assert str(exc) == "unknown builder: nope"
    else:
        raise AssertionError("expected ValueError")


def test_installed_builder_returns_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "peep.builders.shutil.which", lambda _name: "/usr/bin/opencode"
    )
    assert is_builder_installed(get_builder("opencode")) is True


def test_unavailable_builder_returns_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "peep.builders.shutil.which", lambda _name: None
    )
    assert is_builder_installed(get_builder("codex")) is False


def test_installed_builders_preserves_registry_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installed = {"opencode", "claude", "amp"}
    monkeypatch.setattr(
        "peep.builders.shutil.which",
        lambda name: "/usr/bin/" + name if name in installed else None,
    )
    result = installed_builders()
    assert [b.name for b in result] == ["opencode", "claude", "amp"]


def test_detection_invokes_only_which(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        "peep.builders.shutil.which",
        lambda name: calls.append(name) or None,
    )
    is_builder_installed(get_builder("aider"))
    assert calls == ["aider"]


def test_detection_does_not_execute_builder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "peep.builders.shutil.which", lambda _name: "/usr/bin/aider"
    )
    assert is_builder_installed(get_builder("aider")) is True


def test_default_preference_path() -> None:
    assert default_preference_path() == Path.home() / ".peep" / "config.json"


def test_save_creates_parent_directory(tmp_path: Path) -> None:
    path = tmp_path / "deep" / "dir" / "config.json"
    save_preferred_builder("opencode", path)
    assert path.exists()


def test_save_writes_utf8(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    save_preferred_builder("opencode", path)
    raw = path.read_bytes()
    raw.decode("utf-8")


def test_save_writes_exact_compact_json(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    save_preferred_builder("opencode", path)
    assert path.read_text(encoding="utf-8") == '{"builder":"opencode"}'


def test_save_writes_no_trailing_newline(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    save_preferred_builder("opencode", path)
    assert not path.read_text(encoding="utf-8").endswith("\n")


def test_save_accepts_unavailable_builder(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    save_preferred_builder("codex", path)
    assert path.exists()


def test_unknown_builder_creates_no_file(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    with pytest.raises(ValueError):
        save_preferred_builder("nope", path)
    assert not path.exists()


def test_repeated_save_replaces(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    save_preferred_builder("opencode", path)
    save_preferred_builder("aider", path)
    assert path.read_text(encoding="utf-8") == '{"builder":"aider"}'


def test_missing_preference_returns_none(tmp_path: Path) -> None:
    assert load_preferred_builder(tmp_path / "config.json") is None


def test_every_canonical_saved_builder_loads(tmp_path: Path) -> None:
    for name in CANONICAL_NAMES:
        path = tmp_path / f"{name}.json"
        save_preferred_builder(name, path)
        assert load_preferred_builder(path).name == name


def test_malformed_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    try:
        load_preferred_builder(path)
    except ValueError as exc:
        assert str(exc) == "invalid builder preference"
    else:
        raise AssertionError("expected ValueError")


def test_non_object_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_preferred_builder(path)
    assert str(exc.value) == "invalid builder preference"


def test_missing_builder_field_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_preferred_builder(path)
    assert str(exc.value) == "invalid builder preference"


def test_additional_field_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('{"builder":"opencode","extra":1}', encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_preferred_builder(path)
    assert str(exc.value) == "invalid builder preference"


def test_non_string_builder_value_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('{"builder":7}', encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_preferred_builder(path)
    assert str(exc.value) == "invalid builder preference"


def test_unknown_saved_builder_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('{"builder":"nope"}', encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_preferred_builder(path)
    assert str(exc.value) == "invalid builder preference"


def test_invalid_file_not_modified(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('{"builder":"nope"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_preferred_builder(path)
    assert path.read_text(encoding="utf-8") == '{"builder":"nope"}'


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.BUILDERS is BUILDERS
    assert peep.BuilderDefinition is BuilderDefinition
    assert peep.get_builder is get_builder
    assert peep.is_builder_installed is is_builder_installed
    assert peep.installed_builders is installed_builders
    assert peep.default_preference_path is default_preference_path
    assert peep.save_preferred_builder is save_preferred_builder
    assert peep.load_preferred_builder is load_preferred_builder
