import { ObservablePacket } from '../packet_broker/observable_packet';
import { DetectedEvent } from './detected_event';

export abstract class SnifferBase {
  abstract inspect(packet: ObservablePacket): DetectedEvent[];
}
