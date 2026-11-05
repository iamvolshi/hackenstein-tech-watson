from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

import peep
import peep.api as api_module
from peep.api import run_builder_contract, run_builder_file
from peep.result import BuilderResult
from peep.session import SESSION_STATE_CREATED


class _FakeBuilder:
    def __init__(self, name: str) -> None:
        self.name = name
        self.executable = name
        self.adapter_type = _FakeAdapterType


class _FakeAdapter:
    def __init__(self, session, event_factory) -> None:
        self.session = session
        self.event_factory = event_factory


class _FakeAdapterType:
    def __init__(self, session, event_factory) -> None:
        self.session = session
        self.event_factory = event_factory


def _setup_builder(
    monkeypatch: pytest.MonkeyPatch,
    name: str = "opencode",
) -> None:
    builder = _FakeBuilder(name)
    monkeypatch.setattr(
        "peep.api.get_builder",
        lambda n: builder if n == name else (_ for _ in ()).throw(
            ValueError(f"unknown builder: {n}")
        ),
    )
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: True)
    return builder


def _fake_result() -> BuilderResult:
    return BuilderResult(
        exit_code=0, completed=False, blocked=False, report=""
    )


def _install_builder_session(
    monkeypatch: pytest.MonkeyPatch,
    result: BuilderResult,
) -> list[str]:
    calls: list[str] = []
    received: list[str] = []

    class FakeBuilderSession:
        def __init__(self, adapter):
            calls.append("constructed")

        def run_text(self, contract):
            received.append(contract)
            return result

        def run_file(self, path):
            received.append(str(path))
            return result

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    return received


def test_builder_lookup_exact_name(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    _setup_builder(monkeypatch, "aider")

    def fake_get(name: str):
        seen.append(name)
        return _FakeBuilder(name)

    monkeypatch.setattr("peep.api.get_builder", fake_get)
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: True)
    _install_builder_session(monkeypatch, _fake_result())
    run_builder_contract("aider", "contract")
    assert seen == ["aider"]


def test_unknown_builder_error_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(name: str):
        raise ValueError(f"unknown builder: {name}")

    monkeypatch.setattr("peep.api.get_builder", fake_get)
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: True)
    with pytest.raises(ValueError) as exc:
        run_builder_contract("nope", "contract")
    assert str(exc.value) == "unknown builder: nope"


def test_unknown_builder_creates_no_session(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(name: str):
        raise ValueError(f"unknown builder: {name}")

    monkeypatch.setattr("peep.api.get_builder", fake_get)
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: True)
    sessions: list[object] = []

    def fake_create_session():
        sessions.append(True)
        return object()

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    with pytest.raises(ValueError):
        run_builder_contract("nope", "contract")
    assert sessions == []


def test_unknown_builder_creates_no_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _FakeBuilder("opencode")
    adapters: list[object] = []

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            adapters.append(True)

    builder.adapter_type = FakeAdapterType

    def fake_get(name: str):
        if name == "opencode":
            return builder
        raise ValueError(f"unknown builder: {name}")

    monkeypatch.setattr("peep.api.get_builder", fake_get)
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: True)
    with pytest.raises(ValueError):
        run_builder_contract("nope", "contract")
    assert adapters == []


def test_unavailable_builder_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: False)
    with pytest.raises(RuntimeError) as exc:
        run_builder_contract("opencode", "contract")
    assert str(exc.value) == "builder not installed: opencode"


def test_unavailable_builder_no_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: False)
    sessions: list[object] = []

    def fake_create_session():
        sessions.append(True)
        return object()

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    with pytest.raises(RuntimeError):
        run_builder_contract("opencode", "contract")
    assert sessions == []


def test_unavailable_builder_no_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: False)
    factories: list[object] = []

    def fake_factory(**kwargs):
        factories.append(True)
        return object()

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    with pytest.raises(RuntimeError):
        run_builder_contract("opencode", "contract")
    assert factories == []


def test_unavailable_builder_no_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: False)
    adapters: list[object] = []

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            adapters.append(True)

    builder.adapter_type = FakeAdapterType
    with pytest.raises(RuntimeError):
        run_builder_contract("opencode", "contract")
    assert adapters == []


def test_contract_creates_one_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    sessions: list[object] = []

    def fake_create_session():
        sessions.append(True)
        return SimpleNamespace(session_id="s-1")

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert len(sessions) == 1


def test_file_creates_one_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    sessions: list[object] = []

    def fake_create_session():
        sessions.append(True)
        return SimpleNamespace(session_id="s-1")

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_file("opencode", Path("contract.md"))
    assert len(sessions) == 1


