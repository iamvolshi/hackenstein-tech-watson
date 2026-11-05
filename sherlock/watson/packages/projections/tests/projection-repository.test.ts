import {
  InMemoryProjectionRepository,
  ProjectionVersionMismatchError,
  ProjectionSequenceError,
} from '../src/index.js';

describe('InMemoryProjectionRepository', () => {
  let repository: InMemoryProjectionRepository;

  beforeEach(() => {
    repository = new InMemoryProjectionRepository();
  });

  describe('save and load', () => {
    it('saves and loads a projection state', async () => {
      await repository.save({
        projectionId: 'counter',
        projectionVersion: 1,
        lastSequence: 5,
        state: { count: 5 },
      });

      const loaded = await repository.load<{ count: number }>('counter');
      expect(loaded).not.toBeNull();
      expect(loaded!.projectionId).toBe('counter');
      expect(loaded!.projectionVersion).toBe(1);
      expect(loaded!.lastSequence).toBe(5);
      expect(loaded!.state).toEqual({ count: 5 });
    });

    it('returns null for unknown projection', async () => {
      const loaded = await repository.load('nonexistent');
      expect(loaded).toBeNull();
    });

    it('returns immutable state values', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 1,
        state: { items: [1, 2, 3] },
      });

      const loaded = await repository.load<{ items: number[] }>('test');
      expect(Object.isFrozen(loaded!.state)).toBe(true);
    });
  });

  describe('exists', () => {
    it('returns true after save', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 1,
        state: { value: 1 },
      });

      expect(await repository.exists('test')).toBe(true);
    });

    it('returns false for unknown projection', async () => {
      expect(await repository.exists('unknown')).toBe(false);
    });

    it('returns false after delete', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 1,
        state: { value: 1 },
      });
      await repository.delete('test');
      expect(await repository.exists('test')).toBe(false);
    });
  });

  describe('delete', () => {
    it('removes projection state', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 1,
        state: { value: 1 },
      });

      await repository.delete('test');
      const loaded = await repository.load('test');
      expect(loaded).toBeNull();
    });

    it('is idempotent', async () => {
      await repository.delete('nonexistent');
      expect(await repository.exists('nonexistent')).toBe(false);
    });
  });

  describe('version mismatch', () => {
    it('rejects save with different version', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 5,
        state: { value: 5 },
      });

      await expect(
        repository.save({
          projectionId: 'test',
          projectionVersion: 2,
          lastSequence: 6,
          state: { value: 6 },
        }),
      ).rejects.toThrow(ProjectionVersionMismatchError);
    });

    it('allows save with same version', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 5,
        state: { value: 5 },
      });

      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 6,
        state: { value: 6 },
      });

      const loaded = await repository.load('test');
      expect(loaded!.lastSequence).toBe(6);
      expect(loaded!.state).toEqual({ value: 6 });
    });
  });

  describe('backwards sequence rejection', () => {
    it('rejects save with lower sequence', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 10,
        state: { value: 10 },
      });

      await expect(
        repository.save({
          projectionId: 'test',
          projectionVersion: 1,
          lastSequence: 5,
          state: { value: 5 },
        }),
      ).rejects.toThrow(ProjectionSequenceError);
    });

    it('allows idempotent save with same sequence', async () => {
      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 10,
        state: { value: 10 },
      });

      await repository.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 10,
        state: { value: 10 },
      });

      const loaded = await repository.load('test');
      expect(loaded!.lastSequence).toBe(10);
    });
  });

  describe('isolation', () => {
    it('instances do not share state', async () => {
      const repo1 = new InMemoryProjectionRepository();
      const repo2 = new InMemoryProjectionRepository();

      await repo1.save({
        projectionId: 'test',
        projectionVersion: 1,
        lastSequence: 1,
        state: { value: 1 },
      });

      expect(await repo2.exists('test')).toBe(false);
    });
  });
});
