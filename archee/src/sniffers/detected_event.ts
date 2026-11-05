// ============================================================
// ARCHE Phase 2B — Detected Event Contract
// Sniffers = Detection only.
// No interpretation. No judgment. No authority.
// ============================================================

import { ObservablePacket } from '../packet_broker/observable_packet';

export type DetectedEventKind =
  | 'length_threshold'
  | 'structure_detected'
  | 'signal_shift'
  | 'telemetry_missing'
  | 'unknown';

export interface DetectedEvent {
  eventId: string;
  packetId: string;
  sourceSniffer: string;
  kind: DetectedEventKind | string;
  detectedAt: number;
  confidence: number;
  evidence: Record<string, string | number | boolean | null>;
  packet: ObservablePacket;
  schemaVersion: 'detected.event.v1';
}

export function createEventId(prefix = 'evt'): string {
  const random = Math.random().toString(36).slice(2, 10);
  return `${prefix}_${Date.now()}_${random}`;
}
