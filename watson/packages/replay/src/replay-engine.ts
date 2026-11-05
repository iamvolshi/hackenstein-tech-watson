import type { PersistenceRecord } from '@archetron/watson-persistence';
import type { ReplayReducer } from './replay-reducer.js';
import type { ReplaySource } from './replay-source.js';
import type { ReplayOptions } from './replay-options.js';
import type { ReplayProgress } from './replay-progress.js';
import type { ReplayResult } from './replay-result.js';
import {
  ReplaySourceError,
  ReplayAbortedError,
  ReplayReducerError,
} from './errors.js';

export class ReplayEngine {
  async replay<TState>(
    reducer: ReplayReducer<TState>,
    source: ReplaySource,
    options: ReplayOptions = {},
  ): Promise<ReplayResult<TState>> {
    let records: readonly PersistenceRecord[];

    try {
      records = await source.load();
    } catch (err) {
      throw new ReplaySourceError(
        `Failed to load records: ${(err as Error).message}`,
        err,
      );
    }

    const totalAvailable = records.length;
    const atLeastOne = totalAvailable > 0;

    const firstAvailable = atLeastOne ? (records[0] as PersistenceRecord).sequence : 1;
    const lastAvailable = atLeastOne ? (records[totalAvailable - 1] as PersistenceRecord).sequence : 0;

    const fromSequence = options.fromSequence ?? firstAvailable;
    const toSequence = options.toSequence ?? lastAvailable;

    if (totalAvailable === 0) {
      return {
        state: reducer.initial(),
        reducerId: reducer.reducerId,
        reducerVersion: reducer.reducerVersion,
        totalProcessed: 0,
        totalAvailable,
        firstSequence: null,
        lastSequence: null,
        completed: true,
        aborted: false,
      };
    }

    if (fromSequence > toSequence) {
      return {
        state: reducer.initial(),
        reducerId: reducer.reducerId,
        reducerVersion: reducer.reducerVersion,
        totalProcessed: 0,
        totalAvailable,
        firstSequence: null,
        lastSequence: null,
        completed: false,
        aborted: false,
      };
    }

    let filtered: PersistenceRecord[] = [];
    for (const record of records) {
      if (record.sequence >= fromSequence && record.sequence <= toSequence) {
        filtered.push(record);
      }
    }

    if (options.maxEvents !== undefined && options.maxEvents >= 0) {
      filtered = filtered.slice(0, options.maxEvents);
    }

    const totalToProcess = filtered.length;

    if (totalToProcess === 0) {
      return {
        state: reducer.initial(),
        reducerId: reducer.reducerId,
        reducerVersion: reducer.reducerVersion,
        totalProcessed: 0,
        totalAvailable,
        firstSequence: null,
        lastSequence: null,
        completed: true,
        aborted: false,
      };
    }

    if (options.signal?.aborted) {
      throw new ReplayAbortedError();
    }

    let state = reducer.initial();
    let processed = 0;

    for (const record of filtered) {
      if (options.signal?.aborted) {
        return {
          state,
          reducerId: reducer.reducerId,
          reducerVersion: reducer.reducerVersion,
          totalProcessed: processed,
          totalAvailable,
          firstSequence: filtered[0]?.sequence ?? null,
          lastSequence: filtered[processed - 1]?.sequence ?? null,
          completed: false,
          aborted: true,
        };
      }

      try {
        state = reducer.reduce(state, record.event);
      } catch (err) {
        throw new ReplayReducerError(
          `Reducer failed at sequence ${record.sequence} (${record.event.metadata.id}): ${(err as Error).message}`,
          err,
        );
      }

      processed++;

      if (options.onProgress) {
        const progress: ReplayProgress = {
          processedEvents: processed,
          totalEvents: totalToProcess,
          currentSequence: record.sequence,
          currentEventId: record.event.metadata.id,
        };
        options.onProgress(progress);
      }
    }

    return {
      state,
      reducerId: reducer.reducerId,
      reducerVersion: reducer.reducerVersion,
      totalProcessed: processed,
      totalAvailable,
      firstSequence: filtered[0]?.sequence ?? null,
      lastSequence: filtered[processed - 1]?.sequence ?? null,
      completed: true,
      aborted: false,
    };
  }
}
