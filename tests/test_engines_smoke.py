"""Engines smoke — the copied engines run, as copied.

These are the bots repo's own contracts, exercised in Scribe:
TEMPE stamps, KATIE births + verifies, ERIE retrieves or
cannot-answers, ELLE derives. Nothing here re-tests the engines
in full; that is their own suites' job.
"""
from scribe import arche_boot
from scribe.engines import EngineLoop
from scribe.engines.elle import ElleEngine
from scribe.engines.erie import ErieRetriever
from scribe.engines.tempe import TempeSocket


def test_tempe_day_is_the_only_constant():
    socket = TempeSocket()
    stamp = socket.stamp()
    assert stamp.absolute_day > 20000  # days since 1970-01-01
    assert stamp.year_length in (365, 366)
    assert 0 <= stamp.day_index < stamp.year_length


def test_arche_boot_mints_kid_and_verifies(tmp_path):
    loop, resume = arche_boot.boot(tmp_path / "engines")
    assert resume.kid and len(resume.kid) == 32
    assert resume.chain_ok is True
    assert resume.turns_total == 0
    arche_boot.shutdown(loop)


def test_katie_turn_round_trips_and_verifies(tmp_path):
    loop = EngineLoop(data_dir=tmp_path)
    loop.boot()
    ctx = loop.run(user_text="Meet Tuesday at 3?", channel_id=7,
                   trigger="test", author_name="Mara")
    assert ctx.record.kid and len(ctx.record.kid) == 32
    ok, detail = loop.katie.verify_chain()
    assert ok, detail
    assert len(loop.katie.turns(7)) == 1


def test_erie_retrieves_or_cannot_answer():
    retriever = ErieRetriever()
    pool = [{"content": "Meet Tuesday at 3 at the Harbour Café?",
             "day": 20762, "tick": 1, "kid": "k", "event_id": "e",
             "author_name": "Mara"}]
    found = retriever.retrieve(pool=pool, query="When do we meet Tuesday?")
    assert found.found is True
    assert found.hits[0].text.startswith("Meet Tuesday")
    missing = retriever.retrieve(pool=pool, query="quantum banana firmware")
    assert missing.found is False


def test_elle_derives_nothing_from_plain_pool():
    engine = ElleEngine()
    lessons = engine.derive(
        history=[{"role": "user", "content": "hello there",
                  "author_name": "Mara", "day": 20762, "tick": 1}],
        day=20762, tick=1,
    )
    assert lessons == []
