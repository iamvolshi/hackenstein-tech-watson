import type { HealthRegistry } from './health-registry.js';
import { HealthCheckType } from './health-check-type.js';
import type { HealthCheckRegistration } from './health-check-registration.js';
import type { HealthCheckContext } from './health-check-context.js';
import type { HealthCheckResult } from './health-check-result.js';
import type { HealthSnapshot } from './health-snapshot.js';
import type { HealthSummary } from './health-summary.js';
import type { DiagnosticReport, DiagnosticComponent } from './diagnostic-report.js';
import type { HealthOptions } from './health-options.js';
import { HealthStatus } from './health-status.js';
import { DEFAULT_HEALTH_OPTIONS, validateOptions } from './health-options.js';
import {
  HealthEvaluatorDisposedError,
  HealthClockError,
  HealthRegistryDisposedError,
} from './health-errors.js';
import { deepFreeze } from './deep-freeze.js';
import type { Logger } from '@archetron/watson-logging';
import type { Clock } from '@archetron/watson-scheduler';

export interface EvaluationIdGenerator {
  next(): string;
}

export interface TimeoutProvider {
  createAbortSignal(timeoutMs: number): AbortSignal;
}

export interface HealthEvaluatorOptions {
  readonly registry: HealthRegistry;
  readonly clock: Clock;
  readonly logger: Logger;
  readonly configuration: Readonly<Record<string, unknown>>;
  readonly idGenerator: EvaluationIdGenerator;
  readonly timeoutProvider: TimeoutProvider;
  readonly options?: Partial<HealthOptions>;
}

export class HealthEvaluator {
  private readonly _registry: HealthRegistry;
  private readonly _clock: Clock;
  private readonly _logger: Logger;
  private readonly _configuration: Readonly<Record<string, unknown>>;
  private readonly _idGenerator: EvaluationIdGenerator;
  private readonly _timeoutProvider: TimeoutProvider;
  private readonly _options: HealthOptions;
  private _disposed: boolean;

  constructor(opts: HealthEvaluatorOptions) {
    this._registry = opts.registry;
    this._clock = opts.clock;
    this._logger = opts.logger;
    this._configuration = opts.configuration;
    this._idGenerator = opts.idGenerator;
    this._timeoutProvider = opts.timeoutProvider;
    this._options = validateOptions({
      ...DEFAULT_HEALTH_OPTIONS,
      ...opts.options,
    });
    this._disposed = false;
  }

  async evaluateLiveness(): Promise<HealthSnapshot> {
    return this.evaluate([HealthCheckType.Liveness]);
  }

  async evaluateReadiness(): Promise<HealthSnapshot> {
    return this.evaluate([HealthCheckType.Readiness]);
  }

  async evaluateDiagnostics(): Promise<DiagnosticReport> {
    this.ensureNotDisposed();

    const snapshot = await this.evaluate([
      HealthCheckType.Liveness,
      HealthCheckType.Readiness,
      HealthCheckType.Diagnostic,
    ]);

    const registrations = this.getAllRegistrations();

    const components: DiagnosticComponent[] = snapshot.checks.map((result) => {
      const reg = registrations.find((r) => r.check.id === result.checkId);
      return deepFreeze({
        checkId: result.checkId,
        name: reg?.check.name ?? result.checkId,
        types: deepFreeze([...(reg?.types ?? [])]) as readonly HealthCheckType[],
        critical: reg?.critical ?? false,
        tags: deepFreeze([...(reg?.tags ?? [])]) as readonly string[],
        result,
      }) as DiagnosticComponent;
    });

    const report: DiagnosticReport = deepFreeze({
      snapshot,
      generatedAt: this._clock.now(),
      components: deepFreeze(components),
    }) as DiagnosticReport;

    this._logger.debug(
      `Diagnostic report generated — ${components.length} component(s)`,
    );

    return report;
  }

