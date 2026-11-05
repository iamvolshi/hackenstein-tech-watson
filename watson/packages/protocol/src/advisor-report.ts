export interface WatsonAdvisorReport {
  readonly consultationId: string;
  readonly contextId: string;
  readonly recommendation: string;
  readonly reasoning: string;
  readonly confidence: number;
  readonly requestedAt: number;
  readonly completedAt: number;
  readonly replayAvailable: boolean;
}
