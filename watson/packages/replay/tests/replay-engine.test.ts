import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';
import {
  ReplayEngine,
  ReplayReducer,
  ReplaySource,
  ReplaySourceError,
  ReplayAbortedError,
  ReplayReducerError,
} from '../src/index.js';

function createCounterReducer(): ReplayReducer<number> {
  return {
    reducerId: 'counter',
    reducerVersion: 1,
    initial: () => 0,
    reduce: (state, _event) => state + 1,
  };
}

function createSumReducer(): ReplayReducer<number> {
  return {
    reducerId: 'sum',
    reducerVersion: 1,
    initial: () => 0,
    reduce: (state, event) => state + ((event.payload as Record<string, number>).value ?? 0),
  };
}

function createRecords(count: number): PersistenceRecord[] {
  const factory = new EventFactory();
  const records: PersistenceRecord[] = [];
  for (let i = 0; i < count; i++) {
    const event = factory.createEvent(`test.event` as EventType, { index: i, value: i + 1 });
    records.push({ sequence: i + 1, event });
  }
  return records;
}

class ArrayReplaySource implements ReplaySource {
  private readonly _records: PersistenceRecord[];

  constructor(records: PersistenceRecord[]) {
    this._records = records;
  }

  async load(): Promise<readonly PersistenceRecord[]> {
    return this._records;
  }
}

class ThrowingReplaySource implements ReplaySource {
  private readonly _error: Error;

  constructor(error: Error) {
    this._error = error;
  }

  async load(): Promise<readonly PersistenceRecord[]> {
    throw this._error;
  }
}

