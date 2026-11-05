/**
 * THECO — Operational Telemetry
 *
 * Writes THECO operational events to:
 *   investigations/{investigationId}/telemetry/{telemetryId}
 *
 * Codes only. No chain-of-thought, no prompts, no narrative.
 */

const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { mirrorTelemetry } = require("../telemetryMirror");

/**
 * Emit a THECO telemetry event.
 *
 * @param {string} investigationId
 * @param {string} code - event code (e.g. "PLAN_RECEIVED")
 * @param {Object} [data] - optional structured detail (no prompts/narrative)
 */
async function emitTelemetry(investigationId, code, data) {
  const db = getFirestore();
  const ref = db
    .collection("investigations")
    .doc(investigationId)
    .collection("telemetry")
    .doc();

  const entry = {
    agent: "theco",
    code,
    detail: data || null,
    ts: Timestamp.now(),
    createdAt: FieldValue.serverTimestamp()
  };

  await ref.set(entry);

  mirrorTelemetry(investigationId, entry);

  const detailStr = data ? ` ${JSON.stringify(data)}` : "";
  logger.info(`[THECO] ${code}${detailStr}`);
}

/**
 * Convenience: emit a batch of events in sequence.
 */
async function emitBatch(investigationId, events) {
  for (const ev of events) {
    const { code, data } = typeof ev === "string" ? { code: ev, data: null } : ev;
    await emitTelemetry(investigationId, code, data);
  }
}

module.exports = { emitTelemetry, emitBatch };
