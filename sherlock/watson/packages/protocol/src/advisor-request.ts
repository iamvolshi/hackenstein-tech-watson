export interface WatsonAdvisorRequest {
  readonly contextId: string;
  readonly ambiguity: string;
  readonly context: string | undefined;
}
