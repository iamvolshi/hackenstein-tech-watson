import { FakeClock, Scheduler, NoopLogger } from '../src/index.js';

describe('FakeClock', () => {
  it('starts at epoch by default', () => {
    const clock = new FakeClock();
    expect(clock.now().getTime()).toBe(0);
  });

  it('starts at a given initial date', () => {
    const date = new Date('2025-06-15T12:00:00Z');
    const clock = new FakeClock(date);
    expect(clock.now().getTime()).toBe(date.getTime());
  });

  it('advances time by the given milliseconds', () => {
    const clock = new FakeClock(new Date('2024-01-01T00:00:00Z'));
    clock.advance(5000);
    expect(clock.now().toISOString()).toBe('2024-01-01T00:00:05.000Z');
  });

  it('accumulates multiple advances', () => {
    const clock = new FakeClock();
    clock.advance(1000);
    clock.advance(2000);
    clock.advance(3000);
    expect(clock.now().getTime()).toBe(6000);
  });

  it('supports setTime to jump to an arbitrary date', () => {
    const clock = new FakeClock();
    clock.setTime(new Date('2030-01-01T00:00:00Z'));
    expect(clock.now().toISOString()).toBe('2030-01-01T00:00:00.000Z');
  });

  it('rejects negative advancement', () => {
    const clock = new FakeClock();
    expect(() => clock.advance(-100)).toThrow('Cannot advance time by a negative value');
  });

  it('drives one-shot tasks deterministically with scheduler', () => {
    const clock = new FakeClock(new Date('2024-06-01T00:00:00Z'));
    const scheduler = new Scheduler({ clock, logger: new NoopLogger() });
    const executed: string[] = [];

    scheduler.schedule(1000, () => executed.push('A'));
    scheduler.schedule(500, () => executed.push('B'));

    clock.advance(500);
    scheduler.tick();
    expect(executed).toEqual(['B']);

    clock.advance(500);
    scheduler.tick();
    expect(executed).toEqual(['B', 'A']);
  });

  it('requires no real waiting', () => {
    const start = Date.now();
    const clock = new FakeClock();
    clock.advance(86400000);
    expect(clock.now().getTime()).toBe(86400000);
    const elapsed = Date.now() - start;
    expect(elapsed).toBeLessThan(100);
  });
});
