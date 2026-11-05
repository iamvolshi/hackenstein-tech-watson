import { FakeClock, Scheduler, NoopLogger } from '../src/index.js';

function createScheduler(): { clock: FakeClock; scheduler: Scheduler } {
  const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
  const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
  return { clock, scheduler };
}

describe('cancellation', () => {
  it('cancels a pending one-shot task before it executes', () => {
    const { clock, scheduler } = createScheduler();
    let fired = false;

    const handle = scheduler.schedule(100, () => { fired = true; });
    handle.cancel();

    clock.advance(100);
    scheduler.tick();

    expect(fired).toBe(false);
  });

  it('isCancelled returns true after cancel', () => {
    const { scheduler } = createScheduler();

    const handle = scheduler.schedule(100, () => {});
    expect(handle.isCancelled()).toBe(false);

    handle.cancel();
    expect(handle.isCancelled()).toBe(true);
  });

  it('cancelling a recurring task stops future executions', () => {
    const { clock, scheduler } = createScheduler();
    let count = 0;

    const handle = scheduler.scheduleRecurring(100, () => { count++; });

    clock.advance(100);
    scheduler.tick();
    expect(count).toBe(1);

    handle.cancel();

    clock.advance(500);
    scheduler.tick();
    expect(count).toBe(1);
  });

  it('cancelling an already-cancelled task is idempotent', () => {
    const { clock, scheduler } = createScheduler();
    let count = 0;

    const handle = scheduler.schedule(100, () => { count++; });
    handle.cancel();
    handle.cancel();

    clock.advance(100);
    scheduler.tick();

    expect(count).toBe(0);
  });

  it('cancelling an unknown task does nothing', () => {
    const { scheduler } = createScheduler();
    expect(() => scheduler.cancel('nonexistent')).not.toThrow();
  });
});
