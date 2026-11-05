from backend.arche import consequence


def test_consequence_package_exports_timeline_helpers():
    record = consequence.ConsequenceRecord(
        consequence_id="c1",
        event_id="e1",
        outcome="outcome",
        behavior_change="change",
        source="test",
    )
    chain = consequence.ConsequenceChain(chain_id="chain1", records=(record,), source="test")

    timeline = consequence.build_consequence_timeline(chain)

    assert isinstance(timeline[0], consequence.ConsequenceTimelineEntry)
    assert consequence.consequence_timeline_entry_from_record(record, 1) == timeline[0]
    assert consequence.consequence_timeline_as_prompt_lines(timeline) == [timeline[0].as_prompt_line()]
