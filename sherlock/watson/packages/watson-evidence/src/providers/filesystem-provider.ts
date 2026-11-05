import { createHash } from 'node:crypto';
import { readdir, readFile, stat } from 'node:fs/promises';
import { resolve, relative } from 'node:path';
import type {
  EvidenceProvider,
  EvidenceCollectionRequest,
  EvidenceCollectionResult,
  EvidenceCollectionMetadata,
  NormalizedEvidence,
  ProviderStatus,
  SourceProvenance,
} from '../evidence-provider.js';

const SUPPORTED_EXTENSIONS = new Set([
  '.txt', '.md', '.json', '.yaml', '.yml', '.xml', '.html', '.css',
  '.js', '.ts', '.tsx', '.jsx', '.py', '.go', '.rs', '.java',
  '.cs', '.cpp', '.c', '.h', '.hpp', '.sql', '.csv', '.log',
]);

const DEFAULT_IGNORE = new Set([
  'node_modules', '.git', 'dist', 'build', 'coverage', '.cache',
]);

const BINARY_SCAN_BYTES = 8192;

export interface FilesystemScope {
  readonly root: string;
  readonly recursive: boolean;
  readonly maxDepth: number;
  readonly includeHidden: boolean;
  readonly ignorePatterns: readonly string[];
  readonly maxFiles: number;
  readonly maxFileSize: number;
  readonly maxTotalBytes: number;
  readonly maxBytes?: number;
  readonly supportedExtensions: readonly string[];
}

interface CollectionCounters {
  scannedDirs: { value: number };
  scannedFiles: { value: number };
  skippedBinary: { value: number };
  skippedIgnored: { value: number };
  skippedUnsupported: { value: number };
  totalBytes: { value: number };
  limitExceeded: { value: boolean };
}

function coerceString(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.length > 0 ? value : fallback;
}



export class FilesystemEvidenceProvider implements EvidenceProvider {
  readonly providerId = 'filesystem';
  readonly displayName = 'Local Filesystem';
  readonly description = 'Collect text files from the local filesystem as evidence. Supports deterministic traversal, binary detection, and SHA-256 content hashing.';

  private readonly _defaultScope: Partial<FilesystemScope>;

  constructor(defaultScope?: Partial<FilesystemScope>) {
    this._defaultScope = defaultScope ?? {};
  }

  async checkStatus(): Promise<ProviderStatus> {
    return {
      providerId: this.providerId,
      status: 'available',
      message: 'Filesystem provider is available',
      checkedAt: Date.now(),
    };
  }

  async collect(request: EvidenceCollectionRequest): Promise<EvidenceCollectionResult> {
    const startedAt = Date.now();
    const warnings: string[] = [];
    const partialFailures: string[] = [];

    const scope = this.buildScope(request.scope as Record<string, unknown> | undefined);

    let rootPath: string;
    try {
      rootPath = resolve(scope.root);
      const stats = await stat(rootPath);
      if (!stats.isDirectory()) {
        throw new Error(`Path is not a directory: ${rootPath}`);
      }
    } catch (err) {
      throw new Error(err instanceof Error && err.message.includes('not a directory')
        ? `not_directory: ${scope.root}`
        : `path_not_found: ${scope.root}`
      );
    }

    const ignoreSet = new Set([
      ...DEFAULT_IGNORE,
      ...scope.ignorePatterns,
    ]);

    const collected: NormalizedEvidence[] = [];
    const counters: CollectionCounters = {
      scannedDirs: { value: 0 },
      scannedFiles: { value: 0 },
      skippedBinary: { value: 0 },
      skippedIgnored: { value: 0 },
      skippedUnsupported: { value: 0 },
      totalBytes: { value: 0 },
      limitExceeded: { value: false },
    };

     await this.collectEntries(
      rootPath, scope, ignoreSet, warnings, partialFailures,
      counters, collected, 0, request.investigationId,
    );

    const elapsedMs = Date.now() - startedAt;

    const metadata: EvidenceCollectionMetadata = {
      providerId: this.providerId,
      collectedAt: startedAt,
      elapsedMs,
      sourceCount: counters.scannedDirs.value,
      itemCount: collected.length,
      warnings,
      partialFailures,
    };

    return { evidence: collected, metadata };
  }

