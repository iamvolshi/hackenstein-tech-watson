import * as crypto from 'node:crypto';
import { RuntimeKey, StoredEvent } from '../../types.js';

export function canonicalize(obj: any): string {
  if (obj === null || typeof obj !== 'object') {
    return JSON.stringify(obj);
  }
  if (Array.isArray(obj)) {
    return '[' + obj.map(canonicalize).join(',') + ']';
  }
  const keys = Object.keys(obj).filter((k) => k !== 'signature' && k !== 'payloadHash');
  keys.sort();
  const sortedPairs = keys.map((key) => JSON.stringify(key) + ':' + canonicalize(obj[key]));
  return '{' + sortedPairs.join(',') + '}';
}

export function computePayloadHash(payload: Record<string, any>): string {
  const canonical = canonicalize(payload);
  return 'sha256:' + crypto.createHash('sha256').update(canonical).digest('hex');
}

export function computeEventHash(event: Record<string, any>): string {
  const canonical = canonicalize(event);
  return 'sha256:' + crypto.createHash('sha256').update(canonical).digest('hex');
}

export function timingSafeEqual(a: string, b: string): boolean {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  const bufA = Buffer.from(a, 'utf-8');
  const bufB = Buffer.from(b, 'utf-8');
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

export function verifyEd25519Signature(
  unsignedEvent: Record<string, any>,
  signatureBase64: string,
  publicKeyPem: string
): boolean {
  try {
    const canonical = canonicalize(unsignedEvent);
    const signature = Buffer.from(signatureBase64, 'base64');
    return crypto.verify(null, Buffer.from(canonical, 'utf-8'), publicKeyPem, signature);
  } catch {
    return false;
  }
}

export function findActiveKey(keys: RuntimeKey[], keyId: string): RuntimeKey | null {
  return keys.find((k) => k.key_id === keyId && k.status === 'active') || null;
}

export function classifySequence(
  existing: StoredEvent[],
  incomingScope: string,
  incomingKey: string,
  incomingSequence: number,
  incomingEventId: string
): 'first' | 'in_order' | 'gap' | 'out_of_order' | 'duplicate' | 'conflict' {
  const scoped = existing.filter(
    (e) => e.orderingScope === incomingScope && e.orderingKey === incomingKey
  );

  if (scoped.length === 0) return 'first';

  const sameEvent = scoped.find((e) => e.eventId === incomingEventId);
  if (sameEvent) {
    return sameEvent.sequence === incomingSequence ? 'duplicate' : 'conflict';
  }

  const maxSeq = Math.max(...scoped.map((e) => e.sequence));
  if (incomingSequence > maxSeq + 1) return 'gap';
  if (incomingSequence <= maxSeq) return 'out_of_order';
  return 'in_order';
}
