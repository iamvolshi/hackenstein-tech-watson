from backend.arche.statistics_history import PatternKind, TrendDirection, create_pattern_record, create_statistics_history, create_statistics_history_surface, create_trend_record


def test_statistics_history_records_and_surface():
    pattern = create_pattern_record('latency', kind=PatternKind.FREQUENCY, count=3)
    trend = create_trend_record('latency', direction=TrendDirection.RISING)
    history = create_statistics_history(patterns=[pattern], trends=[trend])
    surface = create_statistics_history_surface(history=history)

    assert history.pattern_count if hasattr(history,'pattern_count') else len(history.patterns)==1
    assert len(history.trends) == 1
    assert surface.snapshot()['history']['pattern_count'] == 1
