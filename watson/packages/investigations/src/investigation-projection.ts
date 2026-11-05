import type { EventEnvelope } from '@archetron/watson-events';
import type { Investigation } from './investigation.js';
import type { InvestigationId } from './investigation-id.js';
import { InvestigationStatus } from './investigation-status.js';
import {
  INVESTIGATION_CREATED,
  EVIDENCE_ADDED,
  INVESTIGATION_STARTED,
  CLAIMS_GENERATED,
  LLM_ANALYSIS_RECORDED,
  LLM_ANALYSIS_FAILED,
  INVESTIGATION_COMPLETED,
  ADVISOR_CONSULTED,
  INVESTIGATION_CANCELLED,
} from './event-types.js';
import type {
  InvestigationCreatedPayload,
  EvidenceAddedPayload,
  InvestigationStartedPayload,
  ClaimsGeneratedPayload,
  InvestigationCompletedPayload,
  InvestigationCancelledPayload,
} from './event-payloads.js';

export class InvestigationProjection {
  private readonly _investigations: Map<InvestigationId, Investigation> = new Map();

  getById(id: InvestigationId): Investigation | undefined {
    return this._investigations.get(id);
  }

  getAll(): readonly Investigation[] {
    return [...this._investigations.values()];
  }

  apply(event: EventEnvelope<unknown>): void {
    switch (event.metadata.type) {
      case INVESTIGATION_CREATED: {
        const payload = event.payload as InvestigationCreatedPayload;
        const inv: Investigation = {
          id: payload.investigationId,
          status: InvestigationStatus.Created,
          createdAt: payload.createdAt,
          evidence: [],
        };
        this._investigations.set(inv.id, inv);
        break;
      }
      case EVIDENCE_ADDED: {
        const payload = event.payload as EvidenceAddedPayload;
        const inv = this._investigations.get(payload.investigationId);
        if (!inv) return;
        this._investigations.set(inv.id, {
          ...inv,
          status:
            inv.status === InvestigationStatus.Created
              ? InvestigationStatus.Ready
              : inv.status,
          evidence: [...inv.evidence, payload.evidence],
        });
        break;
      }
      case INVESTIGATION_STARTED: {
        const payload = event.payload as InvestigationStartedPayload;
        const inv = this._investigations.get(payload.investigationId);
        if (!inv) return;
        this._investigations.set(inv.id, { ...inv, status: InvestigationStatus.Running });
        break;
      }
      case LLM_ANALYSIS_RECORDED: {
        // Audit record — no state change
        break;
      }
      case LLM_ANALYSIS_FAILED: {
        // Audit record — no state change
        break;
      }
      case ADVISOR_CONSULTED: {
        // Audit record — no state change
        break;
      }
      case CLAIMS_GENERATED: {
        const payload = event.payload as ClaimsGeneratedPayload;
        const inv = this._investigations.get(payload.investigationId);
        if (!inv) return;
        this._investigations.set(inv.id, {
          ...inv,
          claims: payload.claims,
          citations: payload.citations,
        } as Investigation);
        break;
      }
      case INVESTIGATION_COMPLETED: {
        const payload = event.payload as InvestigationCompletedPayload;
        const inv = this._investigations.get(payload.investigationId);
        if (!inv) return;
        this._investigations.set(inv.id, {
          ...inv,
          status: InvestigationStatus.Completed,
          result: payload.result,
        });
        break;
      }
      case INVESTIGATION_CANCELLED: {
        const payload = event.payload as InvestigationCancelledPayload;
        const inv = this._investigations.get(payload.investigationId);
        if (!inv) return;
        this._investigations.set(inv.id, {
          ...inv,
          status: InvestigationStatus.Cancelled,
        });
        break;
      }

      default: {
        // Unknown event type — ignore
        break;
      }
    }
  }

  clear(): void {
    this._investigations.clear();
  }

  rebuild(events: readonly EventEnvelope<unknown>[]): void {
    this.clear();
    for (const event of events) {
      this.apply(event);
    }
  }

  get count(): number {
    return this._investigations.size;
  }
}
