import { ObservablePacket, createPacketId, PacketModality } from './observable_packet';

export interface BrokerInput {
  source: string;
  modality: PacketModality | string;
  metrics: Record<string, string | number | boolean | null>;
  observedAt?: number;
}

export abstract class BrokerBase {
  protected emit(input: BrokerInput): ObservablePacket {
    const now = Date.now();

    return {
      packetId: createPacketId(),
      source: input.source,
      modality: input.modality,
      observedAt: input.observedAt ?? now,
      receivedAt: now,
      telemetryAvailable: true,
      metrics: input.metrics,
      schemaVersion: 'observable.packet.v1',
    };
  }
}
