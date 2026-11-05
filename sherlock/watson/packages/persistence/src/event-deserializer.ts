import type { EventId, EventType, EventEnvelope, EventMetadata } from '@archetron/watson-events';
import type { PersistenceRecord } from './persistence-record.js';
import { deepFreeze } from './canonical-json.js';
import { EventDeserializationError } from './errors.js';

export interface EventDeserializer {
  deserialize(line: string): PersistenceRecord;
}

export class JsonEventDeserializer implements EventDeserializer {
  deserialize(line: string): PersistenceRecord {
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      throw new EventDeserializationError('Invalid JSON', line);
    }

    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
      throw new EventDeserializationError('Record is not an object', line);
    }

    const record = parsed as Record<string, unknown>;

    const sequence = validatePositiveInteger(record, 'sequence', line);
    const event = record.event;

    if (typeof event !== 'object' || event === null || Array.isArray(event)) {
      throw new EventDeserializationError('Event is not an object', line);
    }

    const eventObj = event as Record<string, unknown>;
    const metadata = eventObj.metadata;

    if (typeof metadata !== 'object' || metadata === null || Array.isArray(metadata)) {
      throw new EventDeserializationError('Metadata is not an object', line);
    }

    const meta = metadata as Record<string, unknown>;

    const id = validateNonEmptyString(meta, 'id', line) as EventId;
    const type = validateNonEmptyString(meta, 'type', line) as EventType;
    const version = validatePositiveInteger(meta, 'version', line);
    const timestamp = validateIsoTimestamp(meta, 'timestamp', line);
    const source = validateNonEmptyString(meta, 'source', line);
    const correlationId = validateOptionalEventId(meta, 'correlationId', line);
    const causationId = validateOptionalEventId(meta, 'causationId', line);
    const payload = eventObj.payload;

    validateJsonCompatible(payload, line);

    const frozenMetadata: EventMetadata = Object.freeze({
      id,
      type,
      version,
      timestamp,
      source,
      correlationId,
      causationId,
    });

    const frozenEvent: EventEnvelope = Object.freeze({
      metadata: frozenMetadata,
      payload: deepFreeze(payload),
    });

    return Object.freeze({
      sequence,
      event: frozenEvent,
    });
  }
}

function validatePositiveInteger(obj: Record<string, unknown>, key: string, line: string): number {
  const val = obj[key];
  if (typeof val !== 'number' || !Number.isInteger(val) || val < 1) {
    throw new EventDeserializationError(`Invalid ${key}: must be a positive integer`, line);
  }
  return val;
}

function validateNonEmptyString(obj: Record<string, unknown>, key: string, line: string): string {
  const val = obj[key];
  if (typeof val !== 'string' || val.length === 0) {
    throw new EventDeserializationError(`Invalid ${key}: must be a non-empty string`, line);
  }
  return val;
}

function validateIsoTimestamp(obj: Record<string, unknown>, key: string, line: string): number {
  const val = obj[key];
  if (typeof val !== 'string') {
    throw new EventDeserializationError(`Invalid ${key}: must be a string`, line);
  }
  const timestamp = Date.parse(val);
  if (isNaN(timestamp)) {
    throw new EventDeserializationError(`Invalid ${key}: not a valid ISO 8601 timestamp`, line);
  }
  return timestamp;
}

function validateOptionalEventId(
  obj: Record<string, unknown>,
  key: string,
  line: string,
): EventId | null {
  const val = obj[key];
  if (val === null) return null;
  if (typeof val === 'string' && val.length > 0) return val as EventId;
  throw new EventDeserializationError(`Invalid ${key}: must be a non-empty string or null`, line);
}

function validateJsonCompatible(value: unknown, line: string): void {
  if (value === null || typeof value === 'boolean' || typeof value === 'number' || typeof value === 'string') {
    if (typeof value === 'number' && !Number.isFinite(value)) {
      throw new EventDeserializationError(`Payload contains non-finite number`, line);
    }
    return;
  }
  if (Array.isArray(value)) {
    for (let i = 0; i < value.length; i++) {
      validateJsonCompatible(value[i], line);
    }
    return;
  }
  if (typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    for (const key of Object.keys(obj)) {
      validateJsonCompatible(obj[key], line);
    }
    return;
  }
  throw new EventDeserializationError(`Payload contains unsupported value: ${typeof value}`, line);
}
