import { ProgressEventType } from '@archetron/watson-protocol';

export const EVENT_MAP: Record<string, readonly ProgressEventType[]> = {
  'investigation.created': [ProgressEventType.InvestigationCreated],
  'investigation.evidenceAdded': [ProgressEventType.EvidenceAccepted],
  'investigation.started': [ProgressEventType.TimelineUpdated, ProgressEventType.ClaimCreated],
  'investigation.claimsGenerated': [ProgressEventType.ReasoningComplete],
  'investigation.completed': [ProgressEventType.InvestigationCompleted],
};
