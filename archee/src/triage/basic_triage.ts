import { DetectedEvent } from '../sniffers/detected_event';
import { TriagePacket } from './triage_packet';

export class BasicTriage {
  prioritize(events: DetectedEvent[]): TriagePacket {
    let priority = 0;

    for (const event of events) {
      switch (event.kind) {
        case 'length_threshold':
          priority += 2;
          break;
        case 'structure_detected':
          priority += 2;
          break;
        default:
          priority += 1;
      }
    }

    return {
      triageId: `tri_${Date.now()}`,
      createdAt: Date.now(),
      priority: Math.min(priority, 9),
      events,
      reasons: events.map(e => e.kind),
      schemaVersion: 'triage.packet.v1',
    };
  }
}
