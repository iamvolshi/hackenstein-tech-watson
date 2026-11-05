import { FakeClock, Scheduler, NoopLogger } from '../src/index.js';

function createScheduler(): { clock: FakeClock; scheduler: Scheduler } {
  const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
  const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
  return { clock, scheduler };
}

describe('recurring execution', () => {
  it('executes repeatedly at the specified interval', () => {
    const { clock, scheduler } = createScheduler();
    let count = 0;

    scheduler.scheduleRecurring(100, () => { count++; });

    clock.advance(100);
    scheduler.tick();
    expect(count).toBe(1);

    clock.advance(100);
    scheduler.tick();
    expect(count).toBe(2);

    clock.advance(200);
    scheduler.tick();
    expect(count).toBe(3);
  });

  it('intervals are measured from completion of previous execution', () => {
    const { clock, scheduler } = createScheduler();
    const timeline: number[] = [];

    scheduler.scheduleRecurring(100, () => {
      timeline.push(clock.now().getTime());
    });

    clock.advance(100);
    scheduler.tick();
    expect(timeline).toHaveLength(1);

    clock.advance(50);
    scheduler.tick();
    expect(timeline).toHaveLength(1);

    clock.advance(50);
    scheduler.tick();
    expect(timeline).toHaveLength(2);
  });

  it('cancels future executions without affecting current', () => {
    const { clock, scheduler } = createScheduler();
    let count = 0;

    const handle = scheduler.scheduleRecurring(100, () => {
      count++;
    });

    clock.advance(100);
    scheduler.tick();
    expect(count).toBe(1);

    handle.cancel();

    clock.advance(200);
    scheduler.tick();
    expect(count).toBe(1);
  });

  it('never overlaps executions of the same task', () => {
    const { clock, scheduler } = createScheduler();
    const running: boolean[] = [];

    scheduler.scheduleRecurring(50, () => {
      running.push(true);
    });

    clock.advance(50);
    scheduler.tick();
    expect(running).toHaveLength(1);

    clock.advance(50);
    scheduler.tick();
    expect(running).toHaveLength(2);
  });

  it('maintains count across multiple ticks', () => {
    const { clock, scheduler } = createScheduler();
    let count = 0;

    scheduler.scheduleRecurring(10, () => { count++; });

    for (let i = 0; i < 10; i++) {
      clock.advance(10);
      scheduler.tick();
    }

    expect(count).toBe(10);
  });

  it('reschedules after completion (not at fixed interval)', () => {
    const { clock, scheduler } = createScheduler();
    const executionTimes: number[] = [];

    scheduler.scheduleRecurring(100, () => {
      executionTimes.push(clock.now().getTime());
    });

    clock.advance(100);
    scheduler.tick();
    expect(executionTimes[0]).toBe(new Date('2024-01-01T00:00:00Z').getTime() + 100);

    clock.advance(200);
    scheduler.tick();
    expect(executionTimes[1]).toBe(new Date('2024-01-01T00:00:00Z').getTime() + 300);
  });
});