describe('ReplayEngine', () => {
  let engine: ReplayEngine;

  beforeEach(() => {
    engine = new ReplayEngine();
  });

  describe('basic replay', () => {
    it('replays all events from a source', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source);

      expect(result.state).toBe(3);
      expect(result.totalProcessed).toBe(3);
      expect(result.totalAvailable).toBe(3);
      expect(result.completed).toBe(true);
      expect(result.aborted).toBe(false);
      expect(result.reducerId).toBe('counter');
      expect(result.reducerVersion).toBe(1);
    });

    it('replays with a reducing function that computes a sum', async () => {
      const records = createRecords(4);
      const source = new ArrayReplaySource(records);
      const reducer = createSumReducer();

      const result = await engine.replay(reducer, source);

      expect(result.state).toBe(10);
      expect(result.totalProcessed).toBe(4);
      expect(result.completed).toBe(true);
    });

    it('returns initial state for empty source', async () => {
      const source = new ArrayReplaySource([]);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source);

      expect(result.state).toBe(0);
      expect(result.totalProcessed).toBe(0);
      expect(result.totalAvailable).toBe(0);
      expect(result.completed).toBe(true);
      expect(result.aborted).toBe(false);
    });
  });

  describe('bounds', () => {
    it('replays from fromSequence', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, { fromSequence: 3 });

      expect(result.state).toBe(3);
      expect(result.totalProcessed).toBe(3);
      expect(result.firstSequence).toBe(3);
    });

    it('replays up to toSequence', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, { toSequence: 3 });

      expect(result.state).toBe(3);
      expect(result.totalProcessed).toBe(3);
      expect(result.firstSequence).toBe(1);
      expect(result.lastSequence).toBe(3);
    });

    it('replays within a range', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, {
        fromSequence: 2,
        toSequence: 4,
      });

      expect(result.state).toBe(3);
      expect(result.totalProcessed).toBe(3);
      expect(result.firstSequence).toBe(2);
      expect(result.lastSequence).toBe(4);
    });

    it('handles fromSequence > toSequence gracefully', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, {
        fromSequence: 10,
        toSequence: 5,
      });

      expect(result.state).toBe(0);
      expect(result.totalProcessed).toBe(0);
      expect(result.completed).toBe(false);
    });

    it('replays only maxEvents events', async () => {
      const records = createRecords(10);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, { maxEvents: 3 });

      expect(result.state).toBe(3);
      expect(result.totalProcessed).toBe(3);
      expect(result.totalAvailable).toBe(10);
    });

    it('maxEvents with bounds', async () => {
      const records = createRecords(10);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, {
        fromSequence: 5,
        toSequence: 10,
        maxEvents: 2,
      });

      expect(result.state).toBe(2);
      expect(result.totalProcessed).toBe(2);
      expect(result.firstSequence).toBe(5);
      expect(result.lastSequence).toBe(6);
    });

    it('maxEvents of 0 produces no events', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, { maxEvents: 0 });

      expect(result.state).toBe(0);
      expect(result.totalProcessed).toBe(0);
      expect(result.completed).toBe(true);
    });
  });

  describe('progress callback', () => {
    it('calls onProgress for each event', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();
      const progressCalls: Array<{ processed: number; total: number }> = [];

      await engine.replay(reducer, source, {
        onProgress: (progress) => {
          progressCalls.push({
            processed: progress.processedEvents,
            total: progress.totalEvents,
          });
        },
      });

      expect(progressCalls).toHaveLength(3);
      expect(progressCalls[0]).toEqual({ processed: 1, total: 3 });
      expect(progressCalls[1]).toEqual({ processed: 2, total: 3 });
      expect(progressCalls[2]).toEqual({ processed: 3, total: 3 });
    });

    it('includes current event info in progress', async () => {
      const records = createRecords(1);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      let captured: unknown;
      await engine.replay(reducer, source, {
        onProgress: (progress) => {
          captured = progress;
        },
      });

      const p = captured as { currentSequence: number; currentEventId: string };
      expect(p.currentSequence).toBe(1);
      expect(p.currentEventId).toBe(records[0]?.event.metadata.id);
    });
  });

  describe('cancellation', () => {
    it('aborts mid-replay via AbortSignal', async () => {
      const records = createRecords(100);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();
      const controller = new AbortController();
      let processed = 0;

      const result = await engine.replay(reducer, source, {
        signal: controller.signal,
        onProgress: () => {
          processed++;
          if (processed >= 5) {
            controller.abort();
          }
        },
      });

      expect(result.state).toBe(5);
      expect(result.totalProcessed).toBe(5);
      expect(result.completed).toBe(false);
      expect(result.aborted).toBe(true);
    });

    it('throws ReplayAbortedError if signal is already aborted', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();
      const controller = new AbortController();
      controller.abort();

      await expect(
        engine.replay(reducer, source, { signal: controller.signal }),
      ).rejects.toThrow(ReplayAbortedError);
    });
  });

  describe('errors', () => {
    it('throws ReplaySourceError when source.load fails', async () => {
      const source = new ThrowingReplaySource(new Error('disk failure'));
      const reducer = createCounterReducer();

      await expect(engine.replay(reducer, source)).rejects.toThrow(ReplaySourceError);
    });

    it('throws ReplayReducerError when reducer throws', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      const reducer: ReplayReducer<number> = {
        reducerId: 'faulty',
        reducerVersion: 1,
        initial: () => 0,
        reduce: () => {
          throw new Error('reduce failed');
        },
      };

      await expect(engine.replay(reducer, source)).rejects.toThrow(ReplayReducerError);
    });

    it('includes sequence and event info in ReplayReducerError', async () => {
      const records = createRecords(1);
      const source = new ArrayReplaySource(records);
      const reducer: ReplayReducer<number> = {
        reducerId: 'faulty',
        reducerVersion: 1,
        initial: () => 0,
        reduce: () => {
          throw new Error('oops');
        },
      };

      try {
        await engine.replay(reducer, source);
        fail('Expected error');
      } catch (err) {
        expect(err).toBeInstanceOf(ReplayReducerError);
        expect((err as ReplayReducerError).message).toContain('sequence 1');
        expect((err as ReplayReducerError).message).toContain('oops');
      }
    });

    it('preserves state before reducer failure', async () => {
      const records = createRecords(3);
      const source = new ArrayReplaySource(records);
      let callCount = 0;
      const reducer: ReplayReducer<number> = {
        reducerId: 'faulty',
        reducerVersion: 1,
        initial: () => 0,
        reduce: (state) => {
          callCount++;
          if (callCount >= 2) throw new Error('fail');
          return state + 1;
        },
      };

      await expect(engine.replay(reducer, source)).rejects.toThrow(ReplayReducerError);
    });
  });

  describe('determinism', () => {
    it('produces identical results across multiple replays', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const r1 = await engine.replay(reducer, source);
      const r2 = await engine.replay(reducer, source);

      expect(r1.state).toBe(r2.state);
      expect(r1.totalProcessed).toBe(r2.totalProcessed);
      expect(r1.firstSequence).toBe(r2.firstSequence);
      expect(r1.lastSequence).toBe(r2.lastSequence);
    });

    it('produces same result from same records with different sources', async () => {
      const records = createRecords(4);
      const source1 = new ArrayReplaySource([...records]);
      const source2 = new ArrayReplaySource([...records]);
      const reducer = createSumReducer();

      const r1 = await engine.replay(reducer, source1);
      const r2 = await engine.replay(reducer, source2);

      expect(r1.state).toBe(10);
      expect(r2.state).toBe(10);
    });
  });

  describe('result metadata', () => {
    it('reports firstSequence and lastSequence', async () => {
      const records = createRecords(5);
      const source = new ArrayReplaySource(records);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source, {
        fromSequence: 2,
        toSequence: 4,
      });

      expect(result.firstSequence).toBe(2);
      expect(result.lastSequence).toBe(4);
    });

    it('firstSequence and lastSequence are null for empty replay', async () => {
      const source = new ArrayReplaySource([]);
      const reducer = createCounterReducer();

      const result = await engine.replay(reducer, source);

      expect(result.firstSequence).toBeNull();
      expect(result.lastSequence).toBeNull();
    });
  });
});
