from backend.arche.consequence.consequence import ConsequenceRecord
from backend.arche.consequence.consequence_chain import ConsequenceChain


def test_result_chain_preserves_order():
    first = ConsequenceRecord(
        consequence_id="c1",
        event_id="e1",
        outcome="outcome one",
        behavior_change="change one",
        source="test",
        outcome_score=3,
        remediation_required=True,
        remediation_priority="high",
    )
    second = ConsequenceRecord(
        consequence_id="c2",
        event_id="e2",
        outcome="outcome two",
        behavior_change="change two",
        source="test",
        outcome_score=7,
        reinforces_behavior=True,
    )
    chain = ConsequenceChain(
        chain_id="chain1",
        records=(first, second),
        source="test",
    )

    assert chain.record_ids() == ["c1", "c2"]
    assert chain.event_ids() == ["e1", "e2"]
    assert chain.as_prompt_lines() == [first.as_prompt_line(), second.as_prompt_line()]
    data = chain.to_dict()
    assert data["record_ids"] == ["c1", "c2"]
    assert data["records"][0]["outcome_score"] == 3
    assert data["records"][0]["remediation_required"] is True
    assert data["records"][0]["remediation_priority"] == "high"
    assert data["records"][1]["outcome_score"] == 7
    assert data["records"][1]["reinforces_behavior"] is True
