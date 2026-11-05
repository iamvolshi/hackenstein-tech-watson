import { randomUUID } from 'node:crypto';
import type { EventId } from './event-id.js';
import type { EventType } from './event-type.js';
import type { EventMetadata } from './event-metadata.js';
import type { EventEnvelope } from './event-envelope.js';

export interface CreateEventOptions {
  readonly source?: string;
  readonly correlationId?: EventId;
  readonly causationId?: EventId;
  readonly version?: number;
}

export class EventFactory {
  createEvent<TPayload>(
    type: EventType,
    payload: TPayload,
    options?: CreateEventOptions,
  ): EventEnvelope<TPayload> {
    const id = randomUUID() as EventId;
    const timestamp = Date.now();

    const metadata: EventMetadata = Object.freeze({
      id,
      type,
      version: options?.version ?? 1,
      timestamp,
      source: options?.source ?? 'unknown',
      correlationId: options?.correlationId ?? null,
      causationId: options?.causationId ?? null,
    });

    const envelope: EventEnvelope<TPayload> = Object.freeze({
      metadata,
      payload,
    });

    return envelope;
  }
}
