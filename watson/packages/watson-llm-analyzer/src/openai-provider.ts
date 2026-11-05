import type { ModelProvider, ModelCompletionRequest, ModelCompletionResponse, ModelCompletionUsage } from './model-provider.js';

export interface OpenAICompatibleProviderOptions {
  apiKey: string;
  baseUrl?: string;
  defaultTimeoutMs?: number;
}

export class OpenAICompatibleProvider implements ModelProvider {
  readonly providerId = 'openai-compatible';

  private readonly _apiKey: string;
  private readonly _baseUrl: string;
  private readonly _defaultTimeoutMs: number;

  constructor(options: OpenAICompatibleProviderOptions) {
    if (!options.apiKey) {
      throw new Error('OpenAICompatibleProvider requires an API key');
    }
    this._apiKey = options.apiKey;
    this._baseUrl = (options.baseUrl ?? 'https://api.openai.com/v1').replace(/\/+$/, '');
    this._defaultTimeoutMs = options.defaultTimeoutMs ?? 60000;
  }

  async complete(request: ModelCompletionRequest): Promise<ModelCompletionResponse> {
    const timeoutMs = request.timeoutMs ?? this._defaultTimeoutMs;
    const requestedAt = Date.now();

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(`${this._baseUrl}/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${this._apiKey}`,
        },
        body: JSON.stringify({
          model: request.model,
          messages: [
            { role: 'system', content: request.systemPrompt },
            { role: 'user', content: request.userPrompt },
          ],
          temperature: request.temperature,
          max_tokens: request.maxTokens,
        }),
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (response.status === 401 || response.status === 403) {
        const errText = await response.text().catch(() => '');
        throw new ProviderHttpError('configuration_error', `Provider authentication failed (${response.status})`, response.status, errText);
      }
      if (response.status === 429) {
        const errText = await response.text().catch(() => '');
        throw new ProviderHttpError('provider_rate_limited', `Provider rate limited (${response.status})`, response.status, errText);
      }
      if (response.status >= 500) {
        const errText = await response.text().catch(() => '');
        throw new ProviderHttpError('provider_unavailable', `Provider unavailable (${response.status})`, response.status, errText);
      }
      if (!response.ok) {
        const errText = await response.text().catch(() => '');
        throw new ProviderHttpError('provider_rejected', `Provider rejected request (${response.status})`, response.status, errText);
      }

      const data = (await response.json()) as {
        id?: string;
        choices?: Array<{ message?: { content?: string }; finish_reason?: string }>;
        usage?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number };
      };

      const choice = data.choices?.[0];
      const rawContent = choice?.message?.content;
      if (!rawContent) {
        throw new ProviderError('malformed_response', 'Provider returned empty response content');
      }

      return {
        providerId: this.providerId,
        model: request.model,
        responseId: data.id,
        rawContent,
        finishReason: choice?.finish_reason,
        usage: data.usage ? {
          inputTokens: data.usage.prompt_tokens,
          outputTokens: data.usage.completion_tokens,
          totalTokens: data.usage.total_tokens,
        } as ModelCompletionUsage : undefined,
        requestedAt,
        completedAt: Date.now(),
      };
    } catch (err) {
      clearTimeout(timeoutId);
      if (err instanceof ProviderHttpError || err instanceof ProviderError) {
        throw err;
      }
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new ProviderError('provider_timeout', `Provider request timed out after ${timeoutMs}ms`);
      }
      throw new ProviderError('provider_unavailable', `Provider request failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  }
}

export class ProviderError extends Error {
  readonly category: string;
  constructor(category: string, message: string) {
    super(message);
    this.name = 'ProviderError';
    this.category = category;
  }
}

export class ProviderHttpError extends ProviderError {
  readonly httpStatus: number;
  readonly responseBody: string;
  constructor(category: string, message: string, httpStatus: number, responseBody: string) {
    super(category, message);
    this.name = 'ProviderHttpError';
    this.httpStatus = httpStatus;
    this.responseBody = responseBody;
  }
}
