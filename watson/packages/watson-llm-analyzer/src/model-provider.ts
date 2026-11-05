export interface ModelCompletionRequest {
  model: string;
  systemPrompt: string;
  userPrompt: string;
  temperature: number;
  maxTokens: number;
  timeoutMs: number | undefined;
}

export interface ModelCompletionUsage {
  inputTokens?: number;
  outputTokens?: number;
  totalTokens?: number;
}

export interface ModelCompletionResponse {
  providerId: string;
  model: string;
  responseId: string | undefined;
  rawContent: string;
  finishReason: string | undefined;
  usage: ModelCompletionUsage | undefined;
  requestedAt: number;
  completedAt: number;
}

export interface ModelProvider {
  readonly providerId: string;
  complete(request: ModelCompletionRequest): Promise<ModelCompletionResponse>;
}
