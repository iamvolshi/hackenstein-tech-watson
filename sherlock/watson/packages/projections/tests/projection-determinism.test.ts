import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';

import {
  ProjectionEngine,
  ProjectionDefinition,
  ProjectionSource,
} from '../src/index.js';

function createRecords(): PersistenceRecord[] {
  const factory = new EventFactory();
  return [
    { sequence: 1, event: factory.createEvent('item.added' as EventType, { id: 'a', value: 10 }) },
    { sequence: 2, event: factory.createEvent('item.added' as EventType, { id: 'b', value: 20 }) },
    { sequence: 3, event: factory.createEvent('item.removed' as EventType, { id: 'a' }) },
    { sequence: 4, event: factory.createEvent('item.added' as EventType, { id: 'c', value: 30 }) },
  ];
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

interface ItemSet {
  readonly items: Readonly<Record<string, number>>;
  readonly total: number;
}

function createItemSetProjection(): ProjectionDefinition<ItemSet> {
  return {
    projectionId: 'item-set',
    projectionVersion: 1,
    initial: () => ({ items: {}, total: 0 }),
    apply: (state, event) => {
      const s = state as ItemSet;
      if (event.payload) {
        const payload = event.payload as Record<string, unknown>;
        if (payload.id && typeof payload.value === 'number') {
          const newItems = { ...s.items, [payload.id as string]: payload.value };
          const newTotal = Object.values(newItems).reduce((a: number, b: number) => a + b, 0);
          return { items: newItems, total: newTotal };
        }
        if (payload.id && payload.value === undefined) {
          const newItems = { ...s.items };
          delete newItems[payload.id as string];
          const newTotal = Object.values(newItems).reduce((a: number, b: number) => a + b, 0);
          return { items: newItems, total: newTotal };
        }
      }
      return s;
    },
  };
}

describe('Projection determinism', () => {
  let engine: ProjectionEngine;
  let source: ArrayProjectionSource;
  let definition: ProjectionDefinition<ItemSet>;

  beforeEach(() => {
    engine = new ProjectionEngine();
    source = new ArrayProjectionSource(createRecords());
    definition = createItemSetProjection();
  });

  it('identical state across multiple rebuilds', async () => {
    const results = await Promise.all(
      Array.from({ length: 5 }, () => engine.rebuild(definition, source)),
    );

    for (let i = 1; i < results.length; i++) {
      expect(results[i]!.state).toEqual(results[0]!.state);
      expect(results[i]!.appliedEvents).toBe(results[0]!.appliedEvents);
      expect(results[i]!.availableEvents).toBe(results[0]!.availableEvents);
      expect(results[i]!.startingSequence).toBe(results[0]!.startingSequence);
      expect(results[i]!.endingSequence).toBe(results[0]!.endingSequence);
    }
  });

  it('identical state across rebuild and advance', async () => {
    const full = await engine.rebuild(definition, source);

    const half = createRecords().slice(0, 2);
    const halfSource = new ArrayProjectionSource(half);
    const halfResult = await engine.rebuild(definition, halfSource);

    const currentState = {
      projectionId: 'item-set',
      projectionVersion: 1,
      lastSequence: half[half.length - 1]!.sequence,
      state: halfResult.state,
    };

    const advanceResult = await engine.advance(definition, source, currentState);

    expect(advanceResult.state).toEqual(full.state);
    expect(advanceResult.appliedEvents).toBe(2);
    expect(advanceResult.endingSequence).toBe(4);
  });

  it('serialized state is structurally identical', async () => {
    const r1 = await engine.rebuild(definition, source);
    const r2 = await engine.rebuild(definition, source);

    const json1 = JSON.stringify(r1.state);
    const json2 = JSON.stringify(r2.state);

    expect(json1).toBe(json2);
  });
});
