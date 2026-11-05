import type { ConclusionView } from './conclusion-view.js';

export interface ReplayResult {
  readonly investigationId: string;
  readonly replayed: boolean;
  readonly verified: boolean;
  readonly totalEvents: number;
  readonly result: ConclusionView;
}
