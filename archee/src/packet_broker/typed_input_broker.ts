import { BrokerBase } from './broker_base';
import { ObservablePacket } from './observable_packet';

export interface TypedInputTelemetry {
  text: string;
  typingVelocity?: number;
  backspaceCount?: number;
  pauseDurationMs?: number;
}

export class TypedInputBroker extends BrokerBase {
  process(input: TypedInputTelemetry): ObservablePacket {
    const text = input.text ?? '';

    const words = text.trim().length
      ? text.trim().split(/\s+/)
      : [];

    const sentences = text
      .split(/[.!?]+/)
      .filter(Boolean);

    return this.emit({
      source: 'typed_input_broker',
      modality: 'typed_input',
      metrics: {
        char_count: text.length,
        word_count: words.length,
        sentence_count: sentences.length,
        typing_velocity: input.typingVelocity ?? null,
        backspace_count: input.backspaceCount ?? null,
        pause_duration_ms: input.pauseDurationMs ?? null,
      },
    });
  }
}
