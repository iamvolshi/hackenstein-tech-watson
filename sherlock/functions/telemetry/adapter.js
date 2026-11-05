const config = require('./configuration');
const { buildEventId, buildSubjectKey } = require('./identifiers');
const { nextSequence } = require('./sequence');
const { computePayloadHash } = require('./hashing');
const { signEvent } = require('./signing');
const { sanitizeEvent, sanitizePayload, sanitizeError } = require('./sanitizer');
const { isValidEventType, validatePayload } = require('./schemas');
const { createOutboxRecord, OUTBOX_STATES } = require('./outbox');
const { logger } = require('firebase-functions');

const APPLICATION_VERSION = process.env.NPM_PACKAGE_VERSION || '1.0.0';
const GIT_COMMIT = process.env.GIT_COMMIT || 'unknown';

class TelemetryAdapter {
  constructor() {
    this.config = null;
  }

_ensureConfig() {
    if (!this.config) {
        this.config = config.load();
    }
    return this.config;
}

  _getProducer() {
    return {
      application: 'SHERLOCK',
      version: APPLICATION_VERSION,
      gitCommit: GIT_COMMIT,
    };
  }

  _buildSubject(baseSubject = {}) {
    const subject = {
      caseId: baseSubject.caseId || null,
      investigationId: baseSubject.investigationId || null,
      jobId: baseSubject.jobId || null,
      exportId: baseSubject.exportId || null,
    };
    for (const key of Object.keys(subject)) {
      if (subject[key] === undefined) subject[key] = null;
    }
    return subject;
  }

  _buildCausationId(eventType, baseSubject) {
    if (eventType === 'ingestion.started' && baseSubject.causationEventId) {
      return baseSubject.causationEventId;
    }
    if (eventType === 'job.retry_scheduled' && baseSubject.causationEventId) {
      return baseSubject.causationEventId;
    }
    if (eventType === 'investigation.phase_changed' && baseSubject.causationEventId) {
      return baseSubject.causationEventId;
    }
    return null;
  }

  _determineOrderingScope(subject) {
    if (subject.caseId) return { scope: 'case', key: subject.caseId };
    if (subject.investigationId) return { scope: 'investigation', key: subject.investigationId };
    return { scope: 'runtime', key: this._ensureConfig().runtimeId };
  }

  /**
   * Build and sign a telemetry event envelope WITHOUT writing to the outbox.
   * Returns the sanitized event object, or null if the event is invalid.
   * Used by callers that need to write the outbox record transactionally
   * (e.g. terminal investigation status commit).
   */
  async buildEventEnvelope(eventType, payload, baseSubject = {}) {
    const cfg = this._ensureConfig();
    if (!cfg.enabled) return null;

    if (!isValidEventType(eventType)) {
      logger.warn('TELEMETRY_INVALID_EVENT_TYPE', { eventType });
      return null;
    }

    const cleanedPayload = sanitizePayload(payload);
    if (!validatePayload(eventType, cleanedPayload)) {
      logger.warn('TELEMETRY_INVALID_PAYLOAD', { eventType });
      return null;
    }

    const subject = this._buildSubject(baseSubject);
    const subjectKey = buildSubjectKey(subject);
    const eventId = buildEventId(cfg.runtimeId, eventType, subjectKey, 1);
    const causationId = this._buildCausationId(eventType, baseSubject);
    const ordering = this._determineOrderingScope(subject);
    const sequence = await nextSequence(ordering.scope, ordering.key);

    const now = new Date().toISOString();

    const unsignedEvent = {
      eventId,
      eventType,
      eventVersion: 1,
      schemaVersion: 1,
      runtimeId: cfg.runtimeId,
      service: 'sherlock',
      environment: process.env.NODE_ENV || 'development',
      occurredAt: baseSubject.occurredAt || now,
      publishedAt: now,
      correlationId: baseSubject.caseId || cfg.runtimeId,
      causationId,
      orderingScope: ordering.scope,
      orderingKey: ordering.key,
      sequence,
      producer: this._getProducer(),
      subject,
      payload: cleanedPayload,
    };

    const payloadHash = computePayloadHash(unsignedEvent);
    unsignedEvent.payloadHash = payloadHash;
    unsignedEvent.signatureAlgorithm = 'Ed25519';

    let signatureKeyId = cfg.signingKeyId;
    let signature = '';

    if (cfg.signingKey) {
      try {
        signature = signEvent(unsignedEvent, cfg.signingKey);
      } catch (err) {
        logger.error('TELEMETRY_SIGNING_FAILED', { eventId, error: sanitizeError(err) });
        signature = '';
      }
    }

    unsignedEvent.signatureKeyId = signatureKeyId;
    unsignedEvent.signature = signature;

    const sanitizedEvent = sanitizeEvent(unsignedEvent);

    try {
      const envelopeJson = JSON.stringify(sanitizedEvent);
      if (Buffer.byteLength(envelopeJson, 'utf-8') > cfg.maxEnvelopeSizeBytes) {
        logger.warn('TELEMETRY_ENVELOPE_TOO_LARGE', {
          eventId,
          eventType,
          bytes: Buffer.byteLength(envelopeJson, 'utf-8'),
        });
        return null;
      }
    } catch (err) {
      logger.error('TELEMETRY_SERIALIZATION_FAILED', { eventId, error: sanitizeError(err) });
      return null;
    }

    return sanitizedEvent;
  }

  async emit(eventType, payload, baseSubject = {}) {
    const cfg = this._ensureConfig();
    if (!cfg.enabled) return null;

    const sanitizedEvent = await this.buildEventEnvelope(eventType, payload, baseSubject);
    if (!sanitizedEvent) return null;

    try {
      await createOutboxRecord(sanitizedEvent, cfg);
      logger.info('TELEMETRY_OUTBOX_CREATED', { eventId: sanitizedEvent.eventId, eventType, sequence: sanitizedEvent.sequence });
      return { eventId: sanitizedEvent.eventId, sequence: sanitizedEvent.sequence };
    } catch (err) {
      logger.error('TELEMETRY_OUTBOX_FAILED', {
        eventId: sanitizedEvent.eventId,
        error: sanitizeError(err),
      });
      return null;
    }
  }
}

const adapter = new TelemetryAdapter();

module.exports = adapter;
