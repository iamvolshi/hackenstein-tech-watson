import { createHash } from 'node:crypto';

export function canonicalHash(inputs: readonly (string | number | boolean | undefined)[]): string {
  const canonical = inputs
    .map((v) => {
      if (v === undefined || v === null) return '';
      return typeof v === 'string' ? v : String(v);
    })
    .join('|');
  return createHash('sha256').update(canonical, 'utf-8').digest('hex');
}

export function shortId(prefix: string, hash: string): string {
  return `${prefix}_${hash.slice(0, 12)}`;
}