  async evaluate(types: readonly HealthCheckType[]): Promise<HealthSnapshot> {
    this.ensureNotDisposed();

    if (this._registry.disposed) {
      throw new HealthRegistryDisposedError();
    }

    const evaluationId = this._idGenerator.next();
    const startedAt = this._clock.now();

    this._logger.debug(
      `Health evaluation ${evaluationId} started — types: ${types.join(', ')}`,
    );

    const registrations = this.resolveRegistrations(types);
    const sorted = this.sortRegistrations(registrations);

    const results: HealthCheckResult[] = [];

    for (const reg of sorted) {
      const result = await this.executeCheck(reg, evaluationId, startedAt);
      results.push(result);
    }

    const completedAt = this._clock.now();
    const durationMs = completedAt.getTime() - startedAt.getTime();

    if (durationMs < 0) {
      throw new HealthClockError(
        `Negative duration detected: ${durationMs}ms`,
      );
    }

    const summary = this.buildSummary(results, sorted);
    const status = this.aggregateStatus(results, sorted);

    const snapshot: HealthSnapshot = deepFreeze({
      evaluationId,
      types: deepFreeze([...types]) as readonly HealthCheckType[],
      status,
      startedAt,
      completedAt,
      durationMs,
      checks: deepFreeze(results),
      summary,
    }) as HealthSnapshot;

    this._logger.debug(
      `Health evaluation ${evaluationId} completed — ${status}`,
    );

    return snapshot;
  }

  dispose(): void {
    if (this._disposed) {
      return;
    }
    this._disposed = true;
    this._logger.info('HealthEvaluator disposed');
  }

  private ensureNotDisposed(): void {
    if (this._disposed) {
      throw new HealthEvaluatorDisposedError();
    }
  }

  private resolveRegistrations(
    types: readonly HealthCheckType[],
  ): readonly HealthCheckRegistration[] {
    const seen = new Set<string>();
    const result: HealthCheckRegistration[] = [];

    for (const type of types) {
      const regs = this._registry.getByType(type);
      for (const reg of regs) {
        if (!seen.has(reg.check.id)) {
          seen.add(reg.check.id);
          result.push(reg);
        }
      }
    }

    return result;
  }

  private sortRegistrations(
    registrations: readonly HealthCheckRegistration[],
  ): HealthCheckRegistration[] {
    return [...registrations].sort((a, b) => {
      if (a.priority !== b.priority) {
        return b.priority - a.priority;
      }
      return a.registrationOrder - b.registrationOrder;
    });
  }

  private async executeCheck(
    reg: HealthCheckRegistration,
    evaluationId: string,
    startedAt: Date,
  ): Promise<HealthCheckResult> {
    const timeoutMs = reg.timeoutMs ?? this._options.defaultTimeoutMs;
    const timeoutSignal = this._timeoutProvider.createAbortSignal(timeoutMs);

    const context: HealthCheckContext = {
      logger: this._logger,
      clock: this._clock,
      configuration: this._configuration,
      signal: timeoutSignal,
      evaluationId,
      startedAt,
    };

    const checkStart = this._clock.now();

    try {
      const timeoutPromise = new Promise<never>((_, reject) => {
        if (timeoutSignal.aborted) {
          reject(new Error('Timed out'));
          return;
        }
        timeoutSignal.addEventListener('abort', () => {
          reject(new Error('Timed out'));
        }, { once: true });
      });

      const result = await Promise.race([
        reg.check.execute(context),
        timeoutPromise,
      ]);

      const observedAt = this._clock.now();
      const durationMs = observedAt.getTime() - checkStart.getTime();

      if (durationMs < 0) {
        throw new HealthClockError(
          `Negative duration for check ${reg.check.id}: ${durationMs}ms`,
        );
      }

      return deepFreeze({
        ...result,
        checkId: reg.check.id,
        durationMs,
        observedAt,
      }) as HealthCheckResult;
    } catch (err: unknown) {
      const observedAt = this._clock.now();
      const durationMs = observedAt.getTime() - checkStart.getTime();
      const safeDuration = durationMs < 0 ? 0 : durationMs;

      if (err instanceof HealthClockError) {
        throw err;
      }

      if (timeoutSignal.aborted) {
        this._logger.warn(
          `Health check timed out: ${reg.check.id} (${timeoutMs}ms)`,
        );
        return deepFreeze({
          checkId: reg.check.id,
          status: HealthStatus.Unhealthy,
          message: 'Health check timed out.',
          durationMs: safeDuration,
          observedAt,
          details: deepFreeze({ timeoutMs }) as Readonly<Record<string, unknown>>,
        }) as HealthCheckResult;
      }

      const errorName =
        err instanceof Error ? err.constructor.name : 'UnknownError';
      this._logger.warn(
        `Health check execution failed: ${reg.check.id} — ${err instanceof Error ? err.message : String(err)}`,
      );

      return deepFreeze({
        checkId: reg.check.id,
        status: HealthStatus.Unhealthy,
        message: 'Health check execution failed.',
        durationMs: safeDuration,
        observedAt,
        details: deepFreeze({ errorName }) as Readonly<Record<string, unknown>>,
      }) as HealthCheckResult;
    }
  }