   private async collectEntries(
    dirPath: string,
    scope: FilesystemScope,
    ignoreSet: Set<string>,
    warnings: string[],
    failures: string[],
    counters: CollectionCounters,
    collected: NormalizedEvidence[],
    depth: number,
    investigationId: string,
  ): Promise<void> {
    if (counters.limitExceeded.value) return;

    if (scope.maxDepth >= 0 && depth > scope.maxDepth) return;

    let entries: string[];
    try {
      entries = (await readdir(dirPath)).sort();
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      failures.push(`file_read_failed: ${dirPath} — ${msg}`);
      return;
    }

    counters.scannedDirs.value++;

    for (const entry of entries) {
      if (counters.limitExceeded.value) break;

      if (!scope.includeHidden && entry.startsWith('.')) {
        continue;
      }

      if (ignoreSet.has(entry)) {
        counters.skippedIgnored.value++;
        continue;
      }

      const fullPath = resolve(dirPath, entry);
      let stats;
      try {
        stats = await stat(fullPath);
      } catch {
        failures.push(`file_read_failed: ${fullPath}`);
        continue;
      }

      if (stats.isDirectory()) {
        if (scope.recursive) {
          await this.collectEntries(fullPath, scope, ignoreSet, warnings, failures, counters, collected, depth + 1, investigationId);
        }
        continue;
      }

      if (!stats.isFile()) continue;

      counters.scannedFiles.value++;

      const ext = entry.substring(entry.lastIndexOf('.')).toLowerCase();
      if (!SUPPORTED_EXTENSIONS.has(ext) && scope.supportedExtensions.length > 0 && !scope.supportedExtensions.includes(ext)) {
        counters.skippedUnsupported.value++;
        continue;
      }

      if (await this.isBinary(fullPath)) {
        counters.skippedBinary.value++;
        warnings.push(`Binary file skipped: ${fullPath}`);
        continue;
      }

      if (stats.size > scope.maxFileSize) {
        warnings.push(`File exceeds max file size (${stats.size} > ${scope.maxFileSize}): ${fullPath}`);
        continue;
      }

      if (counters.totalBytes.value + stats.size > scope.maxTotalBytes) {
        warnings.push(`Total collection would exceed max total bytes: ${fullPath}`);
        continue;
      }

      if (collected.length >= scope.maxFiles) {
        counters.limitExceeded.value = true;
        warnings.push(`Maximum file limit reached (${scope.maxFiles})`);
        break;
      }

      const content = await this.readFileContent(fullPath, warnings);
      if (content === null) continue;

      const contentHash = createHash('sha256').update(content, 'utf-8').digest('hex');
      const relativePath = relative(scope.root, fullPath).replace(/\\/g, '/');
      const idInput = relativePath + '|' + contentHash;
      const evidenceId = 'fs_' + createHash('sha256').update(idInput, 'utf-8').digest('hex').slice(0, 12);

      counters.totalBytes.value += stats.size;

      const provenance: SourceProvenance = {
        origin: relativePath,
        collectionMethod: 'Filesystem Scan',
        providerId: this.providerId,
        collectedAt: Date.now(),
        originalIdentifier: relativePath,
      };

      const evidence: NormalizedEvidence = {
        id: evidenceId,
        investigationId: investigationId,
        source: fullPath,
        content,
        timestamp: stats.mtimeMs,
        provenance,
        contentHash: `sha256:${contentHash}`,
      };

      collected.push(evidence);
    }
  }

  private async isBinary(filePath: string): Promise<boolean> {
    try {
      const buffer = await readFile(filePath);
      const scanLen = Math.min(buffer.length, BINARY_SCAN_BYTES);
      for (let i = 0; i < scanLen; i++) {
        const byte = buffer[i];
        if (byte !== undefined && byte === 0) return true;
      }
      return false;
    } catch {
      return false;
    }
  }

  private async readFileContent(filePath: string, warnings: string[]): Promise<string | null> {
    try {
      return await readFile(filePath, 'utf-8');
    } catch (err) {
      warnings.push(`file_read_failed: ${filePath} — ${err instanceof Error ? err.message : String(err)}`);
      return null;
    }
  }

