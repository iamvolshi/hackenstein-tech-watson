import type { Command, CommandContext, CommandHandler } from '@archetron/watson-commands';
import type { EventFactory } from '@archetron/watson-events';
import type { EventStore } from '@archetron/watson-events';
import type { InvestigationProjection } from './investigation-projection.js';
import type { EvidenceItem } from './evidence-item.js';
import type { EvidenceAddedPayload } from './event-payloads.js';
import type { InvestigationId } from './investigation-id.js';
import { EVIDENCE_ADDED } from './event-types.js';
import { InvestigationNotFound } from './investigation-errors.js';
import { canonicalHash } from '@archetron/watson-foundation';

export interface AddEvidencePayload {
  readonly investigationId: InvestigationId;
  readonly source: string;
  readonly content: string;
}

export class AddEvidenceHandler implements CommandHandler<AddEvidencePayload, EvidenceItem> {
  private readonly _eventFactory: EventFactory;
  private readonly _eventStore: EventStore;
  private readonly _projection: InvestigationProjection;

  constructor(
    eventFactory: EventFactory,
    eventStore: EventStore,
    projection: InvestigationProjection,
  ) {
    this._eventFactory = eventFactory;
    this._eventStore = eventStore;
    this._projection = projection;
  }

  async handle(
    command: Command<AddEvidencePayload>,
    context: CommandContext,
  ): Promise<EvidenceItem> {
    const { investigationId, source, content } = command.payload;
    const existing = this._projection.getById(investigationId);

    if (!existing) {
      throw new InvestigationNotFound(investigationId);
    }

    const evidenceId = `ev_${canonicalHash([investigationId, source, content]).slice(0, 16)}`;

    const evidence: EvidenceItem = {
      id: evidenceId,
      investigationId,
      source,
      content,
      timestamp: Date.now(),
    };

    const payload: EvidenceAddedPayload = { investigationId, evidence };
    const event = this._eventFactory.createEvent(EVIDENCE_ADDED, payload, {
      source: 'investigations',
    });

    await this._eventStore.append(event);
    this._projection.apply(event);

    context.logger.info(`Evidence added to ${investigationId}: ${content.slice(0, 60)}`);

    return evidence;
  }
}