def test_session_id_non_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    created: list[object] = []

    def fake_create_session():
        session = SimpleNamespace(
            session_id="abc-123",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        created.append(session)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert created[0].session_id == "abc-123"
    assert created[0].session_id


def test_session_state_created(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    created: list[object] = []

    def fake_create_session():
        session = SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        created.append(session)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert created[0].state == SESSION_STATE_CREATED


def test_session_metadata_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    created: list[object] = []

    def fake_create_session():
        session = SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        created.append(session)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert created[0].metadata == {}


def test_session_timestamps_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    created: list[object] = []

    def fake_create_session():
        from datetime import UTC, datetime

        ts = datetime.now(UTC)
        session = SimpleNamespace(
            session_id="s-1",
            created_at=ts,
            last_activity_at=ts,
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        created.append(session)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert created[0].created_at.utcoffset() is not None


def test_session_created_equals_last_activity(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    created: list[object] = []

    def fake_create_session():
        from datetime import UTC, datetime

        ts = datetime.now(UTC)
        session = SimpleNamespace(
            session_id="s-1",
            created_at=ts,
            last_activity_at=ts,
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        created.append(session)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "contract")
    assert created[0].created_at is created[0].last_activity_at


def test_separate_invocations_different_sessions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    sessions: list[str] = []

    def fake_create_session():
        from datetime import UTC, datetime

        ts = datetime.now(UTC)
        session = SimpleNamespace(
            session_id=f"s-{len(sessions)}",
            created_at=ts,
            last_activity_at=ts,
            state=SESSION_STATE_CREATED,
            metadata={},
        )
        sessions.append(session.session_id)
        return session

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    run_builder_contract("opencode", "a")
    run_builder_contract("opencode", "b")
    assert sessions[0] != sessions[1]


def test_factory_session_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    seen: list[object] = []

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        seen.append(kwargs)
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    run_builder_contract("opencode", "contract")
    assert seen[0]["session_id"] == "s-1"


def test_factory_source_type_builder(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    seen: list[object] = []

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        seen.append(kwargs)
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    run_builder_contract("opencode", "contract")
    assert seen[0]["source_type"] == "builder"


def test_factory_source_id_builder_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "codex")
    _install_builder_session(monkeypatch, _fake_result())
    seen: list[object] = []

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        seen.append(kwargs)
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    run_builder_contract("codex", "contract")
    assert seen[0]["source_id"] == "codex"


def test_factory_default_sequence(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())
    seen: list[object] = []

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        seen.append(kwargs)
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    run_builder_contract("opencode", "contract")
    assert "starting_sequence" not in seen[0]


def test_one_factory_per_invocation(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch)
    _install_builder_session(monkeypatch, _fake_result())

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    calls: list[object] = []
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        calls.append(True)
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    run_builder_contract("opencode", "a")
    run_builder_contract("opencode", "b")
    assert len(calls) == 2


def test_canonical_adapter_type_used(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())
    used: list[object] = []

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            used.append(True)

    builder.adapter_type = FakeAdapterType
    run_builder_contract("opencode", "contract")
    assert len(used) == 1


def test_adapter_receives_exact_session(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())
    session = SimpleNamespace(
        session_id="s-1",
        created_at="t",
        last_activity_at="t",
        state=SESSION_STATE_CREATED,
        metadata={},
    )
    monkeypatch.setattr("peep.api._create_session", lambda: session)
    real_factory = api_module.EventFactory

    def fake_factory(**kwargs):
        return real_factory(**kwargs)

    monkeypatch.setattr("peep.api.EventFactory", fake_factory)
    captured: list[object] = []

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            captured.append((session, event_factory))

    builder.adapter_type = FakeAdapterType
    run_builder_contract("opencode", "contract")
    assert captured[0][0] is session


def test_adapter_receives_exact_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())

    def fake_create_session():
        return SimpleNamespace(
            session_id="s-1",
            created_at="t",
            last_activity_at="t",
            state=SESSION_STATE_CREATED,
            metadata={},
        )

    monkeypatch.setattr("peep.api._create_session", fake_create_session)
    factory = api_module.EventFactory(
        session_id="s-1", source_type="builder", source_id="opencode"
    )
    monkeypatch.setattr("peep.api.EventFactory", lambda **k: factory)
    captured: list[object] = []

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            captured.append((session, event_factory))

    builder.adapter_type = FakeAdapterType
    run_builder_contract("opencode", "contract")
    assert captured[0][1] is factory


def test_one_adapter_per_invocation(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())
    count: list[object] = []

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            count.append(True)

    builder.adapter_type = FakeAdapterType
    run_builder_contract("opencode", "a")
    run_builder_contract("opencode", "b")
    assert len(count) == 2


def test_contract_constructs_builder_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    constructed: list[object] = []
    _install_builder_session(monkeypatch, _fake_result())

    monkeypatch.setattr(
        "peep.api.BuilderSession",
        type(
            "FB",
            (),
            {
                "__init__": lambda self, adapter: constructed.append(adapter),
                "run_text": lambda self, c: _fake_result(),
            },
        ),
    )
    run_builder_contract("opencode", "contract")
    assert len(constructed) == 1


def test_contract_calls_run_text_once(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    calls: list[str] = []
    _install_builder_session(monkeypatch, _fake_result())

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_text(self, contract):
            calls.append(contract)
            return _fake_result()

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    run_builder_contract("opencode", "contract")
    assert calls == ["contract"]


def test_contract_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    received = _install_builder_session(monkeypatch, _fake_result())
    run_builder_contract("opencode", "exact contract text")
    assert received == ["exact contract text"]


def test_multiline_contract_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    received = _install_builder_session(monkeypatch, _fake_result())
    contract = "line 1\n\nline 2\n  indented\n"
    run_builder_contract("opencode", contract)
    assert received == [contract]


def test_unicode_contract_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    received = _install_builder_session(monkeypatch, _fake_result())
    contract = "\u00e9\u4e2d markdown\n"
    run_builder_contract("opencode", contract)
    assert received == [contract]


def test_empty_contract_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    received = _install_builder_session(monkeypatch, _fake_result())
    run_builder_contract("opencode", "")
    assert received == [""]


def test_returned_result_is_exact_object(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    result = _fake_result()
    _install_builder_session(monkeypatch, result)
    returned = run_builder_contract("opencode", "contract")
    assert returned is result


def test_api_prints_no_stdout(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())
    run_builder_contract("opencode", "contract")
    assert capsys.readouterr().out == ""


def test_api_prints_no_stderr(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _setup_builder(monkeypatch, "opencode")
    _install_builder_session(monkeypatch, _fake_result())
    run_builder_contract("opencode", "contract")
    assert capsys.readouterr().err == ""


def test_file_constructs_builder_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    constructed: list[object] = []

    class FakeBuilderSession:
        def __init__(self, adapter):
            constructed.append(adapter)

        def run_file(self, path):
            return _fake_result()

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    run_builder_file("opencode", Path("x.md"))
    assert len(constructed) == 1


def test_file_calls_run_file_once(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    calls: list[str] = []

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_file(self, path):
            calls.append(str(path))
            return _fake_result()

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    run_builder_file("opencode", Path("x.md"))
    assert calls == ["x.md"]


def test_file_path_passed_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    received: list[object] = []

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_file(self, path):
            received.append(path)
            return _fake_result()

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    path = Path("x.md")
    run_builder_file("opencode", path)
    assert received == [path]


def test_file_api_does_not_read_file(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    path = Path("x.md")

    def fake_open(*args, **kwargs):
        raise AssertionError("api must not read the file")

    monkeypatch.setattr("builtins.open", fake_open)

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_file(self, path):
            return _fake_result()

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    run_builder_file("opencode", path)


def test_file_returned_result_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")
    result = _fake_result()

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_file(self, path):
            return result

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    returned = run_builder_file("opencode", Path("x.md"))
    assert returned is result


def test_file_exception_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_builder(monkeypatch, "opencode")

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_file(self, path):
            raise OSError("no such file")

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    with pytest.raises(OSError) as exc:
        run_builder_file("opencode", Path("missing.md"))
    assert str(exc.value) == "no such file"


def test_adapter_construction_exception_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    builder = _setup_builder(monkeypatch, "opencode")

    class FakeAdapterType:
        def __init__(self, session, event_factory):
            raise RuntimeError("adapter boom")

    builder.adapter_type = FakeAdapterType
    with pytest.raises(RuntimeError) as exc:
        run_builder_contract("opencode", "contract")
    assert str(exc.value) == "adapter boom"


def test_builder_session_construction_exception_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_builder(monkeypatch, "opencode")

    class FakeBuilderSession:
        def __init__(self, adapter):
            raise RuntimeError("session boom")

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    with pytest.raises(RuntimeError) as exc:
        run_builder_contract("opencode", "contract")
    assert str(exc.value) == "session boom"


def test_contract_execution_exception_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_builder(monkeypatch, "opencode")

    class FakeBuilderSession:
        def __init__(self, adapter):
            pass

        def run_text(self, contract):
            raise RuntimeError("execution boom")

    monkeypatch.setattr("peep.api.BuilderSession", FakeBuilderSession)
    with pytest.raises(RuntimeError) as exc:
        run_builder_contract("opencode", "contract")
    assert str(exc.value) == "execution boom"


def test_no_fallback_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    builder = _setup_builder(monkeypatch, "opencode")
    lookups: list[str] = []

    def fake_get(name: str):
        lookups.append(name)
        return builder

    monkeypatch.setattr("peep.api.get_builder", fake_get)
    monkeypatch.setattr("peep.api.is_builder_installed", lambda _b: False)
    with pytest.raises(RuntimeError):
        run_builder_contract("opencode", "contract")
    assert lookups == ["opencode"]


def test_module_all_exact() -> None:
    assert api_module.__all__ == ["run_builder_contract", "run_builder_file"]


def test_package_exports_contract_function() -> None:
    assert peep.run_builder_contract is run_builder_contract


def test_package_exports_file_function() -> None:
    assert peep.run_builder_file is run_builder_file

