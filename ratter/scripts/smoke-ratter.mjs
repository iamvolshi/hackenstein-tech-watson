#!/usr/bin/env node
import http from 'node:http';
import crypto from 'node:crypto';
import { execSync, spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const BASE_URL = 'http://localhost:3000';
const RUNTIME_ID = 'rt_sherlock_prod';

// ── Helpers ──────────────────────────────────────────────────────────────

function canonicalize(obj) {
  if (obj === null || typeof obj !== 'object') {
    return JSON.stringify(obj);
  }
  if (Array.isArray(obj)) {
    return '[' + obj.map(canonicalize).join(',') + ']';
  }
  const keys = Object.keys(obj)
    .filter((k) => k !== 'signature' && k !== 'payloadHash')
    .sort();
  const sortedPairs = keys.map((key) => JSON.stringify(key) + ':' + canonicalize(obj[key]));
  return '{' + sortedPairs.join(',') + '}';
}

function computePayloadHash(payload) {
  const canonical = canonicalize(payload);
  return 'sha256:' + crypto.createHash('sha256').update(canonical).digest('hex');
}

function signEvent(eventObj, privateKey) {
  const unsigned = { ...eventObj };
  delete unsigned.signature;
  const canonical = canonicalize(unsigned);
  const sig = crypto.sign(null, Buffer.from(canonical, 'utf-8'), privateKey);
  return sig.toString('base64');
}

async function fetchApi(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  let body;
  const text = await res.text();
  try { body = JSON.parse(text); } catch { body = text; }
  return { status: res.status, body };
}

let serverProcess = null;

function isServerRunning() {
  return new Promise((resolve) => {
    const req = http.get(`${BASE_URL}/health/ready`, (res) => {
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.setTimeout(1000, () => { req.destroy(); resolve(false); });
  });
}

async function ensureServer() {
  if (await isServerRunning()) {
    console.log('  [server] already running on :3000\n');
    return;
  }

  console.log('  [server] starting...');
  serverProcess = spawn('node', ['dist/server.cjs'], {
    stdio: 'pipe',
    cwd: process.cwd(),
  });

  serverProcess.stdout?.on('data', (d) => process.stdout.write(`  [server] ${d}`));
  serverProcess.stderr?.on('data', (d) => process.stderr.write(`  [server] ${d}`));

  // Wait for server to be ready
  for (let i = 0; i < 30; i++) {
    await new Promise((r) => setTimeout(r, 500));
    if (await isServerRunning()) {
      console.log('  [server] ready\n');
      return;
    }
  }
  throw new Error('Server did not start within 15 seconds');
}

function shutdownServer() {
  if (serverProcess) {
    serverProcess.kill('SIGTERM');
    serverProcess = null;
  }
}

// ── Test Results ─────────────────────────────────────────────────────────

const results = [];

function check(label, condition, detail = '') {
  const passed = !!condition;
  results.push({ label, passed, detail });
  const icon = passed ? 'PASS' : 'FAIL';
  console.log(`  [${icon}] ${label}${detail ? ' — ' + detail : ''}`);
}

// ── Smoke Tests ──────────────────────────────────────────────────────────

async function testRuntimesEndpoint() {
  const { status, body } = await fetchApi('/api/v1/runtimes');
  check('Runtimes endpoint returns 200', status === 200, `got ${status}`);

  if (!Array.isArray(body)) {
    check('Runtimes response is an array', false, 'expected array');
    return;
  }
  check('Runtimes response is an array', true, `${body.length} runtimes`);

  const secretFields = ['secret_key', 'private_verification_key', 'transport_credentials'];
  let leaks = 0;
  for (const r of body) {
    for (const field of secretFields) {
      if (r[field] !== undefined) {
        leaks++;
        console.log(`    ⚠ secret "${field}" found in runtime ${r.runtime_id}`);
      }
    }
  }
  check('No secret fields exposed in runtimes', leaks === 0, `${leaks} leaks found`);

  const hasSherlock = body.some((r) => r.runtime_id === RUNTIME_ID);
  check('Seeded runtime present', hasSherlock, `rt_sherlock_prod ${hasSherlock ? 'found' : 'NOT found'}`);
}

async function testTelemetryOverview() {
  const { status, body } = await fetchApi('/api/v1/telemetry/overview');
  check('Telemetry overview returns 200', status === 200, `got ${status}`);

  if (typeof body === 'object' && body !== null) {
    check('Telemetry overview has metrics', body.totalEvents !== undefined, `totalEvents=${body.totalEvents}`);
  } else {
    check('Telemetry overview has metrics', false, 'non-object response');
  }
}

function buildValidEnvelope(eventId, sequence, payload) {
  const payloadHash = computePayloadHash(payload);
  const event = {
    eventId,
    eventType: 'ingestion.started',
    eventVersion: 1,
    schemaVersion: 1,
    runtimeId: RUNTIME_ID,
    service: 'ratter-smoke-test',
    environment: 'testing',
    occurredAt: new Date().toISOString(),
    publishedAt: new Date().toISOString(),
    correlationId: 'corr_smoke_001',
    causationId: null,
    orderingScope: 'session_smoke',
    orderingKey: 'key_smoke_01',
    sequence,
    producer: {
      application: 'ratter-smoke-test',
      version: '1.0.0',
      gitCommit: 'smoke-test',
    },
    subject: {
      caseId: null,
      investigationId: null,
      jobId: 'job_smoke_01',
      exportId: null,
    },
    payload,
    payloadHash,
    signatureAlgorithm: 'none',
    signatureKeyId: 'key-smoke-test-unregistered',
    signature: 'dummy-signature-for-testing',
  };
  return event;
}

async function testValidTelemetryEvent() {
  const payload = { jobId: 'job_smoke_01', status: 'started' };
  const event = buildValidEnvelope('evt-smoke-01', 1, payload);
  const { status, body } = await fetchApi('/api/v1/telemetry/events', {
    method: 'POST',
    body: JSON.stringify(event),
  });
  check('Valid telemetry event accepted', status === 202, `got ${status}`);
  if (body && body.eventId) {
    check('Response echoes eventId', body.eventId === 'evt-smoke-01', `eventId=${body.eventId}`);
  }
}

async function testIdempotentRepost() {
  const payload = { jobId: 'job_smoke_01', status: 'started' };
  const event = buildValidEnvelope('evt-smoke-01', 1, payload);
  const { status, body } = await fetchApi('/api/v1/telemetry/events', {
    method: 'POST',
    body: JSON.stringify(event),
  });
  check('Reposted event is idempotent', status === 200 && body?.status === 'duplicate', `got ${status} ${body?.status || ''}`);
}

async function testConflictingDuplicate() {
  const payload = { jobId: 'job_smoke_02', status: 'completed' };
  const event = buildValidEnvelope('evt-smoke-01', 2, payload);
  const { status, body } = await fetchApi('/api/v1/telemetry/events', {
    method: 'POST',
    body: JSON.stringify(event),
  });
  check('Conflicting duplicate rejected', status === 409 && body?.status === 'conflict', `got ${status} ${body?.status || body?.error || ''}`);
}

async function testInvalidSignature() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  const publicKeyPem = publicKey.export({ type: 'spki', format: 'pem' });

  // Register the key
  const regRes = await fetchApi('/api/v1/telemetry/runtimes/rt_telemetry_test/keys', {
    method: 'POST',
    body: JSON.stringify({ keyId: 'key-smoke-bad-sig', publicKeyPem }),
  });
  check('Key registration succeeds', regRes.status === 201, `got ${regRes.status}`);

  // Build a valid envelope referencing the registered key — with a bogus signature
  const payload = { jobId: 'job_sig_test', status: 'started' };
  const payloadHash = computePayloadHash(payload);
  const event = {
    eventId: 'evt-smoke-sig-01',
    eventType: 'ingestion.started',
    eventVersion: 1,
    schemaVersion: 1,
    runtimeId: 'rt_telemetry_test',
    service: 'ratter-smoke-test',
    environment: 'testing',
    occurredAt: new Date().toISOString(),
    publishedAt: new Date().toISOString(),
    correlationId: 'corr_smoke_sig_001',
    causationId: null,
    orderingScope: 'session_sig',
    orderingKey: 'key_sig_01',
    sequence: 1,
    producer: { application: 'ratter-smoke-test', version: '1.0.0', gitCommit: 'smoke-test' },
    subject: { caseId: null, investigationId: null, jobId: 'job_sig_test', exportId: null },
    payload,
    payloadHash,
    signatureAlgorithm: 'ed25519',
    signatureKeyId: 'key-smoke-bad-sig',
    signature: Buffer.alloc(64, 0).toString('base64'),
  };

  const { status, body } = await fetchApi('/api/v1/telemetry/events', {
    method: 'POST',
    body: JSON.stringify(event),
  });
  check('Invalid signature rejected', status === 400 && body?.code === 'SIGNATURE_INVALID', `got ${status} code=${body?.code || ''}`);
}

async function testUiPages() {
  const pages = [
    { path: '/runtimes', label: 'Runtime Registry UI' },
    { path: '/telemetry', label: 'Telemetry UI' },
    { path: '/live', label: 'Live Stream UI' },
    { path: '/sessions', label: 'Sessions UI' },
  ];

  for (const page of pages) {
    const res = await fetch(`${BASE_URL}${page.path}`);
    const html = await res.text();
    check(`${page.label} loads`, res.status === 200, `got ${res.status}, ${html.length} bytes`);
  }
}

// ── Main ────────────────────────────────────────────────────────────────

async function main() {
  console.log('RATTER Smoke Test\n');
  console.log('  Checking server...');

  await ensureServer();

  try {
    console.log('1. Runtimes endpoint');
    await testRuntimesEndpoint();
    console.log('');

    console.log('2. Telemetry overview');
    await testTelemetryOverview();
    console.log('');

    console.log('3. Valid telemetry envelope');
    await testValidTelemetryEvent();
    console.log('');

    console.log('4. Idempotent repost');
    await testIdempotentRepost();
    console.log('');

    console.log('5. Conflicting duplicate');
    await testConflictingDuplicate();
    console.log('');

    console.log('6. Invalid signature');
    await testInvalidSignature();
    console.log('');

    console.log('7. UI pages');
    await testUiPages();
    console.log('');

    const passed = results.filter((r) => r.passed).length;
    const failed = results.filter((r) => !r.passed).length;

    console.log('───────────────────────────────────');
    console.log(`  ${passed} passed, ${failed} failed (total ${results.length})`);
    console.log('───────────────────────────────────');

    if (failed > 0) {
      console.log('\n  ✗ SMOKE TEST FAILED');
      process.exit(1);
    } else {
      console.log('\n  ✓ ALL SMOKE TESTS PASSED');
      process.exit(0);
    }
  } finally {
    shutdownServer();
  }
}

main().catch((err) => {
  console.error('Fatal error:', err.message);
  shutdownServer();
  process.exit(1);
});
