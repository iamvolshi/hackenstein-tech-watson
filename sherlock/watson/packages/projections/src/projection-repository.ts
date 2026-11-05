import type { ProjectionState } from './projection-state.js';

export interface ProjectionRepository {
  load<TState>(projectionId: string): Promise<ProjectionState<TState> | null>;
  save<TState>(state: ProjectionState<TState>): Promise<void>;
  delete(projectionId: string): Promise<void>;
  exists(projectionId: string): Promise<boolean>;
}
