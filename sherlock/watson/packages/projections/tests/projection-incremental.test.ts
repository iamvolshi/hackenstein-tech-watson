import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';

import {
  ProjectionEngine,
  ProjectionDefinition,
  ProjectionSource,
  ProjectionState,
} from '../src/index.js';

function createSumProjection(): ProjectionDefinition<number> {
  return {
    projectionId: 'sum',
    projectionVersion: 1,
    initial: () => 0,
    apply: (state, event) =>
      (state as number) + ((event.payload as Record<string, number>).value ?? 0),
  };
}

function createRecords(
  values: number[],
  startSequence = 1,
): PersistenceRecord[] {
  const factory = new EventFactory();
  return values.map((value, i) => {
    const event = factory.createEvent('value.event' as EventType, { value });
    return { sequence: startSequence + i, event };
  });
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

describe('Projection incremental advance', () => {
  let engine: ProjectionEngine;

  beforeEach(() => {
    engine = new ProjectionEngine();
  });

  it('advances in two steps matches full rebuild', async () => {
    const allRecords = createRecords([1, 2, 3, 4, 5]);
    const source = new ArrayProjectionSource(allRecords);
    const definition = createSumProjection();

    const full = await engine.rebuild(definition, source);
    expect(full.state).toBe(15);

    const batch1 = allRecords.slice(0, 3);
    const source1 = new ArrayProjectionSource(batch1);
    const step1 = await engine.rebuild(definition, source1);
    expect(step1.state).toBe(6);

    const currentState: ProjectionState<number> = {
      projectionId: 'sum',
      projectionVersion: 1,
      lastSequence: batch1[batch1.length - 1]!.sequence,
      state: step1.state,
    };

    const source2 = new ArrayProjectionSource(allRecords);
    const step2 = await engine.advance(definition, source2, currentState);

    expect(step2.state).toBe(15);
    expect(step2.state).toEqual(full.state);
    expect(step2.appliedEvents).toBe(2);
    expect(step2.startingSequence).toBe(4);
    expect(step2.endingSequence).toBe(5);
  });

  it('advances through multiple steps', async () => {
    const allRecords = createRecords([10, 20, 30, 40]);
    const definition = createSumProjection();

    let currentState: ProjectionState<number> = {
      projectionId: 'sum',
      projectionVersion: 1,
      lastSequence: 0,
      state: 0,
    };

    for (let i = 0; i < allRecords.length; i++) {
      const source = new ArrayProjectionSource(allRecords.slice(0, i + 1));
      const result = await engine.advance(definition, source, currentState);

      currentState = {
        projectionId: 'sum',
        projectionVersion: 1,
        lastSequence: result.endingSequence,
        state: result.state,
      };
    }

    expect(currentState.state).toBe(100);
    expect(currentState.lastSequence).toBe(4);
  });

  it('preserves immutable state across advances', async () => {
    const records = createRecords([5, 10]);
    const source = new ArrayProjectionSource(records);
    const definition = createSumProjection();

    const step1 = await engine.rebuild(definition, new ArrayProjectionSource(records.slice(0, 1)));

    const currentState: ProjectionState<number> = {
      projectionId: 'sum',
      projectionVersion: 1,
      lastSequence: 1,
      state: step1.state,
    };

    const result = await engine.advance(definition, source, currentState);

    expect(Object.isFrozen(result.state)).toBe(true);
    expect(result.state).toBe(15);
  });

  it('handles many incremental advances', async () => {
    const values = Array.from({ length: 50 }, (_, i) => i + 1);
    const allRecords = createRecords(values);
    const definition = createSumProjection();

    let currentState: ProjectionState<number> = {
      projectionId: 'sum',
      projectionVersion: 1,
      lastSequence: 0,
      state: 0,
    };

    for (let i = 0; i < values.length; i++) {
      const source = new ArrayProjectionSource(allRecords.slice(0, i + 1));
      const result = await engine.advance(definition, source, currentState);

      currentState = {
        projectionId: 'sum',
        projectionVersion: 1,
        lastSequence: result.endingSequence,
        state: result.state,
      };
    }

    const expected = (50 * 51) / 2;
    expect(currentState.state).toBe(expected);
  });
});
