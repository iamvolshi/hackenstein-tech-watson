import { FakeClock, Scheduler, NoopLogger, SchedulerDisposedError, InvalidScheduleError } from '../src/index.js';

function createScheduler(): { clock: FakeClock; scheduler: Scheduler } {
  const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
  const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
  return { clock, scheduler };
}

describe('lifecycle', () => {
  it('starts active and accepts tasks', () => {
    const { scheduler } = createScheduler();
    const handle = scheduler.schedule(100, () => {});
    expect(handle.isCancelled()).toBe(false);
  });

  it('dispose cancels all pending tasks', () => {
    const { clock, scheduler } = createScheduler();
    let fired = false;

    scheduler.schedule(100, () => { fired = true; });
    scheduler.dispose();

    clock.advance(100);
    scheduler.tick();

    expect(fired).toBe(false);
  });

  it('dispose rejects new one-shot schedules', () => {
    const { scheduler } = createScheduler();
    scheduler.dispose();

    expect(() => scheduler.schedule(100, () => {})).toThrow(SchedulerDisposedError);
  });

  it('dispose rejects recurring schedules', () => {
    const { scheduler } = createScheduler();
    scheduler.dispose();

    expect(() => scheduler.scheduleRecurring(100, () => {})).toThrow(SchedulerDisposedError);
  });

  it('tick after dispose is a no-op', () => {
    const { clock, scheduler } = createScheduler();
    let fired = false;

    scheduler.schedule(100, () => { fired = true; });
    scheduler.dispose();

    clock.advance(100);
    const executed = scheduler.tick();

    expect(executed).toBe(0);
    expect(fired).toBe(false);
  });

  it('cancel after dispose is safe', () => {
    const { scheduler } = createScheduler();
    scheduler.dispose();
    expect(() => scheduler.cancel('any')).not.toThrow();
  });

  it('pending tasks are cancelled on dispose', () => {
    const { scheduler } = createScheduler();
    const handle = scheduler.schedule(100, () => {});
    scheduler.dispose();
    expect(handle.isCancelled()).toBe(true);
  });

  it('rejects negative delay', () => {
    const { scheduler } = createScheduler();
    expect(() => scheduler.schedule(-1, () => {})).toThrow(InvalidScheduleError);
  });

  it('rejects zero interval for recurring', () => {
    const { scheduler } = createScheduler();
    expect(() => scheduler.scheduleRecurring(0, () => {})).toThrow(InvalidScheduleError);
  });

  it('rejects negative interval for recurring', () => {
    const { scheduler } = createScheduler();
    expect(() => scheduler.scheduleRecurring(-1, () => {})).toThrow(InvalidScheduleError);
  });
});
