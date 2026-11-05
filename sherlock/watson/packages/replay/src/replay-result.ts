export interface ReplayResult<TState> {
  readonly state: TState;
  readonly reducerId: string;
  readonly reducerVersion: number;
  readonly totalProcessed: number;
  readonly totalAvailable: number;
  readonly firstSequence: number | null;
  readonly lastSequence: number | null;
  readonly completed: boolean;
  readonly aborted: boolean;
}
