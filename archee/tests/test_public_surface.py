import backend.arche as arche


def test_workspace_public_surface_exports():
    assert arche.PAPER_STACK_VERSION
    assert arche.PAPER_FOCUS_VERSION
    assert arche.WORKING_SESSION_VERSION

    assert arche.PaperStack
    assert arche.PaperFocus
    assert arche.WorkingSession

    assert arche.create_paper_stack
    assert arche.create_working_session


def test_dialogue_public_surface_exports():
    assert arche.CONVERSATION_VERSION

    assert arche.Conversation
    assert arche.TurnRecord

    assert arche.create_conversation
    assert arche.create_turn_record


def test_expression_cache_public_surface_exports():
    assert arche.EXPRESSION_CACHE_VERSION

    assert arche.ExpressionCache
    assert arche.ExpressionEntry
    assert arche.ExpressionFragment
    assert arche.ExpressionCacheStatus

    assert arche.create_expression_cache
    assert arche.create_expression_entry
    assert arche.create_expression_fragment


def test_recall_surface_public_surface_exports():
    assert arche.RECALL_SURFACE_VERSION

    assert arche.RecallSurface
    assert arche.RecallTrace
    assert arche.RecallRequest
    assert arche.RecallCandidate
    assert arche.RecallHit
    assert arche.RecallSource

    assert arche.create_recall_surface
    assert arche.create_recall_trace
    assert arche.create_recall_request
    assert arche.create_recall_candidate
    assert arche.create_recall_hit


def test_reflection_public_surface_exports():
    assert arche.REFLECTION_VERSION

    assert arche.ReflectionSource
    assert arche.ReflectionTrigger
    assert arche.ReflectionSession
    assert arche.ReflectionRequest
    assert arche.ReflectionCandidate
    assert arche.ReflectionInsight
    assert arche.ReflectionTrace

    assert arche.create_reflection_session
    assert arche.create_reflection_request
    assert arche.create_reflection_candidate
    assert arche.create_reflection_insight
    assert arche.create_reflection_trace


def test_meaning_public_surface_exports():
    assert arche.MEANING_VERSION

    assert arche.ImpressionRecord
    assert arche.MythRecord
    assert arche.MeaningRecord
    assert arche.MeaningSource
    assert arche.MeaningPressure
    assert arche.MeaningPressureKind
    assert arche.MeaningPressureField

    assert arche.create_impression_record
    assert arche.create_myth_record
    assert arche.create_meaning_record
    assert arche.create_meaning_pressure
    assert arche.create_meaning_pressure_field


def test_attention_surface_public_surface_exports():
    assert arche.ATTENTION_SURFACE_VERSION

    assert arche.AttentionSurface
    assert arche.AttentionRequest
    assert arche.AttentionCandidate
    assert arche.AttentionSelection
    assert arche.AttentionSelectionReason
    assert arche.AttentionSurfaceSource
    assert arche.AttentionSurfaceTrace

    assert arche.create_attention_surface
    assert arche.create_attention_request
    assert arche.create_attention_candidate
    assert arche.create_attention_selection
    assert arche.create_attention_surface_trace


def test_adapter_public_surface_exports():
    assert arche.ADAPTER_VERSION

    assert arche.Adapter
    assert arche.AdapterKind
    assert arche.AdapterRequest
    assert arche.AdapterResult
    assert arche.AdapterResultStatus
    assert arche.AdapterStatus
    assert arche.AdapterSurface

    assert arche.create_adapter
    assert arche.create_adapter_request
    assert arche.create_adapter_surface


def test_audit_public_surface_exports():
    assert arche.AUDIT_VERSION

    assert arche.AuditAspect
    assert arche.AuditHistory
    assert arche.AuditJudgment
    assert arche.AuditObservation
    assert arche.AuditRecord
    assert arche.AuditSurface

    assert arche.create_audit_history
    assert arche.create_audit_observation
    assert arche.create_audit_record
    assert arche.create_audit_surface


def test_diagnostics_public_surface_exports():
    assert arche.DIAGNOSTICS_VERSION

    assert arche.DiagnosticHistory
    assert arche.DiagnosticLevel
    assert arche.DiagnosticRecord
    assert arche.DiagnosticSource
    assert arche.ObservabilitySurface
    assert arche.StatisticsSurface

    assert arche.create_diagnostic_history
    assert arche.create_diagnostic_record
    assert arche.create_observability_surface
    assert arche.create_statistics_surface


def test_seed_history_public_surface_exports():
    assert arche.SEED_HISTORY_VERSION

    assert arche.SeedHistory
    assert arche.SeedKind
    assert arche.SeedRecord
    assert arche.SeedStatus
    assert arche.SeedSurface

    assert arche.create_seed_history
    assert arche.create_seed_record
    assert arche.create_seed_surface


def test_workspace_bones_construct_from_public_surface():
    paper = arche.create_working_paper(
        arche.create_artifact_record("Working note", "content")
    )
    stack = arche.create_paper_stack([paper])
    session = arche.create_working_session(stack=stack)

    assert session.stack.active_paper() is None
    assert session.stack.get(paper.artifact.manifest.artifact_id) is paper


def test_memory_surface_bones_construct_from_public_surface():
    cache = arche.create_expression_cache()
    surface = arche.create_recall_surface()
    conversation = arche.create_conversation()

    entry = cache.remember("hello")
    request = surface.request("hello")
    turn = conversation.append_turn("user", "hello")

    assert entry.text() == "hello"
    assert request.query == "hello"
    assert turn.content == "hello"


