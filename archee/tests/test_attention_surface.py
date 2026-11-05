from backend.arche.attention_surface import (
    AttentionSelectionReason,
    AttentionSurfaceSource,
    create_attention_candidate,
    create_attention_request,
    create_attention_selection,
    create_attention_surface,
    create_attention_surface_trace,
)
from backend.arche.meaning import (
    MeaningPressureKind,
    create_meaning_pressure,
    create_meaning_pressure_field,
)


def test_surface_creates_request_with_pressure_field():
    pressure = create_meaning_pressure(
        "craftsmanship",
        kind=MeaningPressureKind.IMPORTANCE,
        weight=0.8,
    )
    field = create_meaning_pressure_field(pressures=[pressure])
    surface = create_attention_surface(metadata={"mode": "attention"})

    request = surface.request("what deserves attention", pressure_field=field)

    assert surface.metadata == {"mode": "attention"}
    assert request.subject == "what deserves attention"
    assert request.pressure_field is field


def test_candidate_preserves_source_weight_and_reasons():
    candidate = create_attention_candidate(
        "craftsmanship",
        source=AttentionSurfaceSource.MEANING_PRESSURE,
        source_id="pressure-1",
        weight=0.9,
        reasons=[AttentionSelectionReason.IMPORTANCE],
    )

    assert candidate.subject == "craftsmanship"
    assert candidate.source == AttentionSurfaceSource.MEANING_PRESSURE
    assert candidate.source_id == "pressure-1"
    assert candidate.weight == 0.9
    assert candidate.reasons == [AttentionSelectionReason.IMPORTANCE]


def test_trace_accumulates_candidates_and_selections_without_applying_focus():
    request = create_attention_request("workspace pressure")
    trace = create_attention_surface_trace(
        request=request,
        notes=["records only; applies nothing"],
    )
    candidate = create_attention_candidate(
        "repair note",
        source=AttentionSurfaceSource.PAPER_FOCUS,
        weight=0.6,
    )
    selection = create_attention_selection(
        candidate,
        reason=AttentionSelectionReason.SALIENCE,
        confidence=0.7,
    )

    assert trace.add_candidate(candidate) is candidate
    assert trace.add_selection(selection) is selection
    assert trace.candidates == [candidate]
    assert trace.selections == [selection]
    assert trace.notes == ["records only; applies nothing"]


def test_surface_creates_trace_for_request():
    surface = create_attention_surface()
    request = surface.request("meaning pressure")
    candidate = create_attention_candidate("duty")

    trace = surface.trace(request, candidates=[candidate])

    assert trace.request is request
    assert trace.candidates == [candidate]
    assert trace.selections == []


def test_attention_surface_records_are_serializable():
    pressure = create_meaning_pressure("duty")
    field = create_meaning_pressure_field(pressures=[pressure])
    request = create_attention_request("duty", pressure_field=field)
    candidate = create_attention_candidate("duty", weight=0.5)
    selection = create_attention_selection(candidate, confidence=0.6)
    trace = create_attention_surface_trace(
        request=request,
        candidates=[candidate],
        selections=[selection],
    )

    assert request.as_dict()["subject"] == "duty"
    assert candidate.as_dict()["weight"] == 0.5
    assert selection.as_dict()["candidate"]["subject"] == "duty"
    assert trace.as_dict()["request"]["pressure_field"]["pressures"][0]["theme"] == "duty"
