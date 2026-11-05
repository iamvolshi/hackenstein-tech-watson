import type { EventEnvelope } from '@archetron/watson-events';

export interface ReplayReducer<TState> {
  readonly reducerId: string;
  readonly reducerVersion: number;
  initial(): TState;
  reduce(state: TState, event: EventEnvelope): TState;
}
