import {
  Clock,
  SystemClock,
  FakeClock,
  ScheduledTask,
  SchedulerHandle,
  Scheduler,
  SchedulerOptions,
  SchedulerError,
  SchedulerDisposedError,
  TaskCancelledError,
  InvalidScheduleError,
  NoopLogger,
} from '../src/index.js';

describe('package exports', () => {
  it('exports Clock type', () => {
    const clock: Clock = new SystemClock();
    expect(clock.now()).toBeInstanceOf(Date);
  });

  it('exports SystemClock', () => {
    expect(SystemClock).toBeDefined();
  });

  it('exports FakeClock', () => {
    expect(FakeClock).toBeDefined();
  });

  it('exports ScheduledTask type', () => {
    const task: ScheduledTask = {
      id: 't1',
      callback: () => {},
      nextExecution: 0,
      interval: 0,
      cancelled: false,
    };
    expect(task.id).toBe('t1');
  });

  it('exports SchedulerHandle type', () => {
    const handle: SchedulerHandle = {
      cancel: () => {},
      isCancelled: () => true,
    };
    expect(handle.isCancelled()).toBe(true);
  });

  it('exports Scheduler', () => {
    const scheduler = new Scheduler({
      clock: new FakeClock(),
      logger: new NoopLogger(),
    });
    expect(scheduler).toBeInstanceOf(Scheduler);
  });

  it('exports SchedulerOptions type', () => {
    const opts: SchedulerOptions = {
      clock: new FakeClock(),
      logger: new NoopLogger(),
    };
    expect(opts.clock).toBeDefined();
  });

  it('exports error classes', () => {
    expect(SchedulerError).toBeDefined();
    expect(SchedulerDisposedError).toBeDefined();
    expect(TaskCancelledError).toBeDefined();
    expect(InvalidScheduleError).toBeDefined();
  });

  it('exports NoopLogger', () => {
    expect(NoopLogger).toBeDefined();
  });
});
