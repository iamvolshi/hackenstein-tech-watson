import type { ReplayProgress } from './replay-progress.js';

export interface ReplayOptions {
  readonly fromSequence?: number;
  readonly toSequence?: number;
  readonly maxEvents?: number;
  readonly signal?: AbortSignal;
  readonly onProgress?: (progress: ReplayProgress) => void;
}
