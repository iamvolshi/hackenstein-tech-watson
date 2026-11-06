"""Phase 5 — Director: ARCHEE's boot is the ONE boot.

The unified boot (``ArcheeEngine`` with a data dir) boots ARCHEngine
and then the engine loop under it; turns through ARCHEE carry the
loop's engine context to the provider in the request's system-prompt
slot. The old standalone loop boot survives only as a thin delegate
(``scribe.arche_boot``) over this same boot — one path, never two.

Fictional demo-style content only (Harbour Cafe chat, same style as
the Phase 3 check). No live observation, no model, MockProvider only.
"""
import json
import shutil
from pathlib import Path

import pytest

from scribe import arche_boot
from scribe.archee_adapter import ArcheeEngine
from scribe.engines.katie import KatieError
from scribe.pipeline import ScribePipeline

from backend.arche.providers.base import BaseProvider
from backend.arche.providers.mock_provider import MockProvider

MOCK_REPLY = "Hello! I am Brunel. How can I help you today?"

# Fictional demo chat, same style as the Phase 3 check.
SEED = [
    ("Mara", "Coffee tomorrow at the Harbour Café?"),
    ("Theo", "Meet Tuesday at 3 at the Harbour Café, I'll bring the pastries"),
    ("Mara", "I love harbour coffee, the dark roast is the best"),
    ("Theo", "Harbour mornings are the best, the light on the water"),
    ("Mara", "I'll bring the notebook, the harbour one with the blue cover"),
    ("Theo", "See you Tuesday at 3 then"),
]

PREFERENCE_LESSON = "Mara loves harbour coffee, the dark roast is the best"
REPETITION_LESSON = "'harbour' comes up often — a recurring topic"


class RecordingProvider(BaseProvider):
    """Capture the exact request the provider receives, then answer like Mock."""

    def __init__(self) -> None:
        self.requests = []
        self._mock = MockProvider()

    def generate(self, request):
        self.requests.append(request)
        return self._mock.generate(request)


def seed_loop(loop, channel_id=7):
    """File the fictional chat through the loop (user turn + reply each)."""
    for author, text in SEED:
        ctx = loop.run(
            user_text=text, channel_id=channel_id,
            trigger="test", author_name=author,
        )
        loop.record_reply(
            channel_id=channel_id, reply="noted", ctx=ctx, author_name="Scribe"
        )


