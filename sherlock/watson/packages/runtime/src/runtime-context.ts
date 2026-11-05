export interface RuntimeContext {
  readonly runtimeId: string;
  readonly runtimeVersion: string;
  readonly startupTimestamp: number;
  readonly environment: string;
  readonly configuration: Readonly<Record<string, unknown>>;
}
