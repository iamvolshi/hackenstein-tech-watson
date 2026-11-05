import type { PersistenceRecord } from '@archetron/watson-persistence';

export interface ReplaySource {
  load(): Promise<readonly PersistenceRecord[]>;
}