  private buildScope(raw: Record<string, unknown> | undefined): FilesystemScope {
    const ds = this._defaultScope;
    const rawRecursive = raw?.recursive;
    const dsRecursive = ds.recursive;
    const resolvedRecursive = typeof rawRecursive === 'boolean'
      ? rawRecursive
      : (typeof dsRecursive === 'boolean' ? dsRecursive : true);
    const resolvedIncludeHidden = typeof raw?.includeHidden === 'boolean'
      ? raw.includeHidden
      : (typeof ds.includeHidden === 'boolean' ? ds.includeHidden : false);
    const resolvedMaxDepth = typeof raw?.maxDepth === 'number' && Number.isFinite(raw.maxDepth) && raw.maxDepth >= 0
      ? raw.maxDepth
      : (typeof ds.maxDepth === 'number' && Number.isFinite(ds.maxDepth) && ds.maxDepth >= 0 ? ds.maxDepth : 8);
    const resolvedMaxFiles = typeof raw?.maxFiles === 'number' && Number.isFinite(raw.maxFiles) && raw.maxFiles >= 0
      ? raw.maxFiles
      : (typeof ds.maxFiles === 'number' && Number.isFinite(ds.maxFiles) && ds.maxFiles >= 0 ? ds.maxFiles : 1000);
    const resolvedMaxFileSize = typeof raw?.maxFileSize === 'number' && Number.isFinite(raw.maxFileSize) && raw.maxFileSize >= 0
      ? raw.maxFileSize
      : (typeof raw?.maxBytes === 'number' && Number.isFinite(raw.maxBytes) && raw.maxBytes >= 0
        ? raw.maxBytes
        : (typeof ds.maxFileSize === 'number' && Number.isFinite(ds.maxFileSize) && ds.maxFileSize >= 0
          ? ds.maxFileSize
          : (typeof ds.maxBytes === 'number' && Number.isFinite(ds.maxBytes) && ds.maxBytes >= 0 ? ds.maxBytes : 10 * 1024 * 1024)));
    const resolvedMaxTotalBytes = typeof raw?.maxTotalBytes === 'number' && Number.isFinite(raw.maxTotalBytes) && raw.maxTotalBytes >= 0
      ? raw.maxTotalBytes
      : (typeof raw?.maxBytes === 'number' && Number.isFinite(raw.maxBytes) && raw.maxBytes >= 0
        ? raw.maxBytes
        : (typeof ds.maxTotalBytes === 'number' && Number.isFinite(ds.maxTotalBytes) && ds.maxTotalBytes >= 0
          ? ds.maxTotalBytes
          : (typeof ds.maxBytes === 'number' && Number.isFinite(ds.maxBytes) && ds.maxBytes >= 0 ? ds.maxBytes : 50 * 1024 * 1024)));
    const resolvedIgnorePatterns = Array.isArray(raw?.ignorePatterns) && raw.ignorePatterns.every((v) => typeof v === 'string')
      ? raw.ignorePatterns as readonly string[]
      : (Array.isArray(ds.ignorePatterns) && ds.ignorePatterns.every((v) => typeof v === 'string') ? ds.ignorePatterns : []);
    const resolvedSupportedExtensions = Array.isArray(raw?.supportedExtensions) && raw.supportedExtensions.every((v) => typeof v === 'string')
      ? raw.supportedExtensions as readonly string[]
      : (Array.isArray(ds.supportedExtensions) && ds.supportedExtensions.every((v) => typeof v === 'string')
        ? ds.supportedExtensions
        : [...SUPPORTED_EXTENSIONS]);

    return {
      root: resolve(coerceString(ds.root ?? raw?.root, '.')),
      recursive: resolvedRecursive,
      maxDepth: resolvedMaxDepth,
      includeHidden: resolvedIncludeHidden,
      ignorePatterns: resolvedIgnorePatterns,
       maxFiles: resolvedMaxFiles,
       maxFileSize: resolvedMaxFileSize,
       maxTotalBytes: resolvedMaxTotalBytes,
      supportedExtensions: resolvedSupportedExtensions,
    };
  }
}
