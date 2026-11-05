import { mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { resolve } from 'node:path';
import { FilesystemEvidenceProvider } from '../src/providers/filesystem-provider.js';

function createTempDir(name: string): string {
  const dir = resolve(__dirname, '..', '..', '..', 'tmp', 'fs-provider-test', name);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  return dir;
}

function writeFile(dir: string, path: string, content: string): void {
  const fullPath = resolve(dir, path);
  mkdirSync(resolve(fullPath, '..'), { recursive: true });
  writeFileSync(fullPath, content, 'utf-8');
}

function destroyDir(dir: string): void {
  rmSync(dir, { recursive: true, force: true });
}

describe('FilesystemEvidenceProvider', () => {
  let tmpDir: string;

  afterEach(() => {
    if (tmpDir) destroyDir(tmpDir);
  });

  describe('checkStatus', () => {
    it('reports available', async () => {
      const provider = new FilesystemEvidenceProvider();
      const status = await provider.checkStatus();
      expect(status.providerId).toBe('filesystem');
      expect(status.status).toBe('available');
    });
  });

  describe('Single File', () => {
    it('collects a single text file', async () => {
      tmpDir = createTempDir('single-file');
      writeFile(tmpDir, 'note.txt', 'This is a test note.');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_test',
        objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>,
        filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('This is a test note.');
      expect(result.evidence[0]!.source).toContain('note.txt');
      expect(result.evidence[0]!.contentHash).toMatch(/^sha256:/);
      expect(result.evidence[0]!.provenance.providerId).toBe('filesystem');
      expect(result.evidence[0]!.provenance.collectionMethod).toBe('Filesystem Scan');
      expect(result.metadata.itemCount).toBe(1);
    });

    it('generates deterministic evidence IDs', async () => {
      tmpDir = createTempDir('deterministic-ids');
      writeFile(tmpDir, 'data.txt', 'same content');

      const provider = new FilesystemEvidenceProvider();
      const r1 = await provider.collect({
        investigationId: 'inv_a', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });
      const r2 = await provider.collect({
        investigationId: 'inv_b', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(r1.evidence[0]!.id).toBe(r2.evidence[0]!.id);
    });
  });

  describe('Nested Directories', () => {
    it('recursively collects nested files', async () => {
      tmpDir = createTempDir('nested');
      writeFile(tmpDir, 'a.txt', 'File A');
      writeFile(tmpDir, 'sub/b.txt', 'File B');
      writeFile(tmpDir, 'sub/deep/c.txt', 'File C');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(3);
    });

    it('traverses in deterministic alphabetical order', async () => {
      tmpDir = createTempDir('order');
      writeFile(tmpDir, 'z.txt', 'Z');
      writeFile(tmpDir, 'a.txt', 'A');
      writeFile(tmpDir, 'm.txt', 'M');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence[0]!.source).toContain('a.txt');
      expect(result.evidence[1]!.source).toContain('m.txt');
      expect(result.evidence[2]!.source).toContain('z.txt');
    });

    it('produces stable ordering across repeated calls', async () => {
      tmpDir = createTempDir('stable');
      writeFile(tmpDir, 'b.txt', 'B');
      writeFile(tmpDir, 'a.txt', 'A');

      const provider = new FilesystemEvidenceProvider();
      const r1 = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });
      const r2 = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(r1.evidence.map((e) => e.source)).toEqual(r2.evidence.map((e) => e.source));
    });
  });

  describe('Ignore Rules', () => {
    it('skips default ignore directories', async () => {
      tmpDir = createTempDir('ignore-default');
      writeFile(tmpDir, 'keep.txt', 'keep');
      writeFile(tmpDir, 'node_modules/skip.txt', 'skip');
      writeFile(tmpDir, '.git/config', 'skip');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('keep');
    });

    it('skips custom ignore patterns', async () => {
      tmpDir = createTempDir('ignore-custom');
      writeFile(tmpDir, 'keep.txt', 'keep');
      writeFile(tmpDir, 'temp/skip.txt', 'skip');

      const provider = new FilesystemEvidenceProvider({ ignorePatterns: ['temp'] });
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('keep');
    });
  });

  describe('Hidden Files', () => {
    it('skips hidden files by default', async () => {
      tmpDir = createTempDir('hidden-default');
      writeFile(tmpDir, 'visible.txt', 'visible');
      writeFile(tmpDir, '.hidden.txt', 'hidden');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('visible');
    });

    it('includes hidden files when configured', async () => {
      tmpDir = createTempDir('hidden-include');
      writeFile(tmpDir, '.hidden.txt', 'hidden-content');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir, includeHidden: true } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('hidden-content');
    });
  });

  describe('Binary Detection', () => {
    it('skips binary files', async () => {
      tmpDir = createTempDir('binary');
      const buf = Buffer.alloc(100);
      buf[0] = 0xFF;
      buf[1] = 0;
      writeFileSync(resolve(tmpDir, 'binary.bin'), buf);
      writeFile(tmpDir, 'text.txt', 'text content');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('text content');
    });
  });

  describe('SHA-256 Hashes', () => {
    it('generates SHA-256 content hashes', async () => {
      tmpDir = createTempDir('hash');
      writeFile(tmpDir, 'data.txt', 'hello world');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence[0]!.contentHash).toMatch(/^sha256:[a-f0-9]{64}$/);
    });

    it('same content produces same hash', async () => {
      tmpDir = createTempDir('hash-same');
      writeFile(tmpDir, 'a.txt', 'duplicate');
      writeFile(tmpDir, 'b.txt', 'duplicate');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence[0]!.contentHash).toBe(result.evidence[1]!.contentHash);
    });
  });

  describe('Limits', () => {
    it('respects maximum file count', async () => {
      tmpDir = createTempDir('max-files');
      for (let i = 0; i < 10; i++) writeFile(tmpDir, `f${i}.txt`, `file ${i}`);

      const provider = new FilesystemEvidenceProvider({ maxFiles: 3 });
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(3);
    });

    it('respects maximum depth', async () => {
      tmpDir = createTempDir('max-depth');
      writeFile(tmpDir, 'a.txt', 'A');
      writeFile(tmpDir, 'sub/b.txt', 'B');
      writeFile(tmpDir, 'sub/deep/c.txt', 'C');

      const provider = new FilesystemEvidenceProvider({ maxDepth: 0 });
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      const sources = result.evidence.map((e) => e.source);
      expect(sources.filter((s) => s.endsWith('a.txt'))).toHaveLength(1);
    });
  });

  describe('Empty Directory', () => {
    it('returns empty result for empty directory', async () => {
      tmpDir = createTempDir('empty');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(0);
      expect(result.metadata.itemCount).toBe(0);
    });
  });

  describe('Unsupported Extensions', () => {
    it('skips files with unsupported extensions when using default extensions', async () => {
      tmpDir = createTempDir('unsupported-ext');
      writeFile(tmpDir, 'readme.md', '# Markdown');
      writeFile(tmpDir, 'script.sh', 'echo hi');
      writeFile(tmpDir, 'Makefile', 'all:');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
      expect(result.evidence[0]!.content).toBe('# Markdown');
    });
  });

  describe('Provenance', () => {
    it('captures complete provenance metadata', async () => {
      tmpDir = createTempDir('provenance');
      writeFile(tmpDir, 'report.txt', 'Evidence content');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir } as Record<string, unknown>, filters: undefined,
      });

      const prov = result.evidence[0]!.provenance;
      expect(prov.providerId).toBe('filesystem');
      expect(prov.collectionMethod).toBe('Filesystem Scan');
      expect(prov.origin).toBe('report.txt');
      expect(prov.originalIdentifier).toBe('report.txt');
      expect(prov.collectedAt).toBeGreaterThan(0);
    });
  });

  describe('Invalid Configuration', () => {
    it('falls back to defaults for non-string root', async () => {
      tmpDir = createTempDir('invalid-root');
      writeFile(tmpDir, 'a.txt', 'A');

      const provider = new FilesystemEvidenceProvider({ root: tmpDir });
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: 12345 as unknown } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
    });

    it('falls back to defaults for non-boolean recursive', async () => {
      tmpDir = createTempDir('invalid-recursive');
      writeFile(tmpDir, 'a.txt', 'A');
      writeFile(tmpDir, 'sub/b.txt', 'B');

      const provider = new FilesystemEvidenceProvider({ recursive: false });
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir, recursive: 'not-a-boolean' as unknown } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
    });

    it('falls back to defaults for non-number maxFiles', async () => {
      tmpDir = createTempDir('invalid-maxfiles');
      writeFile(tmpDir, 'a.txt', 'A');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir, maxFiles: 'ten' as unknown } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(1);
    });

    it('falls back to defaults for non-array ignorePatterns', async () => {
      tmpDir = createTempDir('invalid-ignore');
      writeFile(tmpDir, 'a.txt', 'A');
      writeFile(tmpDir, 'sub/b.txt', 'B');

      const provider = new FilesystemEvidenceProvider();
      const result = await provider.collect({
        investigationId: 'inv_1', objective: 'test',
        scope: { root: tmpDir, ignorePatterns: 'not-an-array' as unknown } as Record<string, unknown>, filters: undefined,
      });

      expect(result.evidence).toHaveLength(2);
    });
  });
});