def test_reflection_bones_construct_from_public_surface():
    session = arche.create_reflection_session()
    request = session.request(
        "friendship",
        trigger=arche.ReflectionTrigger.MANUAL,
    )
    trace = session.trace(request)
    candidate = arche.create_reflection_candidate("old memory")
    insight = arche.create_reflection_insight("possible lesson")

    trace.add_candidate(candidate)
    trace.add_insight(insight)

    assert request.sources == [
        arche.ReflectionSource.LONG_TERM_STORE,
        arche.ReflectionSource.IMPRESSION,
        arche.ReflectionSource.MYTH,
    ]
    assert len(trace.candidates) == 1
    assert len(trace.insights) == 1


def test_meaning_bones_construct_from_public_surface():
    impression = arche.create_impression_record("warm shop", tags=["craft"])
    myth = arche.create_myth_record("Careful work protects people.")
    meaning = arche.create_meaning_record(
        "craftsmanship",
        "The work deserves care.",
        source_ids=[impression.impression_id, myth.myth_id],
    )
    pressure = arche.create_meaning_pressure(
        "craftsmanship",
        kind=arche.MeaningPressureKind.IMPORTANCE,
        meaning_ids=[meaning.meaning_id],
    )
    field = arche.create_meaning_pressure_field()

    field.add_pressure(pressure)

    assert impression.subject == "warm shop"
    assert myth.statement == "Careful work protects people."
    assert meaning.theme == "craftsmanship"
    assert field.pressures == [pressure]


def test_attention_surface_bones_construct_from_public_surface():
    pressure = arche.create_meaning_pressure(
        "craftsmanship",
        kind=arche.MeaningPressureKind.IMPORTANCE,
        weight=0.8,
    )
    field = arche.create_meaning_pressure_field(pressures=[pressure])
    surface = arche.create_attention_surface()
    request = surface.request("what deserves attention", pressure_field=field)
    candidate = arche.create_attention_candidate(
        "craftsmanship",
        source=arche.AttentionSurfaceSource.MEANING_PRESSURE,
        source_id=pressure.pressure_id,
        weight=0.8,
        reasons=[arche.AttentionSelectionReason.IMPORTANCE],
    )
    selection = arche.create_attention_selection(
        candidate,
        reason=arche.AttentionSelectionReason.IMPORTANCE,
        confidence=0.7,
    )
    trace = surface.trace(
        request,
        candidates=[candidate],
        selections=[selection],
        notes=["records only; applies nothing"],
    )

    assert request.pressure_field is field
    assert candidate.subject == "craftsmanship"
    assert selection.candidate is candidate
    assert trace.request is request
    assert trace.notes == ["records only; applies nothing"]


def test_adapter_bones_construct_from_public_surface():
    surface = arche.create_adapter_surface()
    adapter = arche.create_adapter(
        "mcp",
        kind=arche.AdapterKind.MCP,
        status=arche.AdapterStatus.AVAILABLE,
    )
    request = arche.create_adapter_request(
        "mcp",
        "translate repo resource",
        proposed_payload={"resource": "repo"},
    )

    surface.register(adapter)
    result = surface.translate(request)

    assert surface.adapters["mcp"] is adapter
    assert result.status == arche.AdapterResultStatus.TRANSLATED
    assert result.translated_payload["adapter"] == "mcp"


def test_audit_bones_construct_from_public_surface():
    observation = arche.create_audit_observation(
        arche.AuditAspect.AUTHORITY,
        value="explicit",
        confidence=0.9,
    )
    record = arche.create_audit_record(
        "authority matched behavior",
        judgment=arche.AuditJudgment.JUSTIFIED,
        observations=[observation],
    )
    history = arche.create_audit_history(records=[record])
    surface = arche.create_audit_surface(history=history)

    assert record.observations == [observation]
    assert history.by_judgment(arche.AuditJudgment.JUSTIFIED) == [record]
    assert surface.snapshot()["history"]["record_count"] == 1


def test_diagnostics_bones_construct_from_public_surface():
    record = arche.create_diagnostic_record(
        "tool security warning",
        level=arche.DiagnosticLevel.WARNING,
        source=arche.DiagnosticSource.TOOL_SECURITY,
    )
    history = arche.create_diagnostic_history(records=[record])
    statistics = arche.create_statistics_surface()
    surface = arche.create_observability_surface(history=history, statistics=statistics)

    assert history.by_level(arche.DiagnosticLevel.WARNING) == [record]
    assert history.by_source(arche.DiagnosticSource.TOOL_SECURITY) == [record]
    assert surface.snapshot()["statistics"]["sources"] == {"tool_security": 1}


def test_seed_history_bones_construct_from_public_surface():
    record = arche.create_seed_record(
        "relationship hypothesis",
        kind=arche.SeedKind.RELATIONSHIP,
        status=arche.SeedStatus.ACTIVE,
    )
    history = arche.create_seed_history(records=[record])
    surface = arche.create_seed_surface(history=history)

    assert history.by_kind(arche.SeedKind.RELATIONSHIP) == [record]
    assert history.by_status(arche.SeedStatus.ACTIVE) == [record]
    assert surface.snapshot()["history"]["record_count"] == 1
