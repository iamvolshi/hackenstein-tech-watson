const { buildEventId, buildSubjectKey } = require('../../telemetry/identifiers');

describe('Telemetry Identifiers', () => {
  test('buildEventId produces deterministic IDs', () => {
    const id1 = buildEventId('sherlock-local', 'ingestion.completed', 'case:case_001', 1);
    const id2 = buildEventId('sherlock-local', 'ingestion.completed', 'case:case_001', 1);
    expect(id1).toBe(id2);
  });

  test('buildEventId changes with different inputs', () => {
    const id1 = buildEventId('sherlock-local', 'ingestion.completed', 'case:case_001', 1);
    const id2 = buildEventId('sherlock-local', 'ingestion.failed', 'case:case_001', 1);
    expect(id1).not.toBe(id2);
  });

  test('buildEventId produces evt_ prefix', () => {
    const id = buildEventId('sherlock-local', 'test.event', 'case:test', 1);
    expect(id).toMatch(/^evt_[a-f0-9]{12}$/);
  });

  test('buildSubjectKey includes all present fields', () => {
    const subject = { caseId: 'case_001', jobId: 'job_001' };
    const key = buildSubjectKey(subject);
    expect(key).toContain('case:case_001');
    expect(key).toContain('job:job_001');
  });

  test('buildSubjectKey returns none for empty subject', () => {
    expect(buildSubjectKey({})).toBe('none');
  });
});
