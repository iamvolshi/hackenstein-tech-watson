from backend.arche.model_discovery import (
    CapabilityLevel,
    DiscoverySource,
    create_model_candidate,
    create_model_discovery,
    create_runtime_capability,
)


def test_model_discovery_records_runtimes_and_candidates_without_invoking_them():
    discovery = create_model_discovery(metadata={"owner": "quartermaster"})
    runtime = create_runtime_capability(
        source=DiscoverySource.OLLAMA,
        available=True,
        version="0.1",
        endpoint="http://localhost:11434",
    )
    candidate = create_model_candidate(
        "local/llama",
        source=DiscoverySource.OLLAMA,
        display_name="Local Llama",
        capability_level=CapabilityLevel.MEDIUM,
        context_window=8192,
        capabilities=["chat"],
    )

    discovery.add_runtime(runtime)
    discovery.add_candidate(candidate)

    assert discovery.metadata == {"owner": "quartermaster"}
    assert discovery.runtimes == [runtime]
    assert discovery.candidates == [candidate]


def test_model_discovery_reports_current_records():
    discovery = create_model_discovery()
    runtime = discovery.add_runtime(create_runtime_capability(source=DiscoverySource.VLLM, available=False))
    candidate = discovery.add_candidate(create_model_candidate("frontier", capability_level=CapabilityLevel.FRONTIER))

    report = discovery.report(notes=["scan complete"], metadata={"scan": "manual"})

    assert report.runtimes == [runtime]
    assert report.candidates == [candidate]
    assert report.notes == ["scan complete"]
    assert report.metadata == {"scan": "manual"}
    assert discovery.reports == [report]


def test_model_discovery_filters_available_runtimes_and_sources():
    discovery = create_model_discovery()
    available = discovery.add_runtime(create_runtime_capability(source=DiscoverySource.LOCAL_API, available=True))
    discovery.add_runtime(create_runtime_capability(source=DiscoverySource.OPENROUTER, available=False))
    local = discovery.add_candidate(create_model_candidate("local", source=DiscoverySource.LOCAL_API))
    discovery.add_candidate(create_model_candidate("remote", source=DiscoverySource.OPENROUTER))

    assert discovery.available_runtimes() == [available]
    assert discovery.candidates_by_source(DiscoverySource.LOCAL_API) == [local]


def test_model_discovery_records_are_serializable():
    discovery = create_model_discovery()
    runtime = create_runtime_capability(metadata={"detected_by": "scan"})
    candidate = create_model_candidate("qwen", metadata={"quant": "gguf"})
    report = discovery.report()

    assert runtime.as_dict()["metadata"] == {"detected_by": "scan"}
    assert candidate.as_dict()["metadata"] == {"quant": "gguf"}
    assert report.as_dict()["candidates"] == []
    assert discovery.as_dict()["report_count"] == 1
