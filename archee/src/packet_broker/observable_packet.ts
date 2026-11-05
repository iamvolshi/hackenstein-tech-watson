// ============================================================
// ARCHE Phase 2A — Observable Packet Contract
// Packet Broker = Measurement only.
// No interpretation. No judgment. No state authority.
// ============================================================

export type PacketModality =
  | "typed_input"
  | "paste"
  | "voice"
  | "visual"
  | "wifi"
  | "wearable"
  | "system";

export type PacketMetricValue = string | number | boolean | null;

export interface ObservablePacket {
  packetId: string;
  source: string;
  modality: PacketModality | string;

  observedAt: number;
  receivedAt: number;
  sequence?: number;

  telemetryAvailable: boolean;
  metrics: Record<string, PacketMetricValue>;

  rawRef?: string;
  payloadHash?: string;
  schemaVersion: "observable.packet.v1";
}

export function createPacketId(prefix = "pkt"): string {
  const random = Math.random().toString(36).slice(2, 10);
  return `${prefix}_${Date.now()}_${random}`;
}
