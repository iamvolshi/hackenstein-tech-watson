import { createServer } from '../src/server.js';
import { mapCitationToEvidence, runReport } from '../src/report.js';
import type { Server } from 'node:http';
import type { AddressInfo } from 'node:net';

const FACT_ONE = {
  source: 'frankenstein',
  content: 'Victor Frankenstein created the monster.',
  kid: 'k-0001',
};

const FACT_TWO = {
  source: 'frankenstein',
  content: 'The monster was assembled from stolen body parts.',
  kid: 'k-0002',
};

describe('mapCitationToEvidence', () => {
  it('keeps the KID in the Watson evidence source', () => {
    const evidence = mapCitationToEvidence(FACT_ONE);
    expect(evidence.source).toBe('katie:k-0001');
    expect(evidence.content).toBe(FACT_ONE.content);
  });

  it('falls back to the citation source when there is no KID', () => {
    const evidence = mapCitationToEvidence({
      source: 'frankenstein',
      content: 'The monster asked for a companion.',
    });
    expect(evidence.source).toBe('frankenstein');
  });
});

describe('runReport', () => {
  it('returns a conclusion with summary, confidence, claims and citations carrying KIDs', async () => {
    const result = await runReport({
      question: 'Who created the monster?',
      answer: 'Victor Frankenstein created the monster.',
      citations: [FACT_ONE, FACT_TWO],
    });

    expect(result.investigationId).toBeTruthy();
    expect(result.mode).toBe('deterministic');
    // Watson's deterministic summary lowercases the first letter of each claim.
    expect(result.summary.toLowerCase()).toContain('victor frankenstein created the monster');
    expect(result.confidence).toBeGreaterThan(0);
    expect(result.claims).toHaveLength(2);
    expect(result.citations).toHaveLength(2);
    expect(result.citations.map((c) => c.kid).sort()).toEqual(['k-0001', 'k-0002']);
    expect(result.citations.map((c) => c.source)).toEqual(['frankenstein', 'frankenstein']);
    expect(result.evidence).toHaveLength(2);
    expect(result.evidence.map((e) => e.kid).sort()).toEqual(['k-0001', 'k-0002']);
    // Every claim traces to evidence whose source names its KID.
    const evidenceById = new Map(result.evidence.map((e) => [e.evidenceId, e]));
    for (const claim of result.claims) {
      expect(claim.supportingEvidence.length).toBeGreaterThan(0);
      for (const ref of claim.supportingEvidence) {
        expect(evidenceById.get(ref.evidenceId)?.kid).toBeTruthy();
      }
    }
  });

  it('handles an empty citations list cleanly', async () => {
    const result = await runReport({
      question: 'Who created the monster?',
      answer: 'I do not know.',
      citations: [],
    });

    expect(result.investigationId).toBeNull();
    expect(result.confidence).toBe(0);
    expect(result.claims).toEqual([]);
    expect(result.citations).toEqual([]);
    expect(result.evidence).toEqual([]);
    expect(result.summary).toContain('No cited facts');
  });

  it('rejects a missing question', async () => {
    await expect(
      runReport({ question: '  ', citations: [FACT_ONE] }),
    ).rejects.toThrow('question is required');
  });
});

describe('HTTP server', () => {
  let server: Server;
  let baseUrl: string;

  beforeAll((done) => {
    server = createServer();
    server.listen(0, '127.0.0.1', () => {
      const address = server.address() as AddressInfo;
      baseUrl = `http://127.0.0.1:${address.port}`;
      done();
    });
  });

  afterAll((done) => {
    server.close(() => done());
  });

  it('GET /health reports the bridge is up', async () => {
    const response = await fetch(`${baseUrl}/health`);
    expect(response.status).toBe(200);
    const body = (await response.json()) as Record<string, unknown>;
    expect(body.ok).toBe(true);
    expect(body.service).toBe('watson-bridge');
    expect(body.mode).toBe('deterministic');
  });

  it('POST /report returns a Watson conclusion for cited facts', async () => {
    const response = await fetch(`${baseUrl}/report`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        question: 'Who created the monster?',
        answer: 'Victor Frankenstein created the monster.',
        citations: [FACT_ONE, FACT_TWO],
      }),
    });
    expect(response.status).toBe(200);
    const body = (await response.json()) as Record<string, unknown>;
    expect(typeof body.summary).toBe('string');
    expect((body.summary as string).length).toBeGreaterThan(0);
    expect(body.confidence as number).toBeGreaterThan(0);
    expect((body.claims as unknown[]).length).toBe(2);
    expect((body.citations as unknown[]).length).toBe(2);
    const kids = ((body.citations as { kid: string }[]).map((c) => c.kid)).sort();
    expect(kids).toEqual(['k-0001', 'k-0002']);
  });

  it('POST /report with empty citations returns a clean empty conclusion', async () => {
    const response = await fetch(`${baseUrl}/report`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        question: 'Who created the monster?',
        citations: [],
      }),
    });
    expect(response.status).toBe(200);
    const body = (await response.json()) as Record<string, unknown>;
    expect(body.confidence).toBe(0);
    expect(body.claims).toEqual([]);
    expect(body.citations).toEqual([]);
  });

  it('POST /report with bad JSON returns 400', async () => {
    const response = await fetch(`${baseUrl}/report`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: '{not json',
    });
    expect(response.status).toBe(400);
  });
});

describe('CORS (Hackenstein calls from the browser)', () => {
  let server: Server;
  let base: string;
  const saved = process.env['WATSON_CORS_ORIGINS'];

  beforeAll(async () => {
    server = createServer();
    await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });

  afterAll(async () => {
    process.env['WATSON_CORS_ORIGINS'] = saved;
    await new Promise<void>((done) => server.close(() => done()));
  });

  it('answers a preflight and allows any origin when none is configured', async () => {
    delete process.env['WATSON_CORS_ORIGINS'];
    const pre = await fetch(`${base}/report`, {
      method: 'OPTIONS',
      headers: { origin: 'https://hackenstein.example', 'access-control-request-method': 'POST' },
    });
    expect(pre.status).toBe(204);
    expect(pre.headers.get('access-control-allow-origin')).toBe('*');
    expect(pre.headers.get('access-control-allow-headers')).toBe('content-type');
    const res = await fetch(`${base}/report`, {
      method: 'POST',
      headers: { origin: 'https://hackenstein.example', 'content-type': 'application/json' },
      body: JSON.stringify({ question: 'Who created the monster?', citations: [FACT_ONE] }),
    });
    expect(res.status).toBe(200);
    expect(res.headers.get('access-control-allow-origin')).toBe('*');
  });

  it('allows only the configured origins when they are set', async () => {
    process.env['WATSON_CORS_ORIGINS'] = 'https://hackenstein.example';
    const ok = await fetch(`${base}/health`, { headers: { origin: 'https://hackenstein.example' } });
    expect(ok.headers.get('access-control-allow-origin')).toBe('https://hackenstein.example');
    const other = await fetch(`${base}/health`, { headers: { origin: 'https://elsewhere.example' } });
    expect(other.headers.get('access-control-allow-origin')).toBeNull();
  });
});
