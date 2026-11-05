export interface CommandResult<TResult> {
  readonly success: boolean;
  readonly commandType: string;
  readonly value: TResult;
  readonly duration: number;
}
