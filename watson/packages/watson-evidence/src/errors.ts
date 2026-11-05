export class EvidenceProviderError extends Error {
  readonly category: string;
  readonly providerId: string;
  constructor(category: string, providerId: string, message: string) {
    super(message);
    this.name = 'EvidenceProviderError';
    this.category = category;
    this.providerId = providerId;
  }
}
