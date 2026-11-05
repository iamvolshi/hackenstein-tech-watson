import type { EventStore } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';
import type { ProjectionSource } from './projection-source.js';

export class EventStoreProjectionSource implements ProjectionSource {
  private readonly _store: EventStore;

  constructor(store: EventStore) {
    this._store = store;
  }

  async loadAll(): Promise<readonly PersistenceRecord[]> {
    const records = await this._store.loadAllRecords();
    return records.map((r) => ({
      sequence: r.sequence,
      event: r.event,
    }));
  }
}
