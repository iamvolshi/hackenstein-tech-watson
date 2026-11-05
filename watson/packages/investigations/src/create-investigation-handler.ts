import type { Command, CommandContext, CommandHandler } from '@archetron/watson-commands';
import type { EventFactory } from '@archetron/watson-events';
import type { EventStore } from '@archetron/watson-events';
import type { InvestigationProjection } from './investigation-projection.js';
import type { InvestigationId } from './investigation-id.js';
import type { InvestigationCreatedPayload } from './event-payloads.js';
import { INVESTIGATION_CREATED } from './event-types.js';
import { createInvestigationId } from './investigation-id.js';

export class CreateInvestigationHandler
  implements CommandHandler<Record<string, never>, InvestigationId>
{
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
    _command: Command<Record<string, never>>,
    context: CommandContext,
  ): Promise<InvestigationId> {
    const investigationId = createInvestigationId();
    const createdAt = Date.now();

    const payload: InvestigationCreatedPayload = { investigationId, createdAt };
    const event = this._eventFactory.createEvent(INVESTIGATION_CREATED, payload, {
      source: 'investigations',
    });

    await this._eventStore.append(event);
    this._projection.apply(event);

    context.logger.info(`Investigation created: ${investigationId}`);

    return investigationId;
  }
}
