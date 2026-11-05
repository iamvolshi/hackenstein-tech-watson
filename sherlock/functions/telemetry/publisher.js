const config = require('./configuration');
const { leaseRecords, markDelivered, scheduleRetry, deadLetter, getOutboxStats } = require('./outbox');
const { load: loadConfig } = require('./configuration');
const { logger } = require('firebase-functions');

const OWNER_ID = 'telemetry-publisher';
const HTTP_TIMEOUT_MS = 5000;

async function calculateBackoff(attempt) {
  const delays = [0, 15000, 60000, 300000, 900000, 3600000, 21600000, 86400000];
  const base = delays[Math.min(attempt - 1, delays.length - 1)];
  const jitter = Math.floor(Math.random() * (base * 0.1));
  return base + jitter;
}

async function publishEvent(event, cfg) {
  const url = cfg.baseUrl.replace(/\/+$/, '') + '/api/v1/telemetry/events';

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), cfg.requestTimeoutMs || HTTP_TIMEOUT_MS);

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(cfg.authToken ? { 'Authorization': 'Bearer ' + cfg.authToken } : {}),
        'X-Ratter-Runtime-Id': cfg.runtimeId,
        'X-Ratter-Event-Id': event.eventId,
        'X-Ratter-Schema-Version': '1',
      },
      body: JSON.stringify({ event: event.event }),
      signal: controller.signal,
    });

    clearTimeout(timeoutId);
    return { status: response.status };
  } catch (err) {
    clearTimeout(timeoutId);
    if (err.name === 'AbortError') {
      return { status: 0, error: 'TIMEOUT' };
    }
    if (err.code === 'ECONNREFUSED' || err.code === 'ENOTFOUND' || err.code === 'EAI_AGAIN') {
      return { status: 0, error: 'NETWORK_ERROR' };
    }
    return { status: 0, error: err.code || 'UNKNOWN' };
  }
}

async function handleDeliveryResult(eventId, event, result, attempt, maxAttempts, cfg) {
  const status = result.status;

  if (status === 200 || status === 202) {
    await markDelivered(eventId, status);
    logger.info('TELEMETRY_DELIVERED', { eventId, status });
    return;
  }

  if (status === 400 || status === 0) {
    if (attempt >= maxAttempts) {
      const reason = status === 400 ? 'VALIDATION_REJECTION' : (result.error || 'NETWORK_ERROR');
      await deadLetter(eventId, reason, 'Exceeded max delivery attempts');
      logger.error('TELEMETRY_DEAD_LETTERED', { eventId, reason, attempt });
      return;
    }
    const delay = await calculateBackoff(attempt);
    const nextAttemptAt = new Date(Date.now() + delay).toISOString();
    await scheduleRetry(eventId, nextAttemptAt, result.error || ('HTTP_' + status));
    logger.warn('TELEMETRY_RETRY_SCHEDULED', { eventId, attempt, delay, status });
    return;
  }

  if (status === 401 || status === 403) {
    await deadLetter(eventId, 'HTTP_' + status, 'Authentication or authorization failure');
    logger.error('TELEMETRY_DEAD_LETTERED_AUTH', { eventId, status });
    return;
  }

  if (status === 409) {
    await markDelivered(eventId, status);
    logger.info('TELEMETRY_DUPLICATE_OK', { eventId });
    return;
  }

  if (status === 429 || (status >= 500 && status <= 599)) {
    if (attempt >= maxAttempts) {
      await deadLetter(eventId, 'HTTP_' + status, 'Exceeded max delivery attempts');
      logger.error('TELEMETRY_DEAD_LETTERED', { eventId, reason: 'HTTP_' + status, attempt });
      return;
    }
    const delay = await calculateBackoff(attempt);
    const nextAttemptAt = new Date(Date.now() + delay).toISOString();
    await scheduleRetry(eventId, nextAttemptAt, 'HTTP_' + status);
    logger.warn('TELEMETRY_RETRY_SCHEDULED', { eventId, attempt, delay, status });
    return;
  }

  if (attempt >= maxAttempts) {
    await deadLetter(eventId, 'HTTP_' + (status || 'UNKNOWN'), 'Unhandled HTTP status after max attempts');
    logger.error('TELEMETRY_DEAD_LETTERED', { eventId, status, attempt });
    return;
  }

  const delay = await calculateBackoff(attempt);
  const nextAttemptAt = new Date(Date.now() + delay).toISOString();
  await scheduleRetry(eventId, nextAttemptAt, 'HTTP_' + (status || 'UNKNOWN'));
}

async function publishBatch() {
  const cfg = loadConfig();
  if (!cfg.enabled) {
    return { published: 0, reason: 'disabled' };
  }

  const records = await leaseRecords(cfg.batchSize, cfg.leaseMs, OWNER_ID);

  if (records.length === 0) {
    return { published: 0, reason: 'no_records' };
  }

  let published = 0;
  let errors = 0;

  for (const record of records) {
    const attempt = record.deliveryAttempt || 1;

    try {
      const result = await publishEvent(record, cfg);
      await handleDeliveryResult(record.eventId, record, result, attempt, cfg.maxAttempts, cfg);
      published++;
    } catch (err) {
      logger.error('TELEMETRY_PUBLISH_CRASH', {
        eventId: record.eventId,
        error: err.message,
      });
      errors++;
    }
  }

  return { published, errors, total: records.length };
}

async function checkBackpressure() {
  const cfg = loadConfig();
  if (!cfg.enabled) return null;

  const stats = await getOutboxStats();
  const warnings = [];

  if (stats.pending > cfg.criticalPendingCount) {
    warnings.push({ severity: 'critical', message: `Pending outbox count ${stats.pending} exceeds critical threshold ${cfg.criticalPendingCount}` });
  } else if (stats.pending > cfg.warningPendingCount) {
    warnings.push({ severity: 'warning', message: `Pending outbox count ${stats.pending} exceeds warning threshold ${cfg.warningPendingCount}` });
  }

  if (stats.oldestPendingMs !== null) {
    if (stats.oldestPendingMs > cfg.criticalPendingAgeMs) {
      warnings.push({ severity: 'critical', message: `Oldest pending event age ${Math.round(stats.oldestPendingMs / 60000)}m exceeds critical threshold ${Math.round(cfg.criticalPendingAgeMs / 60000)}m` });
    } else if (stats.oldestPendingMs > cfg.warningPendingAgeMs) {
      warnings.push({ severity: 'warning', message: `Oldest pending event age ${Math.round(stats.oldestPendingMs / 60000)}m exceeds warning threshold ${Math.round(cfg.warningPendingAgeMs / 60000)}m` });
    }
  }

  return { stats, warnings };
}

module.exports = {
  publishBatch,
  checkBackpressure,
};
