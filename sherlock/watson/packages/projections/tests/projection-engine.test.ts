import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';

import {
  ProjectionEngine,
  ProjectionDefinition,
  ProjectionSource,
  ProjectionState,
  ProjectionSourceError,
  ProjectionApplicationError,
  InvalidProjectionDefinitionError,
} from '../src/index.js';

function createCounterProjection(): ProjectionDefinition<number> {
  return {
    projectionId: 'counter',
    projectionVersion: 1,
    initial: () => 0,
    apply: (state) => (state as number) + 1,
  };
}

function createSumProjection(): ProjectionDefinition<number> {
  return {
    projectionId: 'sum',
    projectionVersion: 1,
    initial: () => 0,
    apply: (state, event) =>
      (state as number) + ((event.payload as Record<string, number>).value ?? 0),
  };
}

function createRecords(count: number, startSequence = 1): PersistenceRecord[] {
  const factory = new EventFactory();
  const records: PersistenceRecord[] = [];
  for (let i = 0; i < count; i++) {
    const event = factory.createEvent('test.event' as EventType, {
      index: i,
      value: i + 1,
    });
    records.push({ sequence: startSequence + i, event });
  }
  return records;
}

class ArrayProjectionSource implements ProjectionSource {
  private readonly _records: PersistenceRecord[];

  constructor(records: PersistenceRecord[]) {
    this._records = records;
  }

  async loadAll(): Promise<readonly PersistenceRecord[]> {
    return this._records;
  }
}

class ThrowingProjectionSource implements ProjectionSource {
  private readonly _error: Error;

  constructor(error: Error) {
    this._error = error;
  }

  async loadAll(): Promise<readonly PersistenceRecord[]> {
    throw this._error;
  }
}

describe('ProjectionEngine', () => {
  let engine: ProjectionEngine;

  beforeEach(() => {
    engine = new ProjectionEngine();
  });

  describe('rebuild', () => {
    it('rebuilds projection from all events', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const result = await engine.rebuild(definition, source);

      expect(result.state).toBe(3);
      expect(result.appliedEvents).toBe(3);
      expect(result.availableEvents).toBe(3);
      expect(result.startingSequence).toBe(1);
      expect(result.endingSequence).toBe(3);
      expect(result.rebuilt).toBe(true);
      expect(result.projectionId).toBe('counter');
      expect(result.projectionVersion).toBe(1);
    });

    it('returns initial state for empty history', async () => {
      const source = new ArrayProjectionSource([]);
      const definition = createCounterProjection();

      const result = await engine.rebuild(definition, source);

      expect(result.state).toBe(0);
      expect(result.appliedEvents).toBe(0);
      expect(result.availableEvents).toBe(0);
      expect(result.startingSequence).toBe(0);
      expect(result.endingSequence).toBe(0);
      expect(result.rebuilt).toBe(true);
    });

    it('applies events with sum projection', async () => {
      const records = createRecords(4);
      const source = new ArrayProjectionSource(records);
      const definition = createSumProjection();

      const result = await engine.rebuild(definition, source);

      expect(result.state).toBe(10);
      expect(result.appliedEvents).toBe(4);
    });

    it('produces immutable result state', async () => {
      const records = createRecords(2);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const result = await engine.rebuild(definition, source);

      expect(Object.isFrozen(result.state)).toBe(true);
    });

    it('produces deterministic outputs', async () => {
      const records = createRecords(5);
      const source = new ArrayProjectionSource(records);
      const definition = createSumProjection();

      const r1 = await engine.rebuild(definition, source);
      const r2 = await engine.rebuild(definition, source);

      expect(r1.state).toBe(r2.state);
      expect(r1.appliedEvents).toBe(r2.appliedEvents);
      expect(r1.startingSequence).toBe(r2.startingSequence);
      expect(r1.endingSequence).toBe(r2.endingSequence);
    });
  });

  describe('advance', () => {
    it('advances from current state with new events', async () => {
      const records = createRecords(5);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const rebuilt = await engine.rebuild(definition, source);
      expect(rebuilt.state).toBe(5);

      const moreRecords = createRecords(3, 6);
      const allRecords = [...records, ...moreRecords];
      const source2 = new ArrayProjectionSource(allRecords);

      const currentState: ProjectionState<number> = {
        projectionId: 'counter',
        projectionVersion: 1,
        lastSequence: 5,
        state: rebuilt.state,
      };

      const result = await engine.advance(definition, source2, currentState);

      expect(result.state).toBe(8);
      expect(result.appliedEvents).toBe(3);
      expect(result.startingSequence).toBe(6);
      expect(result.endingSequence).toBe(8);
      expect(result.rebuilt).toBe(false);
    });

    it('returns current state when no new events', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const rebuilt = await engine.rebuild(definition, source);
      expect(rebuilt.state).toBe(3);

      const currentState: ProjectionState<number> = {
        projectionId: 'counter',
        projectionVersion: 1,
        lastSequence: 3,
        state: rebuilt.state,
      };

      const result = await engine.advance(definition, source, currentState);

      expect(result.state).toBe(3);
      expect(result.appliedEvents).toBe(0);
      expect(result.startingSequence).toBe(0);
      expect(result.endingSequence).toBe(3);
      expect(result.rebuilt).toBe(false);
    });

    it('advances with sum projection', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createSumProjection();

      const rebuilt = await engine.rebuild(definition, source);
      expect(rebuilt.state).toBe(6);

      const moreRecords = createRecords(2, 4);
      const allRecords = [...records, ...moreRecords];
      const source2 = new ArrayProjectionSource(allRecords);

      const currentState: ProjectionState<number> = {
        projectionId: 'sum',
        projectionVersion: 1,
        lastSequence: 3,
        state: rebuilt.state,
      };

      const result = await engine.advance(definition, source2, currentState);

      expect(result.state).toBe(9);
      expect(result.appliedEvents).toBe(2);
    });
  });

  describe('validation', () => {
    it('rejects invalid projection ID', async () => {
      const source = new ArrayProjectionSource([]);
      const definition: ProjectionDefinition<number> = {
        projectionId: '',
        projectionVersion: 1,
        initial: () => 0,
        apply: (s) => s,
      };

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        InvalidProjectionDefinitionError,
      );
    });

    it('rejects non-positive version', async () => {
      const source = new ArrayProjectionSource([]);
      const definition: ProjectionDefinition<number> = {
        projectionId: 'test',
        projectionVersion: 0,
        initial: () => 0,
        apply: (s) => s,
      };

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        InvalidProjectionDefinitionError,
      );
    });

    it('throws ProjectionSourceError when source fails', async () => {
      const source = new ThrowingProjectionSource(new Error('source failed'));
      const definition = createCounterProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });

    it('throws ProjectionApplicationError when apply fails', async () => {
      const records = createRecords(2);
      const source = new ArrayProjectionSource(records);
      const definition: ProjectionDefinition<number> = {
        projectionId: 'bad',
        projectionVersion: 1,
        initial: () => 0,
        apply: () => {
          throw new Error('apply error');
        },
      };

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionApplicationError,
      );
    });
  });

  describe('immutable inputs', () => {
    it('freezes state before passing to apply', async () => {
      const records = createRecords(1);
      const source = new ArrayProjectionSource(records);
      let receivedState: unknown;

      const definition: ProjectionDefinition<{ items: number[] }> = {
        projectionId: 'test',
        projectionVersion: 1,
        initial: () => ({ items: [] }),
        apply: (state) => {
          receivedState = state;
          return state as { items: number[] };
        },
      };

      await engine.rebuild(definition, source);
      expect(Object.isFrozen(receivedState)).toBe(true);
    });
  });
});
