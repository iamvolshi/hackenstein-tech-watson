import { ObservablePacket } from '../packet_broker/observable_packet';
import { createEventId, DetectedEvent } from './detected_event';
import { SnifferBase } from './sniffer_base';

export class StructureSniffer extends SnifferBase {
  inspect(packet: ObservablePacket): DetectedEvent[] {
    const events: DetectedEvent[] = [];
    const lineCount = Number(packet.metrics.line_count ?? 0);
    const codeBlockCount = Number(packet.metrics.code_block_count ?? 0);
    const urlCount = Number(packet.metrics.url_count ?? 0);

    if (lineCount >= 8 || codeBlockCount > 0 || urlCount > 0) {
      events.push({
        eventId: createEventId(),
        packetId: packet.packetId,
        sourceSniffer: 'structure_sniffer',
        kind: 'structure_detected',
        detectedAt: Date.now(),
        confidence: 1.0,
        evidence: {
          line_count: lineCount,
          code_block_count: codeBlockCount,
          url_count: urlCount,
        },
        packet,
        schemaVersion: 'detected.event.v1',
      });
    }

    return events;
  }
}
