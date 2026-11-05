const crypto = require('crypto');

const DEFAULTS = {
  enabled: false,
  baseUrl: 'http://localhost:3001',
  runtimeId: 'sherlock-local',
  authToken: '',
  signingKey: '',
  signingKeyId: 'sherlock-local-2026-01',
  requestTimeoutMs: 3000,
  maxAttempts: 8,
  batchSize: 50,
  leaseMs: 30000,
  maxEnvelopeSizeBytes: 65536,
  maxPayloadSizeBytes: 16384,
  maxStringLength: 1024,
  maxArrayLength: 100,
  maxObjectDepth: 8,
  warningPendingCount: 1000,
  criticalPendingCount: 10000,
  warningPendingAgeMs: 3600000,
  criticalPendingAgeMs: 86400000,
  retentionDeliveredDays: 30,
  retentionDeadLetteredDays: 90,
};

function env(key) {
  return process.env[key] || '';
}

function boolEnv(key) {
  const v = process.env[key];
  if (v === 'true' || v === '1') return true;
  if (v === 'false' || v === '0') return false;
  if (v === undefined || v === '') return undefined;
  return undefined;
}

let cachedConfig = null;

function load() {
  if (cachedConfig) return cachedConfig;

  const enabledRaw = boolEnv('RATTER_TELEMETRY_ENABLED');
  const enabled = enabledRaw !== undefined ? enabledRaw : DEFAULTS.enabled;

  cachedConfig = Object.freeze({
    enabled,
    baseUrl: env('RATTER_BASE_URL') || DEFAULTS.baseUrl,
    runtimeId: env('RATTER_RUNTIME_ID') || DEFAULTS.runtimeId,
    authToken: env('RATTER_TELEMETRY_AUTH_TOKEN') || DEFAULTS.authToken,
    signingKey: env('RATTER_TELEMETRY_SIGNING_KEY') || DEFAULTS.signingKey,
    signingKeyId: env('RATTER_TELEMETRY_SIGNING_KEY_ID') || DEFAULTS.signingKeyId,
    requestTimeoutMs: parseInt(env('RATTER_TELEMETRY_REQUEST_TIMEOUT_MS'), 10) || DEFAULTS.requestTimeoutMs,
    maxAttempts: parseInt(env('RATTER_TELEMETRY_MAX_ATTEMPTS'), 10) || DEFAULTS.maxAttempts,
    batchSize: parseInt(env('RATTER_TELEMETRY_BATCH_SIZE'), 10) || DEFAULTS.batchSize,
    leaseMs: parseInt(env('RATTER_TELEMETRY_LEASE_MS'), 10) || DEFAULTS.leaseMs,
    maxEnvelopeSizeBytes: DEFAULTS.maxEnvelopeSizeBytes,
    maxPayloadSizeBytes: DEFAULTS.maxPayloadSizeBytes,
    maxStringLength: DEFAULTS.maxStringLength,
    maxArrayLength: DEFAULTS.maxArrayLength,
    maxObjectDepth: DEFAULTS.maxObjectDepth,
    warningPendingCount: DEFAULTS.warningPendingCount,
    criticalPendingCount: DEFAULTS.criticalPendingCount,
    warningPendingAgeMs: DEFAULTS.warningPendingAgeMs,
    criticalPendingAgeMs: DEFAULTS.criticalPendingAgeMs,
    retentionDeliveredDays: DEFAULTS.retentionDeliveredDays,
    retentionDeadLetteredDays: DEFAULTS.retentionDeadLetteredDays,
  });

  return cachedConfig;
}

function reset() {
  cachedConfig = null;
}

function generateDevKeyPair() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519', {
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
  });
  return { publicKey, privateKey };
}

module.exports = {
  load,
  reset,
  generateDevKeyPair,
  DEFAULTS,
};
