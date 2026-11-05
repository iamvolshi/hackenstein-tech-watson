import {
  EventId,
  EventEnvelope,
  EventStore,
  StoredEvent,
} from '@archetron/watson-events';
import { DuplicateEventError } from './errors.js';
import { PersistenceRecord } from './persistence-record.js';
import { deepFreeze } from './canonical-json.js';

export class InMemoryEventStore implements EventStore {
  private _records: PersistenceRecord[] = [];
  private _nextSequence = 1;
  private _eventIds = new Set<EventId>();

  async append<TPayload>(event: EventEnvelope<TPayload>): Promise<void> {
    if (this._eventIds.has(event.metadata.id)) {
      throw new DuplicateEventError(event.metadata.id);
    }

    const record: PersistenceRecord<TPayload> = {
      sequence: this._nextSequence,
      event,
    };

    this._records.push(record);
    this._eventIds.add(event.metadata.id);
    this._nextSequence++;
  }

  async load<TPayload>(eventId: EventId): Promise<EventEnvelope<TPayload> | null> {
    const record = this._records.find((r) => r.event.metadata.id === eventId);
    return (record?.event as EventEnvelope<TPayload>) ?? null;
  }

  async loadAllRecords<TPayload>(): Promise<readonly StoredEvent<TPayload>[]> {
    return deepFreeze(
      this._records.map((r) => ({ sequence: r.sequence, event: r.event as EventEnvelope<TPayload> })),
    );
  }

  async loadAll<TPayload>(): Promise<readonly EventEnvelope<TPayload>[]> {
    return deepFreeze(
      this._records.map((r) => r.event as EventEnvelope<TPayload>),
    );
  }

  async exists(eventId: EventId): Promise<boolean> {
    return this._eventIds.has(eventId);
  }
}
