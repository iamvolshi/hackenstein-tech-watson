import type { ProjectionState } from './projection-state.js';
import type { ProjectionRepository } from './projection-repository.js';
import {
  ProjectionVersionMismatchError,
  ProjectionSequenceError,
} from './errors.js';

export class InMemoryProjectionRepository implements ProjectionRepository {
  private readonly _states = new Map<string, ProjectionState<unknown>>();

  async load<TState>(projectionId: string): Promise<ProjectionState<TState> | null> {
    const state = this._states.get(projectionId);
    if (!state) return null;
    return state as ProjectionState<TState>;
  }

  async save<TState>(state: ProjectionState<TState>): Promise<void> {
    const existing = this._states.get(state.projectionId);

    if (existing) {
      if (existing.projectionVersion !== state.projectionVersion) {
        throw new ProjectionVersionMismatchError(
          state.projectionId,
          existing.projectionVersion,
          state.projectionVersion,
        );
      }

      if (state.lastSequence < existing.lastSequence) {
        throw new ProjectionSequenceError(
          state.projectionId,
          existing.lastSequence,
          state.lastSequence,
        );
      }
    }

    const frozenState: ProjectionState<unknown> = {
      projectionId: state.projectionId,
      projectionVersion: state.projectionVersion,
      lastSequence: state.lastSequence,
      state: (typeof state.state === 'object' && state.state !== null
        ? Object.freeze({ ...(state.state as Record<string, unknown>) })
        : state.state) as Readonly<unknown>,
    };

    this._states.set(state.projectionId, Object.freeze(frozenState));
  }

  async delete(projectionId: string): Promise<void> {
    this._states.delete(projectionId);
  }

  async exists(projectionId: string): Promise<boolean> {
    return this._states.has(projectionId);
  }
}
