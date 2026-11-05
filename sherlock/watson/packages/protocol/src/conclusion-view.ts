import type { ClaimView } from './claim-view.js';
import type { CitationView } from './citation-view.js';

export interface ConclusionView {
  readonly investigationId: string;
  readonly summary: string;
  readonly confidence: number;
  readonly claims: readonly ClaimView[];
  readonly citations: readonly CitationView[];
  readonly generatedAt: string;
  readonly replayAvailable: boolean;
}
