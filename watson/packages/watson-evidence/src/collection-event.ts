export interface EvidenceCollectionStartedEvent {
  readonly providerId: string;
  readonly investigationId: string;
  readonly startedAt: number;
  readonly objective: string;
}

export interface EvidenceCollectionCompletedEvent {
  readonly providerId: string;
  readonly investigationId: string;
  readonly startedAt: number;
  readonly completedAt: number;
  readonly elapsedMs: number;
  readonly sourceCount: number;
  readonly itemCount: number;
  readonly warnings: readonly string[];
}

export interface EvidenceCollectionFailedEvent {
  readonly providerId: string;
  readonly investigationId: string;
  readonly startedAt: number;
  readonly completedAt: number;
  readonly failureCategory: string;
  readonly failMessage: string;
}
