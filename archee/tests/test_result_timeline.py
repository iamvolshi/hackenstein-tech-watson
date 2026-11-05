from backend.arche.consequence.consequence import ConsequenceRecord
from backend.arche.consequence.consequence_chain import ConsequenceChain
from backend.arche.consequence.timeline import (
    build_consequence_timeline,
    consequence_timeline_as_prompt_lines,
    consequence_timeline_entry_from_record,
)


def make_record() -> ConsequenceRecord:
    return ConsequenceRecord(
        consequence_id="c1",
        event_id="e1",
        outcome="outcome",
        behavior_change="change",
        source="test",
        outcome_score=8,
        remediation_required=False,
        reinforces_behavior=True,
        metadata={"phase": "timeline"},
    )


def test_consequence_timeline_entry_from_record():
    entry = consequence_timeline_entry_from_record(make_record(), index=1)

    assert entry.to_dict() == {
        "index": 1,
        "consequence_id": "c1",
        "event_id": "e1",
        "outcome": "outcome",
        "behavior_change": "change",
        "outcome_score": 8,
        "remediation_required": False,
        "remediation_priority": None,
        "reinforces_behavior": True,
        "source": "test",
        "metadata": {"phase": "timeline"},
    }
    assert entry.as_prompt_line() == (
        "consequence_timeline:1|consequence:c1|event:e1|"
        "outcome_score:8|remediation_required:false|"
        "reinforces_behavior:true|outcome:outcome|behavior_change:change"
    )


def test_build_consequence_timeline_preserves_order():
    first = make_record()
    second = ConsequenceRecord(
        consequence_id="c2",
        event_id="e2",
        outcome="second outcome",
        behavior_change="second change",
        source="test",
        outcome_score=2,
        remediation_required=True,
        remediation_priority="urgent",
    )
    chain = ConsequenceChain(chain_id="chain1", records=(first, second), source="test")

    timeline = build_consequence_timeline(chain)

    assert [entry.index for entry in timeline] == [1, 2]
    assert [entry.consequence_id for entry in timeline] == ["c1", "c2"]
    assert [entry.event_id for entry in timeline] == ["e1", "e2"]
    assert timeline[1].remediation_required is True
    assert timeline[1].remediation_priority == "urgent"
    assert consequence_timeline_as_prompt_lines(timeline) == [entry.as_prompt_line() for entry in timeline]
