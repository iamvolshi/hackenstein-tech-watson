import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';

import {
  ProjectionEngine,
  ProjectionDefinition,
  ProjectionSource,
  ProjectionSourceError,
} from '../src/index.js';

function createIncrementProjection(): ProjectionDefinition<number> {
  return {
    projectionId: 'increment',
    projectionVersion: 1,
    initial: () => 0,
    apply: (state) => (state as number) + 1,
  };
}

function createRecords(count: number): PersistenceRecord[] {
  const factory = new EventFactory();
  const records: PersistenceRecord[] = [];
  for (let i = 0; i < count; i++) {
    const event = factory.createEvent('test.event' as EventType, { index: i });
    records.push({ sequence: i + 1, event });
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

describe('Projection rebuild', () => {
  let engine: ProjectionEngine;

  beforeEach(() => {
    engine = new ProjectionEngine();
  });

  it('rebuilds from zero events', async () => {
    const source = new ArrayProjectionSource([]);
    const definition = createIncrementProjection();

    const result = await engine.rebuild(definition, source);
    expect(result.state).toBe(0);
    expect(result.appliedEvents).toBe(0);
    expect(result.rebuilt).toBe(true);
  });

  it('rebuilds from single event', async () => {
    const records = createRecords(1);
    const source = new ArrayProjectionSource(records);
    const definition = createIncrementProjection();

    const result = await engine.rebuild(definition, source);
    expect(result.state).toBe(1);
    expect(result.startingSequence).toBe(1);
    expect(result.endingSequence).toBe(1);
  });

  it('rebuilds from many events', async () => {
    const records = createRecords(100);
    const source = new ArrayProjectionSource(records);
    const definition = createIncrementProjection();

    const result = await engine.rebuild(definition, source);
    expect(result.state).toBe(100);
    expect(result.appliedEvents).toBe(100);
    expect(result.availableEvents).toBe(100);
  });

  it('correctly computes starting and ending sequences', async () => {
    const records = createRecords(5);
    const source = new ArrayProjectionSource(records);
    const definition = createIncrementProjection();

    const result = await engine.rebuild(definition, source);
    expect(result.startingSequence).toBe(1);
    expect(result.endingSequence).toBe(5);
  });

  describe('stream validation', () => {
    it('rejects sequence gaps', async () => {
      const factory = new EventFactory();
      const records: PersistenceRecord[] = [
        { sequence: 1, event: factory.createEvent('a' as EventType, {}) },
        { sequence: 3, event: factory.createEvent('b' as EventType, {}) },
      ];
      const source = new ArrayProjectionSource(records);
      const definition = createIncrementProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });

    it('rejects duplicate sequences', async () => {
      const factory = new EventFactory();
      const records: PersistenceRecord[] = [
        { sequence: 1, event: factory.createEvent('a' as EventType, {}) },
        { sequence: 1, event: factory.createEvent('b' as EventType, {}) },
      ];
      const source = new ArrayProjectionSource(records);
      const definition = createIncrementProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });

    it('rejects duplicate event IDs', async () => {
      const factory = new EventFactory();
      const event = factory.createEvent('dup' as EventType, {});
      const records: PersistenceRecord[] = [
        { sequence: 1, event },
        { sequence: 2, event },
      ];
      const source = new ArrayProjectionSource(records);
      const definition = createIncrementProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });

    it('rejects descending sequences', async () => {
      const factory = new EventFactory();
      const records: PersistenceRecord[] = [
        { sequence: 2, event: factory.createEvent('a' as EventType, {}) },
        { sequence: 1, event: factory.createEvent('b' as EventType, {}) },
      ];
      const source = new ArrayProjectionSource(records);
      const definition = createIncrementProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });

    it('rejects malformed records', async () => {
      const source = new ArrayProjectionSource([
        { sequence: 0, event: null as unknown as PersistenceRecord['event'] },
      ]);
      const definition = createIncrementProjection();

      await expect(engine.rebuild(definition, source)).rejects.toThrow(
        ProjectionSourceError,
      );
    });
  });
});
