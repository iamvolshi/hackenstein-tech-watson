const PROHIBITED_KEYS = new Set([
  'prompt', 'response', 'reasoning', 'content', 'document', 'artifact',
  'evidence', 'claim', 'finding', 'token', 'secret', 'password',
  'authorization', 'cookie', 'signedUrl', 'apiKey', 'privateKey',
  'body', 'stack', 'transcript', 'message', 'text', 'attachment',
  'fileContent', 'email', 'name', 'address', 'phone', 'ssn',
  'creditCard', 'stripeKey', 'sessionToken', 'refreshToken',
  'rawBody', 'queryParams', 'headers', 'userAgent',
]);

const ALLOWED_EVENT_FIELDS = new Set([
  'eventId', 'eventType', 'eventVersion', 'schemaVersion',
  'runtimeId', 'service', 'environment',
  'occurredAt', 'publishedAt',
  'correlationId', 'causationId',
  'orderingScope', 'orderingKey', 'sequence',
  'producer', 'subject', 'payload',
  'payloadHash', 'signatureAlgorithm', 'signatureKeyId', 'signature',
]);

const ALLOWED_PRODUCER_FIELDS = new Set([
  'application', 'version', 'gitCommit', 'deploymentId', 'buildId',
  'region', 'instanceId',
]);

const ALLOWED_SUBJECT_FIELDS = new Set([
  'caseId', 'investigationId', 'jobId', 'exportId', 'phasePrev', 'phaseRevision',
]);

const ALLOWED_PAYLOAD_VALUE_TYPES = new Set([
  'string', 'number', 'boolean', 'undefined',
]);

function isObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function stripProhibited(obj, depth = 0, maxDepth = 8) {
  if (depth > maxDepth) return null;
  if (obj === null || obj === undefined) return null;
  if (typeof obj === 'string') {
    if (obj.length > 1024) return null;
    if (looksLikeSecret(obj)) return null;
    return obj;
  }
  if (typeof obj === 'number') {
    if (!Number.isFinite(obj)) return null;
    return obj;
  }
  if (typeof obj === 'boolean') return obj;
  if (Array.isArray(obj)) {
    if (obj.length > 100) return null;
    const result = [];
    for (const item of obj) {
      const cleaned = stripProhibited(item, depth + 1, maxDepth);
      if (cleaned !== null) result.push(cleaned);
    }
    return result;
  }
  if (isObject(obj)) {
    const result = {};
    for (const [key, value] of Object.entries(obj)) {
      if (PROHIBITED_KEYS.has(key)) continue;
      const cleaned = stripProhibited(value, depth + 1, maxDepth);
      if (cleaned !== null) {
        result[key] = cleaned;
      }
    }
    return result;
  }
  return null;
}

function looksLikeSecret(str) {
  if (str.length < 16) return false;
  const patterns = [
    /^sk-/i, /^pk-/i, /^whsec_/i, /^ghp_/i, /^gho_/i, /^ghu_/i,
    /^xox[bpras]-/i, /^rk_live_/i, /^rk_test_/i,
    /^-----BEGIN\s+(RSA|EC|PRIVATE|OPENSSH)/,
  ];
  for (const pattern of patterns) {
    if (pattern.test(str)) return true;
  }
  return false;
}

function sanitizePayload(payload) {
  if (!payload || typeof payload !== 'object') return {};
  return stripProhibited(payload, 0, 8) || {};
}

function sanitizeEvent(event) {
  const sanitized = {};

  for (const field of ALLOWED_EVENT_FIELDS) {
    if (field in event) {
      sanitized[field] = event[field];
    }
  }

  if (sanitized.producer) {
    const cleanedProducer = {};
    for (const key of ALLOWED_PRODUCER_FIELDS) {
      if (key in sanitized.producer) {
        cleanedProducer[key] = sanitized.producer[key];
      }
    }
    sanitized.producer = cleanedProducer;
  }

  if (sanitized.subject) {
    const cleanedSubject = {};
    for (const key of ALLOWED_SUBJECT_FIELDS) {
      if (key in sanitized.subject) {
        cleanedSubject[key] = sanitized.subject[key];
      }
    }
    sanitized.subject = cleanedSubject;
  }

  if (sanitized.payload) {
    sanitized.payload = sanitizePayload(sanitized.payload);
  }

  return sanitized;
}

function sanitizeError(error) {
  if (!error || typeof error !== 'object') return { errorCategory: 'UNKNOWN', errorCode: 'UNKNOWN' };
  const code = String(error.code || error.errorCode || 'UNKNOWN').slice(0, 100);
  const category = String(error.category || error.errorCategory || 'UNKNOWN').slice(0, 100);
  return { errorCategory: category, errorCode: code };
}

module.exports = {
  sanitizeEvent,
  sanitizePayload,
  sanitizeError,
  stripProhibited,
  PROHIBITED_KEYS,
  ALLOWED_EVENT_FIELDS,
};
