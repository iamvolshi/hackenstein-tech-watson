export interface ProjectionResult<TState> {
  readonly projectionId: string;
  readonly projectionVersion: number;
  readonly state: Readonly<TState>;
  readonly availableEvents: number;
  readonly appliedEvents: number;
  readonly startingSequence: number;
  readonly endingSequence: number;
  readonly rebuilt: boolean;
}
