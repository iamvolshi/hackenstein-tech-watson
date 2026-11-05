import type { EventEnvelope } from '@archetron/watson-events';
import type { ProjectionPosition } from './projection-position.js';

export interface ProjectionDefinition<TState> {
  readonly projectionId: string;
  readonly projectionVersion: number;

  initial(): TState;

  apply(
    state: Readonly<TState>,
    event: EventEnvelope<unknown>,
    position: ProjectionPosition,
  ): TState | Promise<TState>;
}
