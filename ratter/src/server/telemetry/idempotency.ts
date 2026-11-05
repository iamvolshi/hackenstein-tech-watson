import { StoredEvent } from '../../types.js';
import { timingSafeEqual, computeEventHash } from './verify.js';

export interface IdempotencyResult {
  status: 'new' | 'duplicate' | 'conflict';
  existingEvent?: StoredEvent;
}

export function checkIdempotency(
  events: StoredEvent[],
  runtimeId: string,
  eventId: string,
  eventHash: string
): IdempotencyResult {
  const existing = events.find((e) => e.eventId === eventId && e.runtimeId === runtimeId);

  if (!existing) {
    return { status: 'new' };
  }

  if (timingSafeEqual(existing.payloadHash, eventHash)) {
    return { status: 'duplicate', existingEvent: existing };
  }

  return { status: 'conflict', existingEvent: existing };
}
