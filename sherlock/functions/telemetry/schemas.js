const KNOWN_EVENT_TYPES = new Set([
  'case.created',
  'ingestion.started',
  'ingestion.completed',
  'ingestion.failed',
  'reconstruction.started',
  'reconstruction.completed',
  'reconstruction.failed',
  'investigation.created',
  'investigation.phase_changed',
  'investigation.completed',
  'investigation.failed',
  'export.started',
  'export.completed',
  'export.failed',
  'job.retry_scheduled',
  'job.recovered',
  'job.timed_out',
  'integrity.warning',
  'access.denied',
]);

const CHRONOS_STATUSES = Object.freeze([
  'not_requested', 'queued', 'building', 'complete',
  'complete_with_warnings', 'failed', 'timed_out', 'cancelled',
]);

const INVESTIGATION_STATUSES = Object.freeze([
  'draft', 'ready_for_review', 'approved', 'queued', 'active', 'paused',
  'complete', 'complete_with_warnings', 'failed', 'cancelled',
]);

function isValidEventType(eventType) {
  return KNOWN_EVENT_TYPES.has(eventType);
}

function validatePayload(eventType, payload) {
  if (typeof payload !== 'object' || payload === null) return false;

  switch (eventType) {
    case 'case.created':
      return typeof payload.caseVersion === 'number' && typeof payload.source === 'string';

    case 'ingestion.started':
      return typeof payload.jobId === 'string' && typeof payload.status === 'string';

    case 'ingestion.completed':
      return typeof payload.jobId === 'string' && typeof payload.status === 'string';

    case 'ingestion.failed':
      return typeof payload.jobId === 'string' && typeof payload.status === 'string' && typeof payload.errorCode === 'string';

    case 'reconstruction.started':
      return typeof payload.jobId === 'string';

    case 'reconstruction.completed':
      return typeof payload.jobId === 'string' && typeof payload.artifactCount === 'number';

    case 'reconstruction.failed':
      return typeof payload.jobId === 'string' && typeof payload.errorCode === 'string';

    case 'investigation.created':
      return typeof payload.investigationId === 'string';

    case 'investigation.phase_changed':
      return typeof payload.investigationId === 'string' && typeof payload.previousPhase === 'string';

    case 'investigation.completed':
      return typeof payload.investigationId === 'string';

    case 'investigation.failed':
      return typeof payload.investigationId === 'string' && typeof payload.errorCode === 'string';

    case 'export.started':
      return typeof payload.exportId === 'string';

    case 'export.completed':
      return typeof payload.exportId === 'string';

    case 'export.failed':
      return typeof payload.exportId === 'string' && typeof payload.errorCode === 'string';

    case 'job.retry_scheduled':
      return typeof payload.jobId === 'string' && typeof payload.attempt === 'number';

    case 'job.recovered':
      return typeof payload.jobId === 'string' && typeof payload.recoveredAttempt === 'number';

    case 'job.timed_out':
      return typeof payload.jobId === 'string' && typeof payload.attempt === 'number';

    case 'integrity.warning':
      return typeof payload.warningCode === 'string';

    case 'access.denied':
      return typeof payload.resourceType === 'string' && typeof payload.action === 'string';

    default:
      return false;
  }
}

module.exports = {
  KNOWN_EVENT_TYPES,
  CHRONOS_STATUSES,
  INVESTIGATION_STATUSES,
  isValidEventType,
  validatePayload,
};
