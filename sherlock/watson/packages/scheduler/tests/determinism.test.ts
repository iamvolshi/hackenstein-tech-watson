import { FakeClock, Scheduler, NoopLogger } from '../src/index.js';

function runSequence(): string[] {
  const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
  const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
  const order: string[] = [];

  scheduler.schedule(100, () => order.push('A'));
  scheduler.schedule(50, () => order.push('B-fast'));
  scheduler.schedule(100, () => order.push('A2'));
  scheduler.scheduleRecurring(300, () => order.push('R'));
  scheduler.schedule(50, () => order.push('B2-fast'));
  scheduler.schedule(200, () => order.push('C'));

  clock.advance(50);
  scheduler.tick();
  clock.advance(50);
  scheduler.tick();
  clock.advance(50);
  scheduler.tick();
  clock.advance(50);
  scheduler.tick();
  clock.advance(100);
  scheduler.tick();

  return order;
}

describe('determinism', () => {
  it('produces identical results across repeated runs', () => {
    const result1 = runSequence();
    const result2 = runSequence();
    const result3 = runSequence();

    expect(result1).toEqual(result2);
    expect(result2).toEqual(result3);
  });

  it('orders tasks by execution time then registration order', () => {
    const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
    const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
    const order: string[] = [];

    scheduler.schedule(100, () => order.push('C'));
    scheduler.schedule(0, () => order.push('A'));
    scheduler.schedule(50, () => order.push('B'));

    clock.advance(100);
    scheduler.tick();

    expect(order).toEqual(['A', 'B', 'C']);
  });

  it('recurring tasks maintain consistent order across multiple ticks', () => {
    const results: string[][] = [];

    for (let run = 0; run < 5; run++) {
      const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
      const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
      const order: string[] = [];

      scheduler.scheduleRecurring(100, () => order.push('R1'));
      scheduler.scheduleRecurring(100, () => order.push('R2'));

      for (let i = 0; i < 3; i++) {
        clock.advance(100);
        scheduler.tick();
      }

      results.push(order);
    }

    for (let i = 1; i < results.length; i++) {
      expect(results[i]).toEqual(results[0]);
    }
  });
});
