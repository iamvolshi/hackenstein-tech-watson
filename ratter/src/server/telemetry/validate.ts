import { TelemetryEnvelope } from '../../types.js';

const MAX_ENVELOPE_SIZE = 65536;
const MAX_PAYLOAD_SIZE = 16384;
const MAX_STRING_LENGTH = 1024;
const MAX_ARRAY_LENGTH = 100;
const MAX_OBJECT_DEPTH = 8;

const KNOWN_EVENT_TYPES = new Set([
  'case.created',
  'ingestion.started', 'ingestion.completed', 'ingestion.failed',
  'reconstruction.started', 'reconstruction.completed', 'reconstruction.failed',
  'investigation.created', 'investigation.phase_changed', 'investigation.completed', 'investigation.failed',
  'export.started', 'export.completed', 'export.failed',
  'job.retry_scheduled', 'job.recovered', 'job.timed_out',
  'integrity.warning', 'access.denied',
  // SHERLOCK operational telemetry
  'upload.received',
  'classification.completed',
  'extraction.completed',
  'artifact.written',
  'timeline.updated',
  'report.started',
  'report.completed',
  'ingestion.warning',
  'retry.scheduled',
  'recovery.completed',
]);

const PROHIBITED_KEY_PATTERNS = [
  /^prompt$/i, /^response$/i, /^reasoning$/i, /^content$/i,
  /^document$/i, /^artifact$/i, /^evidence$/i, /^claim$/i,
  /^finding$/i, /^token$/i, /^secret$/i, /^password$/i,
  /^authorization$/i, /^cookie$/i, /^signedUrl$/i, /^apiKey$/i,
  /^privateKey$/i, /^body$/i, /^stack$/i, /^transcript$/i,
  /^message$/i, /^text$/i, /^attachment$/i, /^fileContent$/i,
];

export interface ValidationResult {
  valid: boolean;
  error?: string;
  code?: string;
}

export function validateEnvelopeSize(raw: string): ValidationResult {
  const bytes = Buffer.byteLength(raw, 'utf-8');
  if (bytes > MAX_ENVELOPE_SIZE) {
    return { valid: false, error: `Envelope exceeds maximum size of ${MAX_ENVELOPE_SIZE} bytes`, code: 'ENVELOPE_TOO_LARGE' };
  }
  return { valid: true };
}

export function validateEnvelopeShape(body: any): ValidationResult {
  if (!body || typeof body !== 'object') {
    return { valid: false, error: 'Body must be a JSON object', code: 'INVALID_BODY' };
  }

  const event = body.event || body;
  const requiredFields = [
    'eventId', 'eventType', 'eventVersion', 'schemaVersion',
    'runtimeId', 'service', 'environment',
    'occurredAt', 'publishedAt',
    'correlationId',
    'orderingScope', 'orderingKey', 'sequence',
    'producer', 'subject', 'payload',
    'payloadHash', 'signatureAlgorithm', 'signatureKeyId', 'signature',
  ];

  for (const field of requiredFields) {
    if (event[field] === undefined || event[field] === null) {
      if (field === 'causationId') continue;
      return { valid: false, error: `Missing required field: ${field}`, code: 'MISSING_FIELD' };
    }
  }

  if (!KNOWN_EVENT_TYPES.has(event.eventType)) {
    return { valid: false, error: `Unknown event type: ${event.eventType}`, code: 'UNKNOWN_EVENT_TYPE' };
  }

  if (typeof event.eventVersion !== 'number' || event.eventVersion < 1) {
    return { valid: false, error: 'Invalid eventVersion', code: 'INVALID_VERSION' };
  }

  if (typeof event.schemaVersion !== 'number' || event.schemaVersion < 1) {
    return { valid: false, error: 'Invalid schemaVersion', code: 'INVALID_SCHEMA' };
  }

  return { valid: true };
}

