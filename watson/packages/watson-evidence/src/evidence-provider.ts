export interface SourceProvenance {
  readonly origin: string;
  readonly collectionMethod: string;
  readonly providerId: string;
  readonly collectedAt: number;
  readonly originalIdentifier: string;
}

export interface NormalizedEvidence {
  readonly id: string;
  readonly investigationId: string;
  readonly source: string;
  readonly content: string;
  readonly timestamp: number;
  readonly provenance: SourceProvenance;
  readonly contentHash: string;
}

export interface EvidenceCollectionRequest {
  readonly investigationId: string;
  readonly objective: string;
  readonly scope: Record<string, unknown> | undefined;
  readonly filters: Record<string, unknown> | undefined;
}

export interface EvidenceCollectionMetadata {
  readonly providerId: string;
  readonly collectedAt: number;
  readonly elapsedMs: number;
  readonly sourceCount: number;
  readonly itemCount: number;
  readonly warnings: readonly string[];
  readonly partialFailures: readonly string[];
}

export interface EvidenceCollectionResult {
  readonly evidence: readonly NormalizedEvidence[];
  readonly metadata: EvidenceCollectionMetadata;
}

export type ProviderStatusValue = 'configured' | 'authenticated' | 'available' | 'degraded' | 'unavailable';

export interface ProviderStatus {
  readonly providerId: string;
  readonly status: ProviderStatusValue;
  readonly message: string;
  readonly checkedAt: number;
}

export type EvidenceFailureCategory =
  | 'authentication_failed'
  | 'configuration_error'
  | 'connection_failed'
  | 'timeout'
  | 'rate_limited'
  | 'partial_collection'
  | 'not_supported'
  | 'provider_failure';

export interface EvidenceProvider {
  readonly providerId: string;
  readonly displayName: string;
  readonly description: string;
  checkStatus(): Promise<ProviderStatus>;
  collect(request: EvidenceCollectionRequest): Promise<EvidenceCollectionResult>;
}
