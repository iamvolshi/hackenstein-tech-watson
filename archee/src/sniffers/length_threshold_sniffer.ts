import { ObservablePacket } from '../packet_broker/observable_packet';
import { createEventId, DetectedEvent } from './detected_event';
import { SnifferBase } from './sniffer_base';

export class LengthThresholdSniffer extends SnifferBase {
  constructor(private threshold = 500) {
    super();
  }

  inspect(packet: ObservablePacket): DetectedEvent[] {
    const charCount = Number(packet.metrics.char_count ?? 0);

    if (charCount < this.threshold) {
      return [];
    }

    return [
      {
        eventId: createEventId(),
        packetId: packet.packetId,
        sourceSniffer: 'length_threshold_sniffer',
        kind: 'length_threshold',
        detectedAt: Date.now(),
        confidence: 1.0,
        evidence: {
          char_count: charCount,
          threshold: this.threshold,
        },
        packet,
        schemaVersion: 'detected.event.v1',
      },
    ];
  }
}
