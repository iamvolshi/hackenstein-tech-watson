/**
 * Investigation binding resolution for Ask Sherlock.
 *
 * A client supplies an investigationId alongside caseId/projectId. The
 * investigation must belong to the authenticated user (ownership — enforced
 * here via assertInvestigationOwner, which throws on access denial) and be
 * bound to the SAME case/project the client is asking about.
 *
 * A user-owned investigation that is NOT bound to the active case/project is
 * stale client context (e.g. the user switched cases). Hard-failing the whole
 * request for that is wrong: Ask Sherlock should drop the stale investigation
 * and answer from the active case's retrieval instead.
 */

const { assertInvestigationOwner } = require("./telemetryMirror");

const BINDING_MISMATCH = "investigation_not_bound_to_active_case";

/**
 * Resolve the usable investigation id for a chat request.
 *
 * @param {Object} opts
 * @param {string} opts.uid - authenticated user id
 * @param {string|null} [opts.investigationId] - client-supplied investigation
 * @param {string} [opts.caseId] - active case id
 * @param {string} [opts.projectId] - active project id
 * @returns {Promise<{ investigationId: string|null, dropped: boolean,
 *   reason: string|null, actual?: { caseId, projectId } }>}
 *   - investigationId kept when owned and bound to the active case/project
 *   - investigationId null + dropped when owned but bound elsewhere (stale)
 *   - throws (via assertInvestigationOwner) when the investigation is not
 *     owned by the user — access control is never degraded
 */
async function resolveBoundInvestigation({ uid, investigationId = null, caseId = null, projectId = null }) {
  if (!investigationId) {
    return { investigationId: null, dropped: false, reason: null };
  }
  const existing = await assertInvestigationOwner(investigationId, uid);
  if (existing.projectId === projectId && existing.caseId === caseId) {
    return { investigationId, dropped: false, reason: null };
  }
  return {
    investigationId: null,
    dropped: true,
    reason: BINDING_MISMATCH,
    actual: { caseId: existing.caseId || null, projectId: existing.projectId || null }
  };
}

module.exports = {
  BINDING_MISMATCH,
  resolveBoundInvestigation
};
