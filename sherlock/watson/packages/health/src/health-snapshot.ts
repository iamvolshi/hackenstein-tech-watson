import type { HealthStatus } from './health-status.js';
import type { HealthCheckType } from './health-check-type.js';
import type { HealthCheckResult } from './health-check-result.js';
import type { HealthSummary } from './health-summary.js';

export interface HealthSnapshot {
  readonly evaluationId: string;
  readonly types: readonly HealthCheckType[];
  readonly status: HealthStatus;
  readonly startedAt: Date;
  readonly completedAt: Date;
  readonly durationMs: number;
  readonly checks: readonly HealthCheckResult[];
  readonly summary: HealthSummary;
}
