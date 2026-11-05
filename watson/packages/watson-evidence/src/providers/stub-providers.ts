import type { EvidenceProvider, EvidenceCollectionRequest, EvidenceCollectionResult, ProviderStatus } from '../evidence-provider.js';

export abstract class StubEvidenceProvider implements EvidenceProvider {
  abstract readonly providerId: string;
  abstract readonly displayName: string;
  abstract readonly description: string;

  async checkStatus(): Promise<ProviderStatus> {
    return {
      providerId: this.providerId,
      status: 'unavailable',
      message: 'Not implemented — stub provider',
      checkedAt: Date.now(),
    };
  }

  async collect(_request: EvidenceCollectionRequest): Promise<EvidenceCollectionResult> {
    throw new Error(`NOT_IMPLEMENTED: ${this.providerId} provider is a stub`);
  }
}

export class FilesystemStubProvider extends StubEvidenceProvider {
  readonly providerId = 'filesystem';
  readonly displayName = 'Local Filesystem';
  readonly description = 'Read evidence from the local filesystem. Not implemented.';
}

export class GithubStubProvider extends StubEvidenceProvider {
  readonly providerId = 'github';
  readonly displayName = 'GitHub';
  readonly description = 'Collect evidence from GitHub repositories. Not implemented.';
}

export class SlackStubProvider extends StubEvidenceProvider {
  readonly providerId = 'slack';
  readonly displayName = 'Slack';
  readonly description = 'Collect evidence from Slack messages and channels. Not implemented.';
}

export class EmailStubProvider extends StubEvidenceProvider {
  readonly providerId = 'email';
  readonly displayName = 'Email';
  readonly description = 'Collect evidence from email sources. Not implemented.';
}

export class DatabaseStubProvider extends StubEvidenceProvider {
  readonly providerId = 'database';
  readonly displayName = 'Database';
  readonly description = 'Collect evidence from SQL/NoSQL databases. Not implemented.';
}

export class WebhookStubProvider extends StubEvidenceProvider {
  readonly providerId = 'webhook';
  readonly displayName = 'Webhook';
  readonly description = 'Receive evidence via webhooks. Not implemented.';
}

export class RestStubProvider extends StubEvidenceProvider {
  readonly providerId = 'rest-api';
  readonly displayName = 'REST API';
  readonly description = 'Collect evidence from REST API endpoints. Not implemented.';
}