def test_unified_boot_mints_kid_and_all_four_engines_up(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    assert engine.booted is True
    assert engine.cartridges() == ("brunel",)
    assert engine.resume is not None
    assert len(engine.resume.kid) == 32
    assert engine.resume.chain_ok is True
    assert engine.resume.turns_total == 0

    # TEMPE stamps, KATIE registers, ERIE retrieves, ELLE derives.
    seed_loop(engine.loop)
    ctx = engine.loop.run(
        user_text="When do we meet Tuesday?", channel_id=7,
        trigger="test", author_name="Mara",
    )
    assert ctx.stamp.absolute_day > 20000
    assert ctx.record.kid == engine.resume.kid
    assert ctx.erie.found is True
    assert "Meet Tuesday at 3" in ctx.erie.hits[0].text
    assert PREFERENCE_LESSON in engine.loop.elle.lessons()
    assert REPETITION_LESSON in engine.loop.elle.lessons()
    ok, detail = engine.loop.katie.verify_chain()
    assert ok, detail
    engine.shutdown()


def test_archee_turn_carries_loop_context_to_provider(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    seed_loop(engine.loop)
    session_id = engine.new_session()
    meta = engine.session_metadata(session_id)
    assert meta["scribe_kid"] == engine.resume.kid
    assert meta["scribe_boot_day"] == engine.loop.katie.turns()[0].day

    recording = RecordingProvider()
    reply = engine.turn(
        session_id, "When do we meet Tuesday?",
        recording, channel_id=7, author_name="Mara",
    )
    assert reply == MOCK_REPLY
    assert len(recording.requests) == 1
    system_prompt = recording.requests[0].system_prompt
    kid = engine.resume.kid
    day = engine.loop.katie.turns()[0].day
    # The provider-side request carries the loop context, verbatim.
    assert kid in system_prompt
    assert f"absolute day {day}" in system_prompt
    assert "Meet Tuesday at 3 at the Harbour Café" in system_prompt
    assert PREFERENCE_LESSON in system_prompt
    assert REPETITION_LESSON in system_prompt
    # Same block the adapter kept, and the engine recorded the turn.
    assert engine.last_context_text == engine.last_context.to_text()
    assert kid in engine.last_context_text
    assert engine.session_turns(session_id) == [
        ("When do we meet Tuesday?", MOCK_REPLY)
    ]
    turns = engine.loop.katie.turns(7)
    assert turns[-2].content == "When do we meet Tuesday?"
    assert turns[-1].content == MOCK_REPLY
    ok, detail = engine.loop.katie.verify_chain()
    assert ok, detail
    engine.shutdown()


def test_archee_turn_cannot_answer_path(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    seed_loop(engine.loop)
    session_id = engine.new_session()
    recording = RecordingProvider()
    reply = engine.turn(
        session_id, "What is the name of Theo's dog?",
        recording, channel_id=7, author_name="Mara",
    )
    assert reply == MOCK_REPLY
    assert engine.last_context.erie.found is False
    assert engine.last_context.erie.hits == []
    # Explicit cannot-answer, never a guess — in the context and in
    # the request the provider actually received.
    assert "no record of this in the K-record" in engine.last_context_text
    assert "no record of this in the K-record" in recording.requests[0].system_prompt
    # No guessed answer anywhere in the provider request: the
    # question names a dog, the context names no dog at all.
    assert "dog" not in recording.requests[0].system_prompt.lower()
    engine.shutdown()


def test_elle_lesson_filed_derived_and_gossip_gray(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    seed_loop(engine.loop)
    assert PREFERENCE_LESSON in engine.loop.elle.lessons()

    # Filed as derived, never as fact: the lessons log carries kind
    # "derived" and source "derived:<rule>"; the K-record holds
    # turns only, no lesson text.
    entries = [
        json.loads(line)
        for line in (tmp_path / "engines" / "elle-lessons.jsonl")
        .read_text(encoding="utf-8").splitlines()
    ]
    pref = [e for e in entries if e["text"] == PREFERENCE_LESSON]
    assert len(pref) == 1
    assert pref[0]["kind"] == "derived"
    assert pref[0]["source"] == "derived:preference"
    assert PREFERENCE_LESSON not in (tmp_path / "engines" / "k-record.jsonl").read_text()

    # Gossip stays GRAY, no Rule: a bare coordinator progression
    # turn (no CognitiveProvider) returns no rule, no judgment.
    from scribe.engines.elle import ElleEngine  # noqa: F401 — puts elle src on path
    from elle.domain.event import Event
    from elle.domain.scope import RuleScope
    from elle.learning.slow_path import SlowPathCoordinator

    coordinator = SlowPathCoordinator()
    event = Event.create(
        "chat_message",
        payload={"content": "I love harbour coffee", "thesis": PREFERENCE_LESSON},
        metadata={"day": 20762, "tick": 1},
    )
    result = coordinator.run_progression_turn(
        event=event,
        scope=RuleScope.project("scribe"),
        thesis=PREFERENCE_LESSON,
        observations=[],
        existing_gossip=None,
    )
    assert result.rule is None
    assert result.cognitive_response is None
    assert str(result.gossip.state) == "GossipState.GRAY"
    engine.shutdown()


def test_chains_verify_and_reboot_reloads_same_kid(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    seed_loop(engine.loop)
    session_id = engine.new_session()
    engine.turn(session_id, "When do we meet Tuesday?", channel_id=7)
    ok, detail = engine.loop.katie.verify_chain()
    assert ok, detail
    turns_before = len(engine.loop.katie.turns())
    assert detail == f"{turns_before} entries, chain intact"
    kid = engine.resume.kid
    engine.shutdown()

    rebooted = ArcheeEngine(tmp_path / "engines")
    assert rebooted.resume.kid == kid
    # Same turns, plus the exit-append chain entry from shutdown —
    # the exit-append is a session record, not a turn, so the turn
    # count is unchanged while the chain grows by one.
    assert rebooted.resume.turns_total == turns_before
    assert len(rebooted.loop.katie.turns()) == turns_before
    ok, detail = rebooted.loop.katie.verify_chain()
    assert ok, detail
    assert detail == f"{turns_before + 1} entries, chain intact"
    rebooted.shutdown()


def test_tamper_fails_unified_boot_closed(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    seed_loop(engine.loop)
    engine.shutdown()

    copy_dir = tmp_path / "copy"
    shutil.copytree(tmp_path / "engines", copy_dir)
    record_path = copy_dir / "k-record.jsonl"
    lines = record_path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    assert first["k_start"] == 0
    first["k_start"] = 1  # flipped value on the COPY, never the real dir
    lines[0] = json.dumps(first, sort_keys=True)
    record_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(KatieError):
        ArcheeEngine(copy_dir)


def test_one_boot_path_delegate_and_pipeline(tmp_path):
    # The old entry point still works — because it delegates to the
    # unified boot, and reloads the same KID on the same record.
    loop, resume = arche_boot.boot(tmp_path / "engines")
    assert len(resume.kid) == 32
    arche_boot.shutdown(loop)
    engine = ArcheeEngine(tmp_path / "engines")
    assert engine.resume.kid == resume.kid
    engine.shutdown()

    # The live path contains exactly one boot: the pipeline boots
    # through ArcheeEngine and never mentions the old module.
    root = Path(__file__).resolve().parent.parent
    pipeline_src = (root / "scribe" / "pipeline.py").read_text(encoding="utf-8")
    assert "ArcheeEngine(" in pipeline_src
    assert "arche_boot" not in pipeline_src
    boot_src = (root / "scribe" / "arche_boot.py").read_text(encoding="utf-8")
    assert "ArcheeEngine(data_dir)" in boot_src

    pipe = ScribePipeline(tmp_path / "pipe")
    assert isinstance(pipe.archee, ArcheeEngine)
    assert pipe.loop is pipe.archee.loop
    assert pipe.resume.kid == pipe.archee.resume.kid
    pipe.shutdown()
