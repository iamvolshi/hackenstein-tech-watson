import io
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request

import pytest

import peep
from peep.bridge_identity import BridgeIdentity
from peep.cli import ADAPTERS, main
from peep.events import (
    COMMAND_COMPLETED,
    COMMAND_OBSERVED,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PROCESS_EXITED,
    PROCESS_STARTED,
    SESSION_ENDED,
    SESSION_STARTED,
)
from peep.factory import EventFactory
from peep.result import BuilderResult
from peep.store import EventStore


class _FakePairingResponse:
    status = 200

    def __enter__(self) -> "_FakePairingResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def read(self) -> bytes:
        return b'{"pairing_code":"123456"}'


class _FakeRejectedPairingResponse:
    status = 401

    def __enter__(self) -> "_FakeRejectedPairingResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def read(self) -> bytes:
        return b'{"error":"unauthorized"}'


def _valid_identity() -> BridgeIdentity:
    return BridgeIdentity(token="a" * 64)


def test_adapters_listed(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["adapters"]) == 0
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    assert "powershell" in lines
    assert "bash" in lines
    assert "git" in lines
    assert "vercel" in lines


def test_adapters_stable_ordering(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["adapters"]) == 0
    first = capsys.readouterr().out
    assert main(["adapters"]) == 0
    second = capsys.readouterr().out
    assert first == second


def test_session_new_emits_session_id(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["session", "new"]) == 0
    session_id = capsys.readouterr().out.strip()
    assert session_id


def test_run_adapter_lookup_invalid_adapter(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--adapter", "nope", "--command", "status"]) == 1
    assert "unknown adapter: nope" in capsys.readouterr().err


def test_run_stdout_routing(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "hello\n"})

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.started = False
            self.stopped = False
            self.submitted = None
            self._factory = event_factory
            self._consumed = False

        def start(self) -> None:
            self.started = True

        def stop(self) -> None:
            self.stopped = True

        def submit(self, command) -> None:
            self.submitted = command

        def poll(self):
            if self._consumed:
                return []
            self._consumed = True
            return [stdout_event, self._completed()]

        def _completed(self):
            return self._factory.create(
                COMMAND_COMPLETED,
                payload={"command_id": self.submitted.command_id, "exit_code": 0},
            )

    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 0
    assert capsys.readouterr().out == "hello\n"


