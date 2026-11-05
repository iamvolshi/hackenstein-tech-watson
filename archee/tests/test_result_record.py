import pytest

from backend.arche.consequence import consequence


def test_result_record_exports_prompt_line():
    record = consequence.ConsequenceRecord(
        consequence_id="c1",
        event_id="e1",
        outcome="outcome",
        behavior_change="change",
        source="test",
    )

    data = record.to_dict()
    assert data["consequence_id"] == "c1"
    assert data["event_id"] == "e1"
    assert data["outcome_score"] == 0
    assert data["remediation_required"] is False
    assert data["remediation_priority"] is None
    assert data["reinforces_behavior"] is False
    assert record.as_prompt_line() == (
        "consequence:c1|event:e1|outcome:outcome|behavior_change:change|"
        "outcome_score:0|remediation_required:false|"
        "remediation_priority:none|reinforces_behavior:false"
    )


def test_result_record_accepts_outcome_fields():
    record = consequence.ConsequenceRecord(
        consequence_id="c2",
        event_id="e2",
        outcome="resolved outcome",
        behavior_change="changed behavior",
        source="test",
        outcome_score=3,
        remediation_required=True,
        remediation_priority="high",
        reinforces_behavior=False,
    )

    data = record.to_dict()
    assert data["outcome_score"] == 3
    assert data["remediation_required"] is True
    assert data["remediation_priority"] == "high"
    assert data["reinforces_behavior"] is False


def test_result_record_validates_outcome_fields():
    with pytest.raises(ValueError):
        consequence.ConsequenceRecord(
            consequence_id="c3",
            event_id="e3",
            outcome="outcome",
            behavior_change="change",
            source="test",
            outcome_score=10,
        )

    with pytest.raises(ValueError):
        consequence.ConsequenceRecord(
            consequence_id="c4",
            event_id="e4",
            outcome="outcome",
            behavior_change="change",
            source="test",
            remediation_priority="now",
        )
