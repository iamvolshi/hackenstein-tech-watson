import type { Clock } from './clock.js';
import type { Logger } from '@archetron/watson-logging';
import type { ScheduledTask } from './scheduled-task.js';
import type { SchedulerHandle } from './scheduler-handle.js';
import { SchedulerDisposedError, InvalidScheduleError } from './scheduler-errors.js';

interface TaskEntry {
  readonly id: string;
  readonly callback: () => void;
  nextExecution: number;
  readonly interval: number;
  cancelled: boolean;
  readonly order: number;
}

export class Scheduler {
  private readonly _clock: Clock;
  private readonly _logger: Logger;
  private readonly _tasks: Map<string, TaskEntry>;
  private _nextOrder: number;
  private _disposed: boolean;
  private _ticking: boolean;

  constructor(options: { readonly clock: Clock; readonly logger: Logger }) {
    this._clock = options.clock;
    this._logger = options.logger;
    this._tasks = new Map();
    this._nextOrder = 0;
    this._disposed = false;
    this._ticking = false;
  }

  schedule(delay: number, callback: () => void): SchedulerHandle {
    this.ensureNotDisposed();

    if (delay < 0) {
      throw new InvalidScheduleError('Delay must be non-negative');
    }

    const id = this.generateId();
    const now = this._clock.now().getTime();
    const entry: TaskEntry = {
      id,
      callback,
      nextExecution: now + delay,
      interval: 0,
      cancelled: false,
      order: this._nextOrder++,
    };

    this._tasks.set(id, entry);
    this._logger.debug(`Scheduled one-shot task ${id} in ${delay}ms [at ${new Date(entry.nextExecution).toISOString()}]`);

    return this.createHandle(entry);
  }

  scheduleRecurring(interval: number, callback: () => void): SchedulerHandle {
    this.ensureNotDisposed();

    if (interval <= 0) {
      throw new InvalidScheduleError('Recurring interval must be positive');
    }

    const id = this.generateId();
    const now = this._clock.now().getTime();
    const entry: TaskEntry = {
      id,
      callback,
      nextExecution: now + interval,
      interval,
      cancelled: false,
      order: this._nextOrder++,
    };

    this._tasks.set(id, entry);
    this._logger.debug(`Scheduled recurring task ${id} every ${interval}ms`);

    return this.createHandle(entry);
  }

  cancel(taskId: string): void {
    const entry = this._tasks.get(taskId);
    if (entry === undefined) {
      this._logger.debug(`Cancel ignored: unknown task ${taskId}`);
      return;
    }
    if (entry.cancelled) {
      return;
    }
    entry.cancelled = true;
    this._logger.debug(`Cancelled task ${taskId}`);
    this._tasks.delete(taskId);
  }

  dispose(): void {
    this._disposed = true;
    const count = this._tasks.size;
    for (const entry of this._tasks.values()) {
      entry.cancelled = true;
    }
    this._tasks.clear();
    this._logger.info(`Scheduler disposed — cancelled ${count} pending task(s)`);
  }

  tick(): number {
    if (this._ticking) {
      this._logger.warn('Scheduler.tick() called reentrantly — skipping');
      return 0;
    }

    this._ticking = true;
    let executed = 0;

    try {
      const now = this._clock.now().getTime();
      const due = this.getDueTasks(now);

      for (const entry of due) {
        if (entry.cancelled || !this._tasks.has(entry.id)) {
          continue;
        }

        try {
          entry.callback();
          executed++;
        } catch (err: unknown) {
          const error = err instanceof Error ? err : new Error(String(err));
          this._logger.error(`Task ${entry.id} failed: ${error.message}`);
        }

        if (entry.interval > 0 && !entry.cancelled) {
          entry.nextExecution = this._clock.now().getTime() + entry.interval;
          this._tasks.set(entry.id, entry);
          this._logger.debug(`Rescheduled recurring task ${entry.id} for ${new Date(entry.nextExecution).toISOString()}`);
        } else {
          this._tasks.delete(entry.id);
        }
      }
    } finally {
      this._ticking = false;
    }

    return executed;
  }

  getTask(taskId: string): ScheduledTask | undefined {
    const entry = this._tasks.get(taskId);
    if (entry === undefined) {
      return undefined;
    }
    return {
      id: entry.id,
      callback: entry.callback,
      nextExecution: entry.nextExecution,
      interval: entry.interval,
      cancelled: entry.cancelled,
    };
  }

  get pendingCount(): number {
    return this._tasks.size;
  }

  private ensureNotDisposed(): void {
    if (this._disposed) {
      throw new SchedulerDisposedError();
    }
  }

  private getDueTasks(now: number): TaskEntry[] {
    const due: TaskEntry[] = [];
    for (const entry of this._tasks.values()) {
      if (!entry.cancelled && entry.nextExecution <= now) {
        due.push(entry);
      }
    }
    due.sort((a, b) => {
      const timeDiff = a.nextExecution - b.nextExecution;
      if (timeDiff !== 0) return timeDiff;
      return a.order - b.order;
    });
    return due;
  }

  private generateId(): string {
    return `task_${this._nextOrder}_${Date.now()}`;
  }

  private createHandle(entry: TaskEntry): SchedulerHandle {
    return {
      cancel: () => {
        if (!entry.cancelled) {
          this.cancel(entry.id);
        }
      },
      isCancelled: () => entry.cancelled,
    };
  }
}
