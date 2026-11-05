export enum ProgressEventType {
  InvestigationCreated = 'investigation.created',
  EvidenceAccepted = 'investigation.evidenceAccepted',
  EvidenceRejected = 'investigation.evidenceRejected',
  ClaimCreated = 'investigation.claimCreated',
  ContradictionDetected = 'investigation.contradictionDetected',
  TimelineUpdated = 'investigation.timelineUpdated',
  ReasoningComplete = 'investigation.reasoningComplete',
  InvestigationCompleted = 'investigation.completed',
  ReplayGenerated = 'investigation.replayGenerated',
  InvestigationFailed = 'investigation.failed',
}

export interface ProgressEvent {
  readonly type: ProgressEventType;
  readonly investigationId: string;
  readonly timestamp: string;
  readonly data?: Readonly<Record<string, unknown>>;
}
