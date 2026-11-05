import type { EventEnvelope } from '@archetron/watson-events';
import type { PersistenceRecord } from './persistence-record.js';
import { canonicalStringify } from './canonical-json.js';

export interface EventSerializer {
  serialize(record: PersistenceRecord): string;
}

export function timestampToIso(timestamp: number): string {
  return new Date(timestamp).toISOString();
}

export class JsonEventSerializer implements EventSerializer {
  serialize(record: PersistenceRecord): string {
    const serialized = canonicalStringify({
      sequence: record.sequence,
      event: serializeEnvelope(record.event),
    });

    if (serialized.includes('\n')) {
      throw new Error('Serialized record contains newline characters');
    }

    return serialized;
  }
}

function serializeEnvelope(event: EventEnvelope): unknown {
  return {
    metadata: {
      id: event.metadata.id,
      type: event.metadata.type,
      version: event.metadata.version,
      timestamp: timestampToIso(event.metadata.timestamp),
      source: event.metadata.source,
      correlationId: event.metadata.correlationId,
      causationId: event.metadata.causationId,
    },
    payload: event.payload,
  };
}
