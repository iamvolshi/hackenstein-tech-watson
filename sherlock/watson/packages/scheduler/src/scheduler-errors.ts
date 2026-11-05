export class SchedulerError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'SchedulerError';
  }
}

export class SchedulerDisposedError extends SchedulerError {
  constructor() {
    super('Scheduler has been disposed');
    this.name = 'SchedulerDisposedError';
  }
}

export class TaskCancelledError extends SchedulerError {
  constructor(taskId: string) {
    super(`Task ${taskId} was cancelled before execution`);
    this.name = 'TaskCancelledError';
  }
}

export class InvalidScheduleError extends SchedulerError {
  constructor(message: string) {
    super(message);
    this.name = 'InvalidScheduleError';
  }
}
