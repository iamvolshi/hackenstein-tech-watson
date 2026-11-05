import type { EventStore } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';
import type { ReplaySource } from './replay-source.js';

export class EventStoreReplaySource implements ReplaySource {
  private readonly _store: EventStore;

  constructor(store: EventStore) {
    this._store = store;
  }

  async load(): Promise<readonly PersistenceRecord[]> {
    const records = await this._store.loadAllRecords();
    return records.map((r) => ({
      sequence: r.sequence,
      event: r.event,
    }));
  }
}
