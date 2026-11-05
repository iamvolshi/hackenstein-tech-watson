import { createHash } from 'node:crypto';
import type { EvidenceItem } from '@archetron/watson-investigations';

export function computeEvidenceSetHash(evidence: readonly EvidenceItem[]): string {
  const sorted = [...evidence].sort((a, b) => a.id.localeCompare(b.id));

  const canonical = sorted.map((e) => `${e.id}|${e.source}|${e.content}|${e.timestamp}`).join('\n');
  return 'sha256:' + createHash('sha256').update(canonical, 'utf-8').digest('hex');
}
