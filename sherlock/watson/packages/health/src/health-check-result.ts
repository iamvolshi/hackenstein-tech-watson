import { HealthStatus } from './health-status.js';
import { deepFreeze } from './deep-freeze.js';

export interface HealthCheckResult {
  readonly checkId: string;
  readonly status: HealthStatus;
  readonly message?: string;
  readonly durationMs: number;
  readonly observedAt: Date;
  readonly details?: Readonly<Record<string, unknown>>;
}

export function healthy(
  checkId: string,
  message?: string,
  details?: Record<string, unknown>,
): HealthCheckResult {
  return deepFreeze({
    checkId,
    status: HealthStatus.Healthy,
    message,
    durationMs: 0,
    observedAt: new Date(),
    details: details ? deepFreeze({ ...details }) : undefined,
  }) as HealthCheckResult;
}

export function degraded(
  checkId: string,
  message?: string,
  details?: Record<string, unknown>,
): HealthCheckResult {
  return deepFreeze({
    checkId,
    status: HealthStatus.Degraded,
    message,
    durationMs: 0,
    observedAt: new Date(),
    details: details ? deepFreeze({ ...details }) : undefined,
  }) as HealthCheckResult;
}

export function unhealthy(
  checkId: string,
  message?: string,
  details?: Record<string, unknown>,
): HealthCheckResult {
  return deepFreeze({
    checkId,
    status: HealthStatus.Unhealthy,
    message,
    durationMs: 0,
    observedAt: new Date(),
    details: details ? deepFreeze({ ...details }) : undefined,
  }) as HealthCheckResult;
}

export function unknown(
  checkId: string,
  message?: string,
  details?: Record<string, unknown>,
): HealthCheckResult {
  return deepFreeze({
    checkId,
    status: HealthStatus.Unknown,
    message,
    durationMs: 0,
    observedAt: new Date(),
    details: details ? deepFreeze({ ...details }) : undefined,
  }) as HealthCheckResult;
}
