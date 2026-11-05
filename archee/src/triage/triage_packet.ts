// ============================================================
// ARCHE Phase 2C — Triage Contract
// Triage assigns attention priority.
// It does not decide behavior.
// ============================================================

import { DetectedEvent } from '../sniffers/detected_event';

export interface TriagePacket {
  triageId: string;
  createdAt: number;
  priority: number;
  events: DetectedEvent[];
  reasons: string[];
  schemaVersion: 'triage.packet.v1';
}
