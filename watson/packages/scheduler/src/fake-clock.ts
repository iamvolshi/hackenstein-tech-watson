import type { Clock } from './clock.js';

export class FakeClock implements Clock {
  private _now: Date;

  constructor(initial?: Date) {
    this._now = initial ?? new Date(0);
  }

  now(): Date {
    return this._now;
  }

  advance(ms: number): void {
    if (ms < 0) {
      throw new Error('Cannot advance time by a negative value');
    }
    this._now = new Date(this._now.getTime() + ms);
  }

  setTime(date: Date): void {
    this._now = date;
  }
}
