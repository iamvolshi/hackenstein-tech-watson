import { FakeClock, Scheduler, NoopLogger } from '../src/index.js';

function createScheduler(): { clock: FakeClock; scheduler: Scheduler } {
  const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
  const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
  return { clock, scheduler };
}

describe('delayed execution', () => {
  it('executes a one-shot task after the specified delay', () => {
    const { clock, scheduler } = createScheduler();
    const executed: string[] = [];

    scheduler.schedule(1000, () => executed.push('fired'));
    expect(executed).toEqual([]);

    clock.advance(999);
    scheduler.tick();
    expect(executed).toEqual([]);

    clock.advance(1);
    scheduler.tick();
    expect(executed).toEqual(['fired']);
  });

  it('does not fire before the delay', () => {
    const { clock, scheduler } = createScheduler();
    let fired = false;

    scheduler.schedule(5000, () => { fired = true; });

    clock.advance(4999);
    scheduler.tick();
    expect(fired).toBe(false);
  });

  it('fires tasks in registration order when due at the same instant', () => {
    const { clock, scheduler } = createScheduler();
    const order: string[] = [];

    scheduler.schedule(1000, () => order.push('first'));
    scheduler.schedule(1000, () => order.push('second'));
    scheduler.schedule(1000, () => order.push('third'));

    clock.advance(1000);
    scheduler.tick();

    expect(order).toEqual(['first', 'second', 'third']);
  });

  it('executes a zero-delay task on the next tick', () => {
    const { scheduler } = createScheduler();
    let fired = false;

    scheduler.schedule(0, () => { fired = true; });
    expect(fired).toBe(false);

    scheduler.tick();
    expect(fired).toBe(true);
  });

  it('executes tasks with different delays in order', () => {
    const { clock, scheduler } = createScheduler();
    const order: string[] = [];

    scheduler.schedule(200, () => order.push('third'));
    scheduler.schedule(0, () => order.push('first'));
    scheduler.schedule(100, () => order.push('second'));

    clock.advance(200);
    scheduler.tick();

    expect(order).toEqual(['first', 'second', 'third']);
  });

  it('removes one-shot tasks after execution', () => {
    const { clock, scheduler } = createScheduler();

    scheduler.schedule(100, () => {});
    expect(scheduler.pendingCount).toBe(1);

    clock.advance(100);
    scheduler.tick();

    expect(scheduler.pendingCount).toBe(0);
  });
});
