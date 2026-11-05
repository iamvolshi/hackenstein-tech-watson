"""SHERLOCK investigates, WATSON tells it — the v0.3 loop.

The real SHERLOCK (CenturionOversight/sherlock, vendored verbatim at
``sherlock/``) and the real WATSON (CenturionOversight/watson,
vendored verbatim at ``watson/``) join the loop:

- SHERLOCK investigates: each observation joins the Sherlock case
  bundle for its chat (``sherlock-case.json``) as canonical evidence
  — source id / file name / case id / uploaded time, the shape
  Sherlock's own ingestion tests use — with the derived judgments
  and the open questions (known unknowns) the record leaves.
  Sherlock's running system is a Firebase web app and does not run
  inside Scribe; the bundle is what it ingests when the case is
  taken there.
- WATSON tells it: the vendored Watson SDK runs one investigation
  over the channel's filed evidence (Native SHERLOCK–Watson
  Protocol v1.1) and returns a conclusion — prose summary,
  confidence, claims with citations. The deterministic analyzer
  runs: one supported claim per evidence item, no model, no key.
  The telling is filed into Curator as a derived judgment.

These tests exercise the adapters (``scribe.sherlock_adapter``,
``scribe.watson_adapter``) — the interface the pipeline uses.
"""
import json

from scribe.peep_adapter import ChatEvent
from scribe.pipeline import ScribePipeline
from scribe.sherlock_adapter import SherlockCase
from scribe import watson_adapter


def _obs(text="Meet Tuesday at 3 at the Harbour Café?",
         sender="Mara", endpoint="Harbour Café — chat with Theo",
         event_id="evt-1"):
    return {
        "when": "2026-11-05T14:03:00Z",
        "source": "demo",
        "endpoint": endpoint,
        "sender": sender,
        "text": text,
        "ratter_seq": 1,
        "event_id": event_id,
    }


def test_sherlock_case_appends_canonical_evidence(tmp_path):
    case = SherlockCase(tmp_path / "sherlock-case.json")
    item = case.append(kinds=["appointment"], **_obs())
    assert item is not None
    assert item["caseId"].startswith("scribe-")
    assert item["fileName"] == "Harbour Café — chat with Theo"
    assert item["hash"]  # content hash, the Curator dedupe key
    assert case.count("Harbour Café — chat with Theo") == 1
    # Same message again appends nothing (dedupe by content hash).
    assert case.append(kinds=["appointment"], **_obs()) is None
    assert case.count() == 1


def test_sherlock_open_questions_are_known_unknowns(tmp_path):
    case = SherlockCase(tmp_path / "sherlock-case.json")
    endpoint = "Harbour Café — chat with Theo"
    # Appointment with no place named -> "where?" is open.
    case.append(kinds=["appointment"],
                **_obs(text="Meet Tuesday at 3?"))
    # Commitment with no time named -> "when?" is open.
    case.append(
        kinds=["commitment"],
        **_obs(text="I will bring the slides.", sender="Theo",
               event_id="evt-2"),
    )
    # Message with no label at all -> unclassified.
    case.append(
        kinds=[], **_obs(text="ok", sender="Theo", event_id="evt-3"),
    )
    questions = case.open_questions(endpoint)
    assert [q["question"] for q in questions] == [
        "appointment named, but no place given",
        "commitment named, but no time given",
        "message filed with no event label",
    ]


def test_sherlock_case_survives_restart(tmp_path):
    path = tmp_path / "sherlock-case.json"
    SherlockCase(path).append(kinds=["appointment"], **_obs())
    again = SherlockCase(path)
    assert again.count() == 1
    assert again.read_all()["cases"]


def test_watson_health(tmp_path):
    result = watson_adapter.health()
    assert result["ok"] is True
    assert result["health"]["protocolVersion"] == "1.1"


def test_watson_telling_is_deterministic_prose(tmp_path):
    conclusion = watson_adapter.tell([
        {"source": "Harbour Café / Mara",
         "content": "Meet Tuesday at 3 at the Harbour Café?"},
        {"source": "Harbour Café / Theo",
         "content": "Yes, I will bring the slides."},
    ])
    assert conclusion["investigation_id"].startswith("inv_")
    assert "meet tuesday at 3" in conclusion["summary"].lower()
    assert "i will bring the slides" in conclusion["summary"].lower()
    assert conclusion["confidence"] == 0.75  # two claims -> 0.75
    assert len(conclusion["claims"]) == 2
    assert all(c["status"] == "supported" for c in conclusion["claims"])
    assert len(conclusion["citations"]) == 2
    # Every citation points at filed evidence, not at thin air.
    cited = {c["evidenceId"] for c in conclusion["citations"]}
    assert cited == {
        c["supportingEvidence"][0]["evidenceId"]
        for c in conclusion["claims"]
    }


def test_watson_telling_is_filed_as_derived_judgment(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    pipe.observe(ChatEvent(
        source="demo",
        endpoint="Harbour Café — chat with Theo",
        sender="Mara",
        text="Meet Tuesday at 3 at the Harbour Café?",
        when="2026-11-05T14:03:00Z",
        kind="message",
        observer="extension",
    ))
    entries = pipe.curator.read_all()
    tellings = [e for e in entries
                if e["what"]["kind"] == "scribe-watson-telling"]
    assert len(tellings) == 1
    telling = tellings[0]
    assert telling["label"] == "judgment"  # derived, never a fact
    assert telling["what"]["confidence"] == 0.6
    assert telling["what"]["reads_fact_hash"]
    assert telling["what"]["investigation_id"].startswith("inv_")
    assert "meet tuesday at 3" in telling["what"]["text"].lower()
    pipe.shutdown()


def test_sherlock_case_and_telling_survive_restart(tmp_path):
    data = tmp_path / "data"
    pipe = ScribePipeline(data)
    pipe.observe(ChatEvent(
        source="demo",
        endpoint="Harbour Café — chat with Theo",
        sender="Mara",
        text="Meet Tuesday at 3 at the Harbour Café?",
        when="2026-11-05T14:03:00Z",
        kind="message",
        observer="extension",
    ))
    pipe.shutdown()

    pipe2 = ScribePipeline(data)
    assert pipe2.sherlock.count() == 1
    bundle = json.loads((data / "sherlock-case.json").read_text())
    assert bundle["cases"]
    check = pipe2.verify_all()
    assert check["sherlock_evidence"] == 1
    assert check["watson_ok"] is True
    pipe2.shutdown()