export function validatePayloadSize(payload: Record<string, any>): ValidationResult {
  const raw = JSON.stringify(payload);
  const bytes = Buffer.byteLength(raw, 'utf-8');
  if (bytes > MAX_PAYLOAD_SIZE) {
    return { valid: false, error: `Payload exceeds maximum size of ${MAX_PAYLOAD_SIZE} bytes`, code: 'PAYLOAD_TOO_LARGE' };
  }
  return { valid: true };
}

export function checkProhibitedFields(obj: any, depth = 0): ValidationResult {
  if (depth > MAX_OBJECT_DEPTH) {
    return { valid: false, error: 'Object exceeds maximum depth', code: 'MAX_DEPTH_EXCEEDED' };
  }

  if (obj === null || obj === undefined) return { valid: true };
  if (typeof obj === 'string') {
    if (obj.length > MAX_STRING_LENGTH) {
      return { valid: false, error: 'String exceeds maximum length', code: 'STRING_TOO_LONG' };
    }
    return { valid: true };
  }
  if (typeof obj === 'number' || typeof obj === 'boolean') return { valid: true };
  if (Array.isArray(obj)) {
    if (obj.length > MAX_ARRAY_LENGTH) {
      return { valid: false, error: 'Array exceeds maximum length', code: 'ARRAY_TOO_LONG' };
    }
    for (const item of obj) {
      const result = checkProhibitedFields(item, depth + 1);
      if (!result.valid) return result;
    }
    return { valid: true };
  }
  if (typeof obj === 'object') {
    for (const [key, value] of Object.entries(obj)) {
      for (const pattern of PROHIBITED_KEY_PATTERNS) {
        if (pattern.test(key)) {
          return { valid: false, error: `Prohibited field: ${key}`, code: 'PROHIBITED_FIELD' };
        }
      }
      const result = checkProhibitedFields(value, depth + 1);
      if (!result.valid) return result;
    }
    return { valid: true };
  }
  return { valid: true };
}

export function validatePayloadSchema(eventType: string, payload: Record<string, any>): ValidationResult {
  if (!payload || typeof payload !== 'object') {
    return { valid: false, error: 'Payload must be an object', code: 'INVALID_PAYLOAD' };
  }

  switch (eventType) {
    case 'ingestion.started':
      if (!payload.jobId || !payload.status) return { valid: false, error: 'ingestion.started requires jobId and status', code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'ingestion.completed':
    case 'ingestion.failed':
      if (!payload.jobId) return { valid: false, error: `${eventType} requires jobId`, code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'reconstruction.started':
    case 'reconstruction.completed':
    case 'reconstruction.failed':
      if (!payload.jobId) return { valid: false, error: `${eventType} requires jobId`, code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'investigation.created':
    case 'investigation.completed':
    case 'investigation.failed':
      if (!payload.investigationId) return { valid: false, error: `${eventType} requires investigationId`, code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'investigation.phase_changed':
      if (!payload.investigationId || !payload.previousPhase) return { valid: false, error: 'investigation.phase_changed requires investigationId and previousPhase', code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'export.started':
    case 'export.completed':
    case 'export.failed':
      if (!payload.exportId) return { valid: false, error: `${eventType} requires exportId`, code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'job.retry_scheduled':
    case 'job.recovered':
    case 'job.timed_out':
      if (!payload.jobId) return { valid: false, error: `${eventType} requires jobId`, code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'integrity.warning':
      if (!payload.warningCode) return { valid: false, error: 'integrity.warning requires warningCode', code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    case 'access.denied':
      if (!payload.resourceType || !payload.action) return { valid: false, error: 'access.denied requires resourceType and action', code: 'INVALID_PAYLOAD_SCHEMA' };
      break;
    default:
      // Event types without an explicit schema rule pass validation.
      // This covers SHERLOCK operational telemetry (upload.received, retry.scheduled, etc.)
      // which carry only non-sensitive operational metadata.
      break;
  }

  return { valid: true };
}