  private buildSummary(
    results: readonly HealthCheckResult[],
    registrations: readonly HealthCheckRegistration[],
  ): HealthSummary {
    let healthyCount = 0;
    let degradedCount = 0;
    let unhealthyCount = 0;
    let unknownCount = 0;

    for (const r of results) {
      switch (r.status) {
        case HealthStatus.Healthy:
          healthyCount++;
          break;
        case HealthStatus.Degraded:
          degradedCount++;
          break;
        case HealthStatus.Unhealthy:
          unhealthyCount++;
          break;
        case HealthStatus.Unknown:
          unknownCount++;
          break;
      }
    }

    let criticalFailures = 0;
    for (const reg of registrations) {
      if (!reg.critical) continue;
      const result = results.find((r) => r.checkId === reg.check.id);
      if (!result) continue;
      if (
        result.status === HealthStatus.Unhealthy ||
        result.status === HealthStatus.Unknown
      ) {
        criticalFailures++;
      }
    }

    return deepFreeze({
      total: results.length,
      healthy: healthyCount,
      degraded: degradedCount,
      unhealthy: unhealthyCount,
      unknown: unknownCount,
      criticalFailures,
    }) as HealthSummary;
  }

  private aggregateStatus(
    results: readonly HealthCheckResult[],
    registrations: readonly HealthCheckRegistration[],
  ): HealthStatus {
    if (results.length === 0) {
      return HealthStatus.Unknown;
    }

    const registrationMap = new Map<string, HealthCheckRegistration>();
    for (const reg of registrations) {
      registrationMap.set(reg.check.id, reg);
    }

    let hasHealthy = false;
    let hasUnhealthy = false;
    let hasUnknownTreated = false;
    let hasDegraded = false;

    for (const result of results) {
      const reg = registrationMap.get(result.checkId);
      const isCritical = reg?.critical ?? false;

      switch (result.status) {
        case HealthStatus.Healthy:
          hasHealthy = true;
          break;
        case HealthStatus.Unhealthy:
          hasUnhealthy = true;
          if (isCritical) {
            return HealthStatus.Unhealthy;
          }
          break;
        case HealthStatus.Unknown:
          if (this._options.unknownIsUnhealthy) {
            hasUnhealthy = true;
            if (isCritical) {
              return HealthStatus.Unhealthy;
            }
          } else {
            hasUnknownTreated = true;
            if (isCritical) {
              hasUnhealthy = true;
            }
          }
          break;
        case HealthStatus.Degraded:
          hasDegraded = true;
          if (isCritical) {
            return HealthStatus.Degraded;
          }
          break;
      }
    }

    if (hasUnhealthy) return HealthStatus.Unhealthy;
    if (hasDegraded) return HealthStatus.Degraded;

    if (hasUnknownTreated) {
      if (hasHealthy) return HealthStatus.Degraded;
      return HealthStatus.Unknown;
    }

    return HealthStatus.Healthy;
  }

  private getAllRegistrations(): readonly HealthCheckRegistration[] {
    return this._registry.getAll();
  }
}
