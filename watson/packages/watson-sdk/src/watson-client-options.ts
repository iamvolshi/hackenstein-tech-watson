import type { Logger } from '@archetron/watson-logging';
import type { EvidenceAnalyzer } from '@archetron/watson-investigations';

export interface WatsonClientOptions {
  readonly logger?: Logger;
  readonly config?: Readonly<Record<string, unknown>>;
  readonly analyzer?: EvidenceAnalyzer;
}
