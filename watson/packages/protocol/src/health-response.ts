export interface HealthResponse {
  readonly available: boolean;
  readonly protocolVersion: string;
  readonly engineVersion: string;
  readonly replaySupported: boolean;
  readonly ready: boolean;
  readonly status: string;
}
