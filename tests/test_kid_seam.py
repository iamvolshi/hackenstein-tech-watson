"""The Sherlock KID seam — proper seam, never hard-coded.

Darren's ruling, 2026-11-06: rebind Sherlock to KIDs BEFORE the
Phase 8 build, as a proper seam, KIDs resolved dynamically at
runtime. "You know goddamn well I don't hard code in shit like
that." No baked-in ids anywhere: every binding here comes from
the live K-record, in this run, matched by exact text + channel
+ sender — or the item stays unbound, and nothing is invented.
"""
from scribe.kid_seam import bind_evidence, reconcile_case, resolve_kid
from scribe.peep_adapter import ChatEvent
from scribe.pipeline import ScribePipeline
from scribe.sherlock_adapter import SherlockCase

TEXT = "Meet Tuesday at 3 at the Harbour Café?"
ENDPOINT = "Harbour Café — chat with Theo"


def _observe(pipe):
    return pipe.observe(ChatEvent(
        source="demo", endpoint=ENDPOINT, sender="Mara", text=TEXT,
        when="2026-11-05T14:03:00Z", kind="message", observer="extension",
    ))


def test_new_evidence_is_kid_bound_at_runtime(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    _observe(pipe)
    bundle = pipe.sherlock.read_all()
    items = [e for c in bundle["cases"].values() for e in c["evidence"]]
    assert len(items) == 1
    item = items[0]
    # The binding is the live KATIE record for this turn.
    assert item["kid"] == pipe.resume.kid
    assert item["katie_event_id"]
    turns = pipe.loop.katie.turns()
    assert item["katie_event_id"] == turns[0].event_id
    assert item["day"] == turns[0].day
    assert item["tick"] == turns[0].tick
    assert item["k_start"] == turns[0].k_start
    # The legacy id is kept, not replaced.
    assert item["id"] != item["katie_event_id"]
    pipe.shutdown()


def test_resolve_kid_matches_by_text_channel_sender(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    _observe(pipe)
    binding = resolve_kid(pipe.loop.katie, text=TEXT, endpoint=ENDPOINT,
                          sender="Mara")
    assert binding is not None
    assert binding["kid"] == pipe.resume.kid
    # Wrong sender: no match, no invented binding.
    assert resolve_kid(pipe.loop.katie, text=TEXT, endpoint=ENDPOINT,
                       sender="Theo") is None
    # Unknown text: no match, no invented binding.
    assert resolve_kid(pipe.loop.katie, text="never said this",
                       endpoint=ENDPOINT, sender="Mara") is None
    pipe.shutdown()


def test_legacy_bundle_reconciles_at_runtime(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    _observe(pipe)
    # Strip the binding, as a pre-seam bundle would carry it.
    bundle = pipe.sherlock.read_all()
    for case in bundle["cases"].values():
        for item in case["evidence"]:
            item["kid"] = None
            item["katie_event_id"] = None
    pipe.sherlock._write(bundle)
    result = pipe.reconcile_sherlock()
    assert result == {"bound": 1, "unbound": 0, "already_bound": 0}
    items = [e for c in pipe.sherlock.read_all()["cases"].values()
             for e in c["evidence"]]
    assert items[0]["kid"] == pipe.resume.kid
    # A second reconcile binds nothing new.
    assert pipe.reconcile_sherlock() == {
        "bound": 0, "unbound": 0, "already_bound": 1}
    pipe.shutdown()


def test_unmatched_legacy_evidence_stays_unbound(tmp_path):
    case = SherlockCase(tmp_path / "sherlock-case.json")
    case.append(when="2026-11-05T14:03:00Z", source="demo",
                endpoint=ENDPOINT, sender="Mara", text="a ghost message",
                ratter_seq=1, event_id="evt-ghost")
    pipe = ScribePipeline(tmp_path / "data")
    result = reconcile_case(case, pipe.loop.katie)
    assert result["bound"] == 0
    assert result["unbound"] == 1
    item = [e for c in case.read_all()["cases"].values()
            for e in c["evidence"]][0]
    assert item["kid"] is None
    assert item["katie_event_id"] is None
    pipe.shutdown()


def test_bind_evidence_keeps_legacy_id(tmp_path):
    item = {"id": "evt-1", "text": TEXT}
    bound = bind_evidence(item, {"kid": "K1", "katie_event_id": "E1",
                                 "day": 3, "tick": 7, "k_start": 0})
    assert bound["id"] == "evt-1"
    assert bound["kid"] == "K1"
    assert bound["katie_event_id"] == "E1"
    assert bind_evidence(item, None)["kid"] is None
