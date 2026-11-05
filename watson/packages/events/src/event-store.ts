import type { EventId } from './event-id.js';
import type { EventEnvelope } from './event-envelope.js';
import type { StoredEvent } from './stored-event.js';

export interface EventStore {
  append<TPayload>(event: EventEnvelope<TPayload>): Promise<void>;
  load<TPayload>(eventId: EventId): Promise<EventEnvelope<TPayload> | null>;
  loadAll<TPayload>(): Promise<readonly EventEnvelope<TPayload>[]>;
  loadAllRecords<TPayload>(): Promise<readonly StoredEvent<TPayload>[]>;
  exists(eventId: EventId): Promise<boolean>;
}
