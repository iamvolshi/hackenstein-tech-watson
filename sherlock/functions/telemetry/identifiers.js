const crypto = require('crypto');

function sha256Hex(input) {
  return crypto.createHash('sha256').update(Buffer.from(input, 'utf-8')).digest('hex');
}

function buildEventId(runtimeId, eventType, subjectKey, eventVersion) {
  const input = [runtimeId, eventType, subjectKey, String(eventVersion)].join('|');
  const hash = sha256Hex(input);
  return 'evt_' + hash.slice(0, 12);
}

function buildSubjectKey(subject) {
  const parts = [];
  if (subject.caseId) parts.push('case:' + subject.caseId);
  if (subject.jobId) parts.push('job:' + subject.jobId);
  if (subject.investigationId) parts.push('investigation:' + subject.investigationId);
  if (subject.exportId) parts.push('export:' + subject.exportId);
  if (subject.phasePrev) parts.push('phase:' + subject.phasePrev);
  if (subject.phaseRevision !== undefined) parts.push('rev:' + subject.phaseRevision);
  return parts.join('|') || 'none';
}

module.exports = { buildEventId, buildSubjectKey, sha256Hex };