def test_run_stderr_routing(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.submitted = None
            self._factory = event_factory
            self._consumed = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

        def submit(self, command) -> None:
            self.submitted = command

        def poll(self):
            if self._consumed:
                return []
            self._consumed = True
            return [
                self._factory.create(
                    OUTPUT_STDERR, payload={"text": "boom\n"}
                ),
                self._factory.create(
                    COMMAND_COMPLETED,
                    payload={
                        "command_id": self.submitted.command_id,
                        "exit_code": 1,
                    },
                ),
            ]

    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 1
    assert capsys.readouterr().err == "boom\n"


def test_run_exit_code_propagation(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.submitted = None
            self._factory = event_factory
            self._consumed = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

        def submit(self, command) -> None:
            self.submitted = command

        def poll(self):
            if self._consumed:
                return []
            self._consumed = True
            return [
                self._factory.create(
                    COMMAND_COMPLETED,
                    payload={
                        "command_id": self.submitted.command_id,
                        "exit_code": 7,
                    },
                )
            ]

    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 7


def test_replay_json_output(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    store = EventStore(tmp_path / ".peep" / "sess-1.db")
    factory = EventFactory(
        session_id="sess-1", source_type="git", source_id="git-1"
    )
    store.append_event(
        factory.create(
            SESSION_STARTED, payload={"session_id": "sess-1"}
        )
    )
    store.close()

    assert main(["replay", "--session", "sess-1"]) == 0
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["event_type"] == "session.started"
    assert event["session_id"] == "sess-1"


def test_replay_ordering(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    store = EventStore(tmp_path / ".peep" / "sess-1.db")
    factory = EventFactory(
        session_id="sess-1", source_type="git", source_id="git-1"
    )
    store.append_event(
        factory.create(OUTPUT_STDOUT, payload={"text": "a\n"})
    )
    store.append_event(
        factory.create(OUTPUT_STDOUT, payload={"text": "b\n"})
    )
    store.close()

    assert main(["replay", "--session", "sess-1"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    events = [json.loads(line) for line in lines]
    assert [e["payload"]["text"] for e in events] == ["a\n", "b\n"]


def test_watch_event_output(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    store = EventStore(tmp_path / ".peep" / "sess-1.db")
    store.close()

    factory = EventFactory(
        session_id="sess-1", source_type="git", source_id="git-1"
    )
    event = factory.create(OUTPUT_STDOUT, payload={"text": "hi\n"})

    class FakeWatch:
        def __init__(self, subscription):
            pass

        def run(self, consumer):
            consumer(event)
            raise KeyboardInterrupt

    monkeypatch.setattr("peep.cli.EventWatch", FakeWatch)
    assert main(["watch", "--session", "sess-1"]) == 0
    out = capsys.readouterr().out
    parsed = json.loads(out.strip())
    assert parsed["event_type"] == "output.stdout"
    assert parsed["payload"]["text"] == "hi\n"


def test_watch_ctrl_c_terminates(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    store = EventStore(tmp_path / ".peep" / "sess-1.db")
    store.close()

    class FakeWatch:
        def __init__(self, subscription):
            pass

        def run(self, consumer):
            raise KeyboardInterrupt

    monkeypatch.setattr("peep.cli.EventWatch", FakeWatch)
    assert main(["watch", "--session", "sess-1"]) == 0


class _ScriptedWatch:
    _results: list[int] = []

    def __init__(self, subscription):
        pass

    def run(self, consumer):
        if not _ScriptedWatch._results:
            raise KeyboardInterrupt
        return _ScriptedWatch._results.pop(0)


class _RecordingStore:
    instances: list["_RecordingStore"] = []

    def __init__(self, path):
        self.closed = 0
        _RecordingStore.instances.append(self)

    def event_count(self) -> int:
        return 0

    def close(self) -> None:
        self.closed += 1


def test_watch_idle_constant_exact() -> None:
    from peep.cli import WATCH_IDLE_SLEEP_SECONDS

    assert WATCH_IDLE_SLEEP_SECONDS == 0.1


def test_watch_zero_event_iteration_sleeps_once(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    sleeps: list[float] = []
    monkeypatch.setattr(
        "peep.cli.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [0]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert len(sleeps) == 1


def test_watch_sleep_duration_exact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    sleeps: list[float] = []
    monkeypatch.setattr(
        "peep.cli.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [0]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert sleeps == [0.1]


def test_watch_non_empty_iteration_does_not_sleep(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    sleeps: list[float] = []
    monkeypatch.setattr(
        "peep.cli.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [1]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert sleeps == []


def test_watch_multiple_non_empty_catch_up_no_sleep(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    sleeps: list[float] = []
    monkeypatch.setattr(
        "peep.cli.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [2, 1, 3]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert sleeps == []


def test_watch_sleep_begins_only_when_caught_up(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    sleeps: list[float] = []
    monkeypatch.setattr(
        "peep.cli.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [2, 1, 0, 0]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert sleeps == [0.1, 0.1]


def test_watch_keyboard_interrupt_returns_zero(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = []
    assert main(["watch", "--session", "sess-1"]) == 0


def test_watch_keyboard_interrupt_no_output(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = []
    assert main(["watch", "--session", "sess-1"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_watch_closes_store_on_keyboard_interrupt(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    _RecordingStore.instances.clear()
    monkeypatch.setattr("peep.cli.EventStore", _RecordingStore)
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = [0]
    assert main(["watch", "--session", "sess-1"]) == 0
    assert len(_RecordingStore.instances) == 1
    assert _RecordingStore.instances[0].closed == 1


def test_watch_closes_store_on_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    _RecordingStore.instances.clear()

    class _FailingWatch:
        def __init__(self, subscription):
            pass

        def run(self, consumer):
            raise RuntimeError("watch failed")

    monkeypatch.setattr("peep.cli.EventStore", _RecordingStore)
    monkeypatch.setattr("peep.cli.EventWatch", _FailingWatch)
    with pytest.raises(RuntimeError, match="watch failed"):
        main(["watch", "--session", "sess-1"])
    assert len(_RecordingStore.instances) == 1
    assert _RecordingStore.instances[0].closed == 1


def test_watch_failure_propagates(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    _RecordingStore.instances.clear()

    class _FailingWatch:
        def __init__(self, subscription):
            pass

        def run(self, consumer):
            raise RuntimeError("watch failed")

    monkeypatch.setattr("peep.cli.EventStore", _RecordingStore)
    monkeypatch.setattr("peep.cli.EventWatch", _FailingWatch)
    with pytest.raises(RuntimeError, match="watch failed"):
        main(["watch", "--session", "sess-1"])


def test_watch_no_thread_created(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import threading

    monkeypatch.chdir(tmp_path)
    created: list[object] = []
    original_init = threading.Thread.__init__

    def spy(self, *args: object, **kwargs: object) -> None:
        created.append(self)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(threading.Thread, "__init__", spy)
    monkeypatch.setattr("peep.cli.EventWatch", _ScriptedWatch)
    _ScriptedWatch._results = []
    assert main(["watch", "--session", "sess-1"]) == 0
    assert created == []


def test_package_exports_main_and_adapters() -> None:
    assert peep.main is main
    assert peep.ADAPTERS is ADAPTERS


def test_builders_lists_all(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.builders.shutil.which", lambda _n: None)
    assert main(["builders"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    names = [line.split("\t")[0] for line in lines]
    assert names == [
        "opencode",
        "codex",
        "claude",
        "gemini",
        "cursor",
        "aider",
        "amp",
    ]


def test_builders_listing_stable(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.builders.shutil.which", lambda _n: None)
    main(["builders"])
    first = capsys.readouterr().out
    main(["builders"])
    second = capsys.readouterr().out
    assert first == second


def test_builders_installed_status(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "peep.builders.shutil.which",
        lambda name: "/usr/bin/opencode" if name == "opencode" else None,
    )
    main(["builders"])
    lines = capsys.readouterr().out.strip().splitlines()
    assert "opencode\tinstalled" in lines
    assert "codex\tnot installed" in lines


def test_builders_literal_tab(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.builders.shutil.which", lambda _n: None)
    main(["builders"])
    lines = capsys.readouterr().out.strip().splitlines()
    assert all("\t" in line for line in lines)


def test_builders_no_heading(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.builders.shutil.which", lambda _n: None)
    assert main(["builders"]) == 0
    out = capsys.readouterr().out
    assert "builder" not in out.splitlines()[0].lower().split("\t")[0]


def test_builder_get_saved(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.builders import save_preferred_builder

    pref = tmp_path / "pref.json"
    save_preferred_builder("opencode", pref)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder",
        lambda: load_from(pref),
    )
    assert main(["builder", "get"]) == 0
    assert capsys.readouterr().out.strip() == "opencode"


def test_builder_get_missing_preference(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.cli.load_preferred_builder", lambda: None)
    assert main(["builder", "get"]) == 1
    assert (
        capsys.readouterr().err.strip() == "no preferred builder configured"
    )


def test_builder_get_invalid_preference(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing() -> object:
        raise ValueError("invalid builder preference")

    monkeypatch.setattr("peep.cli.load_preferred_builder", failing)
    assert main(["builder", "get"]) == 1
    assert capsys.readouterr().err.strip() == "invalid builder preference"


def test_builder_set_saves(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved: list[str] = []
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: object()
    )
    monkeypatch.setattr(
        "peep.cli.save_preferred_builder",
        lambda name: saved.append(name),
    )
    assert main(["builder", "set", "opencode"]) == 0
    assert capsys.readouterr().out.strip() == "opencode"
    assert saved == ["opencode"]


def test_builder_set_prints_name(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.cli.get_builder", lambda name: object())
    monkeypatch.setattr(
        "peep.cli.save_preferred_builder", lambda name: None
    )
    assert main(["builder", "set", "aider"]) == 0
    assert capsys.readouterr().out.strip() == "aider"


def test_builder_set_unknown(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(name: str) -> object:
        raise ValueError(f"unknown builder: {name}")

    monkeypatch.setattr("peep.cli.get_builder", fail)
    saved: list[str] = []
    monkeypatch.setattr(
        "peep.cli.save_preferred_builder",
        lambda name: saved.append(name),
    )
    assert main(["builder", "set", "nope"]) == 2
    assert capsys.readouterr().err.strip() == "unknown builder: nope"
    assert saved == []


def test_build_positional_uses_saved(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)

    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )

    from peep.result import BuilderResult

    built: list[str] = []

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            self.adapter = adapter

        def run_file(self, path):
            built.append(str(path))
            return BuilderResult(
                exit_code=0, completed=False, blocked=False, report=""
            )

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(["build", "contract.md"]) == 0
    assert built == ["contract.md"]


def test_build_explicit_builder_overrides(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)

    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("aider")
    )
    from peep.result import BuilderResult

    selected: list[str] = []
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: selected.append(name) or get_builder(name)
    )

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            pass

        def run_file(self, path):
            return BuilderResult(
                exit_code=0, completed=False, blocked=False, report=""
            )

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(["build", "contract.md", "--builder", "codex"]) == 0
    assert selected == ["codex"]


def test_build_explicit_override_does_not_save(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("aider")
    )
    from peep.result import BuilderResult

    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            pass

        def run_file(self, path):
            return BuilderResult(
                exit_code=0, completed=False, blocked=False, report=""
            )

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(["build", "contract.md", "--builder", "codex"]) == 0
    assert not (tmp_path / ".peep" / "config.json").exists()


def test_build_no_selection(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    monkeypatch.setattr("peep.cli.load_preferred_builder", lambda: None)
    assert main(["build", "contract.md"]) == 2
    assert (
        capsys.readouterr().err.strip()
        == "no builder selected; use --builder or peep builder set"
    )


def test_build_unavailable_builder(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: False)

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            raise AssertionError("BuilderSession must not be created")

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(["build", "contract.md"]) == 1
    assert (
        capsys.readouterr().err.strip()
        == "builder not installed: opencode"
    )


def test_build_missing_contract(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            raise AssertionError("BuilderSession must not be created")

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(["build", "missing.md"]) == 1
    assert "contract not found" in capsys.readouterr().err


def load_from(path: Path) -> object:
    from peep.builders import load_preferred_builder

    return load_preferred_builder(path)


def _install_fake_builder(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    result,
) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    from peep.builders import get_builder

    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            pass

        def run_file(self, path):
            return result

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)


def test_build_result_completion_json(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    _install_fake_builder(
        monkeypatch,
        tmp_path,
        BuilderResult(exit_code=0, completed=True, blocked=False, report="r"),
    )
    assert main(["build-result", "contract.md"]) == 0
    out = capsys.readouterr().out.strip()
    assert out == '{"completed":true,"blocked":false,"exit_code":0}'


def test_build_result_blocked_json(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    _install_fake_builder(
        monkeypatch,
        tmp_path,
        BuilderResult(exit_code=1, completed=False, blocked=True, report="r"),
    )
    assert main(["build-result", "contract.md"]) == 0
    out = capsys.readouterr().out.strip()
    assert out == '{"completed":false,"blocked":true,"exit_code":1}'


def test_build_result_unknown_json(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    _install_fake_builder(
        monkeypatch,
        tmp_path,
        BuilderResult(exit_code=0, completed=False, blocked=False, report="r"),
    )
    assert main(["build-result", "contract.md"]) == 0
    out = capsys.readouterr().out.strip()
    assert out == '{"completed":false,"blocked":false,"exit_code":0}'


def test_build_result_preferred_builder_path(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    _install_fake_builder(
        monkeypatch,
        tmp_path,
        BuilderResult(exit_code=0, completed=True, blocked=False, report="r"),
    )
    assert main(["build-result", "contract.md"]) == 0
    assert '{"completed":true' in capsys.readouterr().out


def test_build_result_explicit_builder_path(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    _install_fake_builder(
        monkeypatch,
        tmp_path,
        BuilderResult(exit_code=5, completed=False, blocked=False, report="r"),
    )
    assert main(["build-result", "contract.md", "--builder", "opencode"]) == 0
    assert ',"exit_code":5}' in capsys.readouterr().out


def test_build_result_legacy_adapter(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.result import BuilderResult

    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            pass

        def run_file(self, path):
            return BuilderResult(
                exit_code=0, completed=True, blocked=False, report="r"
            )

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    assert main(
        ["build-result", "--adapter", "git", "--file", "contract.md"]
    ) == 0
    out = capsys.readouterr().out.strip()
    assert out == '{"completed":true,"blocked":false,"exit_code":0}'


def _install_stdin_fake_builder(
    monkeypatch: pytest.MonkeyPatch,
    result,
) -> None:
    import io
    import sys as sys_module

    from peep.builders import get_builder

    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )
    sys_module.stdin = io.TextIOWrapper(io.BytesIO(b"contract"))

    received: list[str] = []

    class FakeBuilderSession:
        def __init__(self, adapter, **kwargs):
            pass

        def run_text(self, contract):
            received.append(contract)
            return result

        def run_file(self, path):
            raise AssertionError("run_file must not be used for stdin")

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    return received


def test_build_stdin_preferred_builder(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.result import BuilderResult

    _install_stdin_fake_builder(
        monkeypatch,
        BuilderResult(exit_code=0, completed=False, blocked=False, report=""),
    )
    assert main(["build", "--stdin"]) == 0


def test_build_stdin_explicit_builder(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.result import BuilderResult

    received = _install_stdin_fake_builder(
        monkeypatch,
        BuilderResult(exit_code=0, completed=False, blocked=False, report=""),
    )
    assert main(["build", "--stdin", "--builder", "opencode"]) == 0
    assert received == ["contract"]


def test_build_result_stdin_json(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.result import BuilderResult

    _install_stdin_fake_builder(
        monkeypatch,
        BuilderResult(exit_code=0, completed=True, blocked=False, report=""),
    )
    assert main(["build-result", "--stdin"]) == 0
    assert capsys.readouterr().out.strip() == (
        '{"completed":true,"blocked":false,"exit_code":0}'
    )


def test_build_result_stdin_explicit_builder(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.result import BuilderResult

    _install_stdin_fake_builder(
        monkeypatch,
        BuilderResult(exit_code=1, completed=False, blocked=True, report=""),
    )
    assert main(["build-result", "--stdin", "--builder", "codex"]) == 0
    assert capsys.readouterr().out.strip() == (
        '{"completed":false,"blocked":true,"exit_code":1}'
    )


def test_build_stdin_decode_failure(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import io
    import sys as sys_module

    from peep.builders import get_builder

    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )
    sys_module.stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe"))
    assert main(["build", "--stdin"]) == 1


def test_build_stdin_empty(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    import io
    import sys as sys_module

    from peep.result import BuilderResult

    received = _install_stdin_fake_builder(
        monkeypatch,
        BuilderResult(exit_code=0, completed=False, blocked=False, report=""),
    )
    sys_module.stdin = io.TextIOWrapper(io.BytesIO(b""))
    assert main(["build", "--stdin"]) == 0
    assert received == [""]


def test_bridge_without_token_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[object, int]] = []

    def fake_serve_bridge(*, token, port) -> None:
        calls.append((token, port))

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge"]) == 0
    assert calls == [(None, 8765)]


def test_bridge_no_token_passes_none_to_serving(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tokens: list[object] = []

    def fake_serve_bridge(*, token, port) -> None:
        tokens.append(token)

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge"]) == 0
    assert tokens == [None]


def test_bridge_explicit_token_remains_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[object, int]] = []

    def fake_serve_bridge(*, token, port) -> None:
        calls.append((token, port))

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "tok-123"]) == 0
    assert calls == [("tok-123", 8765)]


def test_bridge_token_remains_unprinted(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_serve_bridge(**kwargs) -> None:
        return None

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    main(["bridge", "--token", "secret-token"])
    captured = capsys.readouterr()
    assert "secret-token" not in captured.out
    assert "secret-token" not in captured.err


def test_bridge_default_port(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, int]] = []

    def fake_serve_bridge(*, token: str, port: int) -> None:
        calls.append((token, port))

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "tok-123"]) == 0
    assert calls == [("tok-123", 8765)]


def test_bridge_explicit_port_passed_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, int]] = []

    def fake_serve_bridge(*, token: str, port: int) -> None:
        calls.append((token, port))

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "tok-123", "--port", "9000"]) == 0
    assert calls == [("tok-123", 9000)]


def test_bridge_token_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, int]] = []

    def fake_serve_bridge(*, token: str, port: int) -> None:
        calls.append((token, port))

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "exact-token"]) == 0
    assert calls[0][0] == "exact-token"


def test_bridge_serve_invoked_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []

    def fake_serve_bridge(**kwargs) -> None:
        calls.append(kwargs)

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "t"]) == 0
    assert len(calls) == 1


def test_bridge_normal_return_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_serve_bridge(**kwargs) -> None:
        return None

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    assert main(["bridge", "--token", "t"]) == 0


def test_bridge_no_stdout(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_serve_bridge(**kwargs) -> None:
        return None

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    main(["bridge", "--token", "t"])
    assert capsys.readouterr().out == ""


def test_bridge_no_stderr(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_serve_bridge(**kwargs) -> None:
        return None

    monkeypatch.setattr("peep.cli.serve_bridge", fake_serve_bridge)
    main(["bridge", "--token", "t"])
    assert capsys.readouterr().err == ""


def test_bridge_invalid_port_parser_failure() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["bridge", "--token", "t", "--port", "abc"])
    assert exc.value.code == 2


def test_bridge_existing_commands_unchanged(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["adapters"]) == 0
    assert "powershell" in capsys.readouterr().out


def test_bridge_pair_loads_local_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    identity = _valid_identity()
    loaded: list[object] = []
    monkeypatch.setattr(
        "peep.cli.load_bridge_identity",
        lambda: loaded.append(True) or identity,
    )
    captured: list[object] = []

    def fake_urlopen(request: Request) -> object:
        captured.append(request)
        return _FakePairingResponse()

    monkeypatch.setattr("peep.cli.urlopen", fake_urlopen)
    assert main(["bridge", "pair"]) == 0
    assert loaded == [True]


def test_bridge_pair_missing_identity_returns_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: None)
    assert main(["bridge", "pair"]) == 1


def test_bridge_pair_missing_identity_emits_exact_error(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: None)
    main(["bridge", "pair"])
    assert capsys.readouterr().err.strip() == "bridge identity not configured"


def test_bridge_pair_request_url_exact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    captured: list[Request] = []

    def fake_urlopen(request: Request) -> object:
        captured.append(request)
        return _FakePairingResponse()

    monkeypatch.setattr("peep.cli.urlopen", fake_urlopen)
    main(["bridge", "pair"])
    assert captured[0].full_url == "http://127.0.0.1:8765/pair/start"


def test_bridge_pair_request_method_is_post(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    captured: list[Request] = []

    def fake_urlopen(request: Request) -> object:
        captured.append(request)
        return _FakePairingResponse()

    monkeypatch.setattr("peep.cli.urlopen", fake_urlopen)
    main(["bridge", "pair"])
    assert captured[0].get_method() == "POST"


def test_bridge_pair_uses_canonical_token_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    captured: list[Request] = []

    def fake_urlopen(request: Request) -> object:
        captured.append(request)
        return _FakePairingResponse()

    monkeypatch.setattr("peep.cli.urlopen", fake_urlopen)
    main(["bridge", "pair"])
    header_names = [name.lower() for name in captured[0].headers]
    assert "x-peep-token" in header_names
    assert identity.token in captured[0].headers.values()


def test_bridge_pair_request_has_no_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    captured: list[Request] = []

    def fake_urlopen(request: Request) -> object:
        captured.append(request)
        return _FakePairingResponse()

    monkeypatch.setattr("peep.cli.urlopen", fake_urlopen)
    main(["bridge", "pair"])
    assert captured[0].data == b""


def test_bridge_pair_success_prints_only_code(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    monkeypatch.setattr(
        "peep.cli.urlopen", lambda request: _FakePairingResponse()
    )
    assert main(["bridge", "pair"]) == 0
    assert capsys.readouterr().out.strip() == "123456"


def test_bridge_pair_success_returns_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    monkeypatch.setattr(
        "peep.cli.urlopen", lambda request: _FakePairingResponse()
    )
    assert main(["bridge", "pair"]) == 0


def test_bridge_pair_unavailable_emits_exact_error(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)

    def fail(request: Request) -> object:
        raise ConnectionRefusedError()

    monkeypatch.setattr("peep.cli.urlopen", fail)
    assert main(["bridge", "pair"]) == 1
    assert capsys.readouterr().err.strip() == "PEEP bridge unavailable"


def test_bridge_pair_rejected_emits_exact_error(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)

    def fail(request: Request) -> object:
        raise HTTPError(
            "http://127.0.0.1:8765/pair/start",
            401,
            "Unauthorized",
            {},
            None,
        )

    monkeypatch.setattr("peep.cli.urlopen", fail)
    assert main(["bridge", "pair"]) == 1
    assert (
        capsys.readouterr().err.strip()
        == "PEEP bridge rejected the pairing request"
    )


def test_bridge_pair_non_200_response_rejected(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    monkeypatch.setattr(
        "peep.cli.urlopen", lambda request: _FakeRejectedPairingResponse()
    )
    assert main(["bridge", "pair"]) == 1
    assert (
        capsys.readouterr().err.strip()
        == "PEEP bridge rejected the pairing request"
    )


def test_bridge_pair_token_never_printed(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = _valid_identity()
    monkeypatch.setattr("peep.cli.load_bridge_identity", lambda: identity)
    monkeypatch.setattr(
        "peep.cli.urlopen", lambda request: _FakePairingResponse()
    )
    main(["bridge", "pair"])
    captured = capsys.readouterr()
    assert identity.token not in captured.out
    assert identity.token not in captured.err


# ---------------------------------------------------------------------------
# native-host
# ---------------------------------------------------------------------------


def test_native_host_runs_host(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []

    def fake_run_native_host() -> int:
        calls.append(True)
        return 0

    monkeypatch.setattr("peep.cli.run_native_host", fake_run_native_host)
    assert main(["native-host"]) == 0
    assert calls == [True]


def test_native_host_accepts_no_arguments() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["native-host", "manifest"])
    assert exc.value.code == 2


def test_native_host_accepts_no_flags() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["native-host", "--parent-window", "123456"])
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# peep run persistence and cleanup
# ---------------------------------------------------------------------------


def test_run_persists_all_emitted_events(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    persisted: list[str] = []

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            persisted.append(event.event_type)

        def close(self) -> None:
            pass

    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    first_batch = [
        factory.create(SESSION_STARTED, payload={}),
        factory.create(PROCESS_STARTED, payload={}),
        factory.create(COMMAND_OBSERVED, payload={}),
        factory.create(OUTPUT_STDOUT, payload={"text": "out\n"}),
        factory.create(OUTPUT_STDERR, payload={"text": "err\n"}),
        factory.create(
            COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 0}
        ),
    ]
    drain_batch = [
        factory.create(PROCESS_EXITED, payload={}),
        factory.create(SESSION_ENDED, payload={}),
    ]

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._first = list(first_batch)
            self._drain = list(drain_batch)
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                events, self._drain = self._drain, []
                return events
            events, self._first = self._first, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 0
    expected = [e.event_type for e in first_batch + drain_batch]
    assert persisted == expected


def test_run_persists_before_stdout_routing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    order: list[object] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "hello\n"})
    completed = factory.create(
        COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 0}
    )

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            order.append(("persist", event.event_type))

        def close(self) -> None:
            pass

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [stdout_event, completed]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    class Recorder:
        def __init__(self, target):
            self._target = target

        def write(self, text) -> None:
            order.append("route-stdout")
            self._target.write(text)

        def flush(self) -> None:
            self._target.flush()

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    monkeypatch.setattr("peep.cli.sys.stdout", Recorder(io.StringIO()))
    assert main(["run", "--adapter", "git", "--command", "status"]) == 0
    assert order.index(("persist", OUTPUT_STDOUT)) < order.index("route-stdout")


def test_run_persists_before_stderr_routing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    order: list[object] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    stderr_event = factory.create(OUTPUT_STDERR, payload={"text": "boom\n"})
    completed = factory.create(
        COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 1}
    )

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            order.append(("persist", event.event_type))

        def close(self) -> None:
            pass

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [stderr_event, completed]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    class Recorder:
        def __init__(self, target):
            self._target = target

        def write(self, text) -> None:
            order.append("route-stderr")
            self._target.write(text)

        def flush(self) -> None:
            self._target.flush()

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    monkeypatch.setattr("peep.cli.sys.stderr", Recorder(io.StringIO()))
    assert main(["run", "--adapter", "git", "--command", "status"]) == 1
    assert order.index(("persist", OUTPUT_STDERR)) < order.index("route-stderr")


def test_run_premature_termination_raises_exact_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "partial\n"})

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            pass

        def close(self) -> None:
            pass

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [stdout_event]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return False

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    with pytest.raises(
        RuntimeError, match="adapter terminated before command completion"
    ):
        main(["run", "--adapter", "git", "--command", "status"])


def test_run_termination_does_not_synthesize_completion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    persisted: list[str] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "partial\n"})

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            persisted.append(event.event_type)

        def close(self) -> None:
            pass

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [stdout_event]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return False

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    with pytest.raises(
        RuntimeError, match="adapter terminated before command completion"
    ):
        main(["run", "--adapter", "git", "--command", "status"])
    assert COMMAND_COMPLETED not in persisted


def test_run_closes_store_on_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    closed: list[bool] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    completed = factory.create(
        COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 0}
    )

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            pass

        def close(self) -> None:
            closed.append(True)

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [completed]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 0
    assert closed == [True]


def test_run_closes_store_on_submit_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    closed: list[bool] = []

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            pass

        def close(self) -> None:
            closed.append(True)

    instances = []

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.started = False
            self.stopped = False
            instances.append(self)

        def start(self) -> None:
            self.started = True

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            raise RuntimeError("submit failed")

        def poll(self):
            return []

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    with pytest.raises(RuntimeError, match="submit failed"):
        main(["run", "--adapter", "git", "--command", "status"])
    assert closed == [True]
    assert instances[0].started is True
    assert instances[0].stopped is True


def test_run_closes_store_on_poll_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    closed: list[bool] = []

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            pass

        def close(self) -> None:
            closed.append(True)

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            raise RuntimeError("poll failed")

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    with pytest.raises(RuntimeError, match="poll failed"):
        main(["run", "--adapter", "git", "--command", "status"])
    assert closed == [True]


def test_run_closes_store_on_persistence_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    closed: list[bool] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "hi\n"})
    completed = factory.create(
        COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 0}
    )

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            raise RuntimeError("persist failed")

        def close(self) -> None:
            closed.append(True)

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [stdout_event, completed]
            self.stopped = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                return []
            events, self._events = self._events, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    with pytest.raises(RuntimeError, match="persist failed"):
        main(["run", "--adapter", "git", "--command", "status"])
    assert closed == [True]


def test_run_cleanup_lifecycle_poll_occurs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    persisted: list[str] = []
    factory = EventFactory(
        session_id="sess", source_type="git", source_id="git-1"
    )
    completed = factory.create(
        COMMAND_COMPLETED, payload={"command_id": "c1", "exit_code": 0}
    )
    exited = factory.create(PROCESS_EXITED, payload={})

    class FakeStore:
        def __init__(self, path):
            pass

        def append_event(self, event) -> None:
            persisted.append(event.event_type)

        def close(self) -> None:
            pass

    instances = []

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self._events = [completed]
            self.stopped = False
            self.drain_called = False
            instances.append(self)

        def start(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

        def is_running(self) -> bool:
            return True

        def submit(self, command) -> None:
            pass

        def poll(self):
            if self.stopped:
                self.drain_called = True
                return [exited]
            events, self._events = self._events, []
            return events

    monkeypatch.setattr("peep.cli.EventStore", FakeStore)
    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["run", "--adapter", "git", "--command", "status"]) == 0
    assert instances[0].drain_called is True
    assert persisted[-1] == PROCESS_EXITED


# ---------------------------------------------------------------------------
# builder CLI helper persistence and cleanup
# ---------------------------------------------------------------------------


def _install_builder_scenario(monkeypatch, tmp_path, builder_cls) -> None:
    monkeypatch.chdir(tmp_path)
    contract = tmp_path / "contract.md"
    contract.write_text("build\n", encoding="utf-8")

    class _NoopAdapter:
        def __init__(self, session, event_factory):
            pass

    class _FakeBuilderDef:
        name = "opencode"
        adapter_type = _NoopAdapter

    monkeypatch.setitem(ADAPTERS, "git", _NoopAdapter)
    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: _FakeBuilderDef()
    )
    monkeypatch.setattr("peep.cli.BuilderSession", builder_cls)
    monkeypatch.setattr(
        "peep.cli.sys.stdin",
        io.TextIOWrapper(io.BytesIO(b"contract")),
    )


class _SinkCapturingBuilder:
    instances: list["_SinkCapturingBuilder"] = []

    def __init__(self, adapter, **kwargs):
        self.adapter = adapter
        self.event_sink = kwargs.get("event_sink")
        _SinkCapturingBuilder.instances.append(self)

    def run_text(self, contract):
        return BuilderResult(
            exit_code=0, completed=False, blocked=False, report=""
        )

    def run_file(self, path):
        return BuilderResult(
            exit_code=0, completed=False, blocked=False, report=""
        )


class _FailingBuilder:
    def __init__(self, adapter, **kwargs):
        pass

    def run_text(self, contract):
        raise RuntimeError("builder failed")

    def run_file(self, path):
        raise RuntimeError("builder failed")


class _ResultBuilder:
    def __init__(self, adapter, **kwargs):
        pass

    def run_text(self, contract):
        return BuilderResult(
            exit_code=3, completed=True, blocked=False, report=""
        )

    def run_file(self, path):
        return BuilderResult(
            exit_code=3, completed=True, blocked=False, report=""
        )


BUILDER_HELPER_SCENARIOS = [
    (["build", "--stdin"], "run_text"),
    (["build", "--adapter", "git", "--file", "contract.md"], "run_file"),
    (["build-result", "--stdin"], "run_text"),
    (["build-result", "--adapter", "git", "--file", "contract.md"], "run_file"),
]


@pytest.mark.parametrize(
    "args,method", BUILDER_HELPER_SCENARIOS
)
def test_builder_helpers_supply_store_sink(
    args, method, monkeypatch, tmp_path
) -> None:
    _SinkCapturingBuilder.instances.clear()
    _install_builder_scenario(monkeypatch, tmp_path, _SinkCapturingBuilder)
    assert main(list(args)) == 0
    instance = _SinkCapturingBuilder.instances[0]
    assert instance.event_sink is not None
    assert isinstance(instance.event_sink.__self__, EventStore)


@pytest.mark.parametrize(
    "args,method", BUILDER_HELPER_SCENARIOS
)
def test_builder_helpers_close_store_on_success(
    args, method, monkeypatch, tmp_path
) -> None:
    closed: list[bool] = []

    class _ClosingStore:
        def __init__(self, path):
            pass

        def append_event(self, event):
            pass

        def close(self):
            closed.append(True)

    monkeypatch.setattr("peep.cli.EventStore", _ClosingStore)
    _install_builder_scenario(monkeypatch, tmp_path, _SinkCapturingBuilder)
    assert main(list(args)) == 0
    assert closed == [True]


@pytest.mark.parametrize(
    "args,method", BUILDER_HELPER_SCENARIOS
)
def test_builder_helpers_close_store_on_builder_failure(
    args, method, monkeypatch, tmp_path
) -> None:
    closed: list[bool] = []

    class _ClosingStore:
        def __init__(self, path):
            pass

        def append_event(self, event):
            pass

        def close(self):
            closed.append(True)

    monkeypatch.setattr("peep.cli.EventStore", _ClosingStore)
    _install_builder_scenario(monkeypatch, tmp_path, _FailingBuilder)
    with pytest.raises(RuntimeError, match="builder failed"):
        main(list(args))
    assert closed == [True]


def test_builder_contract_exit_code_unchanged(
    monkeypatch, tmp_path
) -> None:
    _install_builder_scenario(monkeypatch, tmp_path, _ResultBuilder)
    assert main(["build", "--stdin"]) == 3


def test_build_result_json_unchanged_with_sink(
    capsys, monkeypatch, tmp_path
) -> None:
    _install_builder_scenario(monkeypatch, tmp_path, _ResultBuilder)
    assert main(["build-result", "--stdin"]) == 0
    assert capsys.readouterr().out.strip() == (
        '{"completed":true,"blocked":false,"exit_code":3}'
    )
