import { EventFactory, EventType } from '@archetron/watson-events';
import type { PersistenceRecord } from '@archetron/watson-persistence';

import {
  ProjectionEngine,
  ProjectionRunner,
  ProjectionDefinition,
  ProjectionSource,
  InMemoryProjectionRepository,
  ProjectionApplicationError,
} from '../src/index.js';

function createCounterProjection(): ProjectionDefinition<number> {
  return {
    projectionId: 'counter',
    projectionVersion: 1,
    initial: () => 0,
    apply: (state) => (state as number) + 1,
  };
}

function createRecords(count: number, startSequence = 1): PersistenceRecord[] {
  const factory = new EventFactory();
  const records: PersistenceRecord[] = [];
  for (let i = 0; i < count; i++) {
    const event = factory.createEvent('test.event' as EventType, {
      index: i,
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

describe('ProjectionRunner', () => {
  let engine: ProjectionEngine;
  let runner: ProjectionRunner;
  let repository: InMemoryProjectionRepository;

  beforeEach(() => {
    engine = new ProjectionEngine();
    runner = new ProjectionRunner(engine);
    repository = new InMemoryProjectionRepository();
  });

  describe('rebuild path', () => {
    it('rebuilds and saves to repository', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const result = await runner.rebuild(definition, source, repository);

      expect(result.state).toBe(3);
      expect(result.rebuilt).toBe(true);

      const saved = await repository.load<number>('counter');
      expect(saved).not.toBeNull();
      expect(saved!.lastSequence).toBe(3);
      expect(saved!.state).toBe(3);
    });

    it('rebuild overwrites existing state', async () => {
      const records = createRecords(5);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      await runner.rebuild(definition, source, repository);
      const first = await repository.load<number>('counter');
      expect(first!.lastSequence).toBe(5);

      const fewerRecords = createRecords(2);
      const source2 = new ArrayProjectionSource(fewerRecords);
      await runner.rebuild(definition, source2, repository);

      const second = await repository.load<number>('counter');
      expect(second!.lastSequence).toBe(2);
      expect(second!.state).toBe(2);
    });
  });

  describe('run', () => {
    it('rebuilds when no existing state exists', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const result = await runner.run(definition, source, repository);

      expect(result.state).toBe(3);
      expect(result.rebuilt).toBe(true);

      const saved = await repository.load<number>('counter');
      expect(saved!.lastSequence).toBe(3);
    });

    it('advances when existing state exists', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      const first = await runner.run(definition, source, repository);
      expect(first.state).toBe(3);

      const moreRecords = createRecords(2, 4);
      const allRecords = [...records, ...moreRecords];
      const source2 = new ArrayProjectionSource(allRecords);

      const result = await runner.run(definition, source2, repository);

      expect(result.state).toBe(5);
      expect(result.rebuilt).toBe(false);

      const saved = await repository.load<number>('counter');
      expect(saved!.lastSequence).toBe(5);
      expect(saved!.state).toBe(5);
    });

    it('does nothing when already up to date', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);
      const definition = createCounterProjection();

      await runner.run(definition, source, repository);
      const result = await runner.run(definition, source, repository);

      expect(result.state).toBe(3);
      expect(result.appliedEvents).toBe(0);
    });
  });

  describe('failure rollback', () => {
    it('does not save repository on apply failure during rebuild', async () => {
      const records = createRecords(3);
      const source = new ArrayProjectionSource(records);

      const failingDefinition: ProjectionDefinition<number> = {
        projectionId: 'faulty',
        projectionVersion: 1,
        initial: () => 0,
        apply: (state, _event, position) => {
          if (position.sequence >= 2) throw new Error('fail');
          return (state as number) + 1;
        },
      };

      await expect(
        runner.rebuild(failingDefinition, source, repository),
      ).rejects.toThrow(ProjectionApplicationError);

      const saved = await repository.load<number>('faulty');
      expect(saved).toBeNull();
    });

    it('does not save repository on apply failure during advance', async () => {
      const records = createRecords(2);
      const source = new ArrayProjectionSource(records);

      const definition: ProjectionDefinition<number> = {
        projectionId: 'test',
        projectionVersion: 1,
        initial: () => 0,
        apply: (state) => (state as number) + 1,
      };

      await runner.run(definition, source, repository);

      const savedBefore = await repository.load<number>('test');
      expect(savedBefore!.lastSequence).toBe(2);

      const moreRecords = createRecords(2, 3);
      const failingDefinition: ProjectionDefinition<number> = {
        projectionId: 'test',
        projectionVersion: 1,
        initial: () => 0,
        apply: (state, _event, position) => {
          if (position.sequence >= 4) throw new Error('fail');
          return (state as number) + 1;
        },
      };

      const allRecords = [...records, ...moreRecords];
      const source2 = new ArrayProjectionSource(allRecords);

      await expect(
        runner.run(failingDefinition, source2, repository),
      ).rejects.toThrow(ProjectionApplicationError);

      const savedAfter = await repository.load<number>('test');
      expect(savedAfter!.lastSequence).toBe(2);
      expect(savedAfter!.state).toBe(2);
    });
  });
});
