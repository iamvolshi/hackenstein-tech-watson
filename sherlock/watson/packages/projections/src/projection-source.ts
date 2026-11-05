import type { PersistenceRecord } from '@archetron/watson-persistence';

export interface ProjectionSource {
  loadAll(): Promise<readonly PersistenceRecord[]>;
}
