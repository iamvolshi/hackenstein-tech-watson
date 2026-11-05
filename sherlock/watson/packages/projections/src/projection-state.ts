export interface ProjectionState<TState> {
  readonly projectionId: string;
  readonly projectionVersion: number;
  readonly lastSequence: number;
  readonly state: Readonly<TState>;
}
